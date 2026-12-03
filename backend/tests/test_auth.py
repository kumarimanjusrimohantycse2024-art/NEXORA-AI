import pytest
from sqlalchemy import select
from fastapi.testclient import TestClient

from app.main import app
from app.db.models import ModelUsageRecord, UserRecord
from app.db.session import database
from app.services import runtime
from app.services.mission_state import ModelBudgetExceeded

ORIGIN = "http://localhost:5173"
PASSWORD = "a-secure-test-password-2026"


def _client() -> TestClient:
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def _register(client: TestClient, email: str) -> dict:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 201
    data = response.json()
    client.headers.update({"X-CSRF-Token": data["csrf_token"]})
    return data["user"]


def test_private_api_requires_authentication() -> None:
    with _client() as client:
        for path in (
            "/api/agents",
            "/api/missions",
            "/api/conversations",
            "/api/orchestrator/status",
            "/api/usage",
        ):
            assert client.get(path).status_code == 401
        assert client.post(
            "/api/missions/plan",
            json={"goal": "Explain a safe example clearly."},
        ).status_code == 401


def test_register_login_logout_and_argon2_password_storage() -> None:
    with _client() as client:
        user = _register(client, "Owner@Example.test")
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["user"]["email"] == "owner@example.test"
        assert me.json()["csrf_token"]
        duplicate = client.post(
            "/api/auth/register",
            json={"email": "owner@example.test", "password": PASSWORD},
        )
        assert duplicate.status_code == 409

        with database.session_factory() as session:
            row = session.scalar(select(UserRecord).where(UserRecord.id == user["id"]))
            assert row is not None
            assert row.password_hash.startswith("$argon2id$")
            assert PASSWORD not in row.password_hash

        logout = client.post("/api/auth/logout")
        assert logout.status_code == 204
        assert client.get("/api/auth/me").status_code == 401

        login = client.post(
            "/api/auth/login",
            json={"email": "OWNER@example.test", "password": PASSWORD},
        )
        assert login.status_code == 200
        client.headers.update({"X-CSRF-Token": login.json()["csrf_token"]})
        assert client.get("/api/auth/me").status_code == 200

        invalid = client.post(
            "/api/auth/login",
            json={"email": "owner@example.test", "password": "wrong-password"},
        )
        assert invalid.status_code == 401
        assert invalid.json()["detail"]["message"] == "Email or password is incorrect."
        assert "wrong-password" not in invalid.text


def test_password_validation_response_does_not_echo_password() -> None:
    with _client() as client:
        secret = "tiny"
        response = client.post(
            "/api/auth/register",
            json={"email": "invalid-password@example.test", "password": secret},
        )
        assert response.status_code == 422
        assert secret not in response.text


def test_untrusted_origins_and_missing_csrf_are_rejected() -> None:
    with _client() as client:
        _register(client, "csrf@example.test")
        no_csrf = client.post(
            "/api/missions/plan",
            headers={"X-CSRF-Token": ""},
            json={"goal": "Explain a safe example clearly."},
        )
        assert no_csrf.status_code == 403
        assert no_csrf.json()["detail"]["code"] == "csrf_token_invalid"

        bad_origin = client.post(
            "/api/auth/register",
            headers={"Origin": "https://untrusted.invalid"},
            json={"email": "other@example.test", "password": PASSWORD},
        )
        assert bad_origin.status_code == 403
        assert bad_origin.json()["detail"]["code"] == "untrusted_origin"


def test_user_cannot_access_another_users_missions_conversations_or_usage() -> None:
    with _client() as owner, _client() as other_user:
        owner_user = _register(owner, "first@example.test")
        _register(other_user, "second@example.test")

        plan = owner.post(
            "/api/missions/plan",
            json={"goal": "Explain a safe example clearly."},
        )
        assert plan.status_code == 201
        mission_id = plan.json()["id"]
        conversation = owner.post(
            "/api/conversations",
            json={"title": "Private conversation"},
        )
        assert conversation.status_code == 201
        conversation_id = conversation.json()["id"]
        assert owner.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"content": "My private message", "requested_agent_id": "nexus"},
        ).status_code == 202

        assert other_user.get("/api/missions").json()["total"] == 0
        assert other_user.get(f"/api/missions/{mission_id}").status_code == 404
        assert other_user.get(
            f"/api/missions/{mission_id}/messages"
        ).status_code == 404
        assert other_user.post(
            f"/api/missions/{mission_id}/execute"
        ).status_code == 404
        assert other_user.post(
            f"/api/missions/{mission_id}/cancel"
        ).status_code == 404
        assert other_user.get(f"/api/conversations/{conversation_id}").status_code == 404
        assert other_user.get(
            f"/api/conversations/{conversation_id}/messages"
        ).status_code == 404
        assert other_user.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"content": "Attempt to read or write", "requested_agent_id": "nexus"},
        ).status_code == 404

        runtime.mission_store.reserve_usage(
            mission_id=mission_id,
            conversation_id=None,
            task_key=None,
            agent_id="nexus",
            provider_name="test",
            model_name="test",
            call_type="test",
            estimated_input_tokens=10,
            reserved_output_tokens=10,
            max_calls=16,
            max_tokens=24000,
            max_user_calls_per_day=60,
            max_user_tokens_per_day=60000,
        )
        assert owner.get("/api/usage").json()["total_calls"] > 0
        assert other_user.get("/api/usage").json()["total_calls"] == 0
        assert owner.get("/api/auth/me").json()["user"]["id"] == owner_user["id"]


def test_registration_rate_limit_is_database_backed(monkeypatch) -> None:
    monkeypatch.setattr(runtime.settings, "max_registration_per_ip_per_hour", 1)
    with _client() as client:
        first = client.post(
            "/api/auth/register",
            json={"email": "rate-one@example.test", "password": PASSWORD},
        )
        assert first.status_code == 201
        second = client.post(
            "/api/auth/register",
            json={"email": "rate-two@example.test", "password": PASSWORD},
        )
        assert second.status_code == 429


def test_user_daily_model_call_budget_is_enforced() -> None:
    with _client() as client:
        user = _register(client, "budget@example.test")
        plan = client.post(
            "/api/missions/plan",
            json={"goal": "Explain a safe example clearly."},
        )
        assert plan.status_code == 201
        mission_id = plan.json()["id"]
        usage_args = {
            "mission_id": mission_id,
            "conversation_id": None,
            "task_key": None,
            "agent_id": "nexus",
            "provider_name": "test",
            "model_name": "test",
            "call_type": "test",
            "estimated_input_tokens": 10,
            "reserved_output_tokens": 10,
            "max_calls": 16,
            "max_tokens": 24000,
            "max_user_calls_per_day": 1,
            "max_user_tokens_per_day": 60000,
        }
        usage_id = runtime.mission_store.reserve_usage(**usage_args)
        with database.session_factory() as session:
            usage = session.get(ModelUsageRecord, usage_id)
            assert usage is not None
            assert usage.user_id == user["id"]
        with pytest.raises(
            ModelBudgetExceeded,
            match="user_daily_model_call_limit_exceeded",
        ):
            runtime.mission_store.reserve_usage(**usage_args)
