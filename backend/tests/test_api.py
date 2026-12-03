import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.mission import AgentTaskResult
from app.services import runtime


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "nexora-api"}


def test_agent_list_contains_all_configured_profiles(client: TestClient) -> None:
    response = client.get("/api/agents")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 8
    assert {agent["id"] for agent in payload["agents"]} == {
        "nexus",
        "atlas",
        "nova",
        "cipher",
        "sage",
        "echo",
        "oracle",
        "sentinel",
    }
    assert all(agent["status"] == "configured" for agent in payload["agents"])


def test_agent_detail_and_unknown_agent_error(client: TestClient) -> None:
    response = client.get("/api/agents/nexus")

    assert response.status_code == 200
    assert response.json()["name"] == "Nexus"
    assert response.json()["system_instruction"].startswith("Placeholder only.")

    missing_response = client.get("/api/agents/not-a-profile")
    assert missing_response.status_code == 404
    assert missing_response.json()["detail"]["code"] == "agent_not_found"


@pytest.mark.parametrize(
    "origin",
    ["http://localhost:5173", "http://127.0.0.1:5173"],
)
def test_local_frontend_origins_are_allowed(client: TestClient, origin: str) -> None:
    response = client.get("/api/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_local_frontend_can_preflight_mission_posts(client: TestClient) -> None:
    response = client.options(
        "/api/missions/plan",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert "POST" in response.headers["access-control-allow-methods"]


def test_learning_and_coding_goals_select_matching_agents(client: TestClient) -> None:
    learning = client.post(
        "/api/missions/plan",
        json={"goal": "Explain photosynthesis so I can learn it."},
    )
    coding = client.post(
        "/api/missions/plan",
        json={"goal": "Implement a Python function to sort records."},
    )

    assert learning.status_code == 201
    assert learning.json()["intent"]["category"] == "learning"
    assert learning.json()["selected_agents"] == ["sage"]
    assert coding.status_code == 201
    assert coding.json()["intent"]["category"] == "coding"
    assert coding.json()["selected_agents"] == ["cipher"]


def test_research_and_writing_goal_creates_dependency_plan(client: TestClient) -> None:
    response = client.post(
        "/api/missions/plan",
        json={"goal": "Research renewable energy and write a summary."},
    )

    assert response.status_code == 201
    mission = response.json()
    assert mission["selected_agents"] == ["atlas", "nova"]
    assert mission["dependencies"] == [
        {"task_id": "task-2-nova", "depends_on": "task-1-atlas"}
    ]
    assert mission["subtasks"][1]["dependencies"] == ["task-1-atlas"]


@pytest.mark.parametrize(
    "payload",
    [{"goal": ""}, {"goal": "short"}, {"goal": "Please explain this clearly.", "extra": True}],
)
def test_invalid_mission_requests_are_rejected(client: TestClient, payload: dict) -> None:
    assert client.post("/api/missions/plan", json=payload).status_code == 422


def test_provider_status_explicitly_reports_missing_configuration(client: TestClient) -> None:
    response = client.get("/api/orchestrator/status")

    assert response.status_code == 200
    assert response.json()["provider_status"] == "provider_not_configured"
    assert response.json()["execution_mode"] == "deterministic"
    assert response.json()["provider_name"] is None


def _wait_for_status(client: TestClient, mission_id: str, expected: str) -> dict:
    for _ in range(100):
        response = client.get(f"/api/missions/{mission_id}")
        assert response.status_code == 200
        mission = response.json()
        if mission["status"] == expected:
            return mission
        time.sleep(0.01)
    raise AssertionError(f"Mission did not reach status {expected!r}.")


def test_execution_returns_honest_deterministic_results_and_messages(
    client: TestClient,
) -> None:
    plan = client.post(
        "/api/missions/plan",
        json={"goal": "Help me learn about gravity."},
    ).json()

    started = client.post(f"/api/missions/{plan['id']}/execute")
    assert started.status_code == 202
    assert started.json()["status"] == "executing"
    mission = _wait_for_status(client, plan["id"], "completed")

    assert mission["execution_mode"] == "deterministic"
    assert mission["result"]["provider_status"] == "provider_not_configured"
    assert "DETERMINISTIC SCAFFOLD ONLY" in mission["result"]["task_results"][0]["content"]
    assert mission["progress"] == 100
    messages = client.get(f"/api/missions/{plan['id']}/messages").json()["messages"]
    assert {message["message_type"] for message in messages} >= {
        "task_assignment",
        "task_completion",
        "result_sharing",
    }


def test_independent_tasks_execute_concurrently(client: TestClient, monkeypatch) -> None:
    active = 0
    max_active = 0

    async def concurrent_handler(mission, subtask):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.03)
        active -= 1
        return AgentTaskResult(
            agent_id=subtask.agent_id,
            execution_mode="deterministic",
            content="Test handler output.",
            created_at=mission.created_at,
        )

    monkeypatch.setattr(runtime.agent_executor, "execute", concurrent_handler)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Research solar power and analyze energy data."},
    ).json()
    assert len(mission["subtasks"]) == 2
    assert all(not task["dependencies"] for task in mission["subtasks"])

    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    _wait_for_status(client, mission["id"], "completed")
    assert max_active == 2


def test_execution_failure_is_reported(client: TestClient, monkeypatch) -> None:
    async def failing_handler(mission, subtask):
        raise RuntimeError(f"test_handler_failure:{mission.id}:{subtask.id}")

    monkeypatch.setattr(runtime.agent_executor, "execute", failing_handler)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Explain how rainbows work."},
    ).json()

    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    failed = _wait_for_status(client, mission["id"], "failed")
    assert failed["subtasks"][0]["status"] == "failed"
    assert failed["errors"]
    messages = client.get(f"/api/missions/{mission['id']}/messages").json()["messages"]
    assert "error_report" in {message["message_type"] for message in messages}


def test_execution_can_be_cancelled_and_not_started_twice(
    client: TestClient,
    monkeypatch,
) -> None:
    async def slow_handler(mission, subtask):
        await asyncio.sleep(5)
        return AgentTaskResult(
            agent_id=subtask.agent_id,
            execution_mode="deterministic",
            content="This result should not be reached.",
            created_at=mission.created_at,
        )

    monkeypatch.setattr(runtime.agent_executor, "execute", slow_handler)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Explain the water cycle to me."},
    ).json()

    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    time.sleep(0.03)
    duplicate = client.post(f"/api/missions/{mission['id']}/execute")
    assert duplicate.status_code == 409

    cancelled = client.post(f"/api/missions/{mission['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get(f"/api/missions/{mission['id']}").json()["status"] == "cancelled"


def test_mission_listing_and_missing_mission_errors(client: TestClient) -> None:
    listed = client.get("/api/missions")

    assert listed.status_code == 200
    assert listed.json()["total"] == len(listed.json()["missions"])
    assert client.get("/api/missions/missing").status_code == 404
    assert client.get("/api/missions/missing/messages").status_code == 404
