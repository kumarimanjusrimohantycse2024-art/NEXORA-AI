import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "nexora-api"}


def test_agent_list_contains_all_configured_profiles() -> None:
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


def test_agent_detail_and_unknown_agent_error() -> None:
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
def test_local_frontend_origins_are_allowed(origin: str) -> None:
    response = client.get("/api/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
