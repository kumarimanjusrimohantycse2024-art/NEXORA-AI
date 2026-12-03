import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.model import ModelResponse
from app.services import runtime
from app.services.agent_registry import agent_registry
from app.services.mission_state import MissionStateStore
from app.services.providers.base import ProviderError
from app.db.session import database


@pytest.fixture
def client():
    origin = "http://localhost:5173"
    with TestClient(app, base_url=origin, headers={"Origin": origin}) as test_client:
        response = test_client.post(
            "/api/auth/register",
            json={
                "email": "api-test@example.test",
                "password": "api-test-password-2026",
            },
        )
        assert response.status_code == 201
        test_client.headers.update(
            {"X-CSRF-Token": response.json()["csrf_token"]}
        )
        yield test_client


class FakeModelProvider:
    name = "test_provider"

    def __init__(
        self,
        *,
        invalid_agent_response: bool = False,
        fail_agent: bool = False,
        delay: float = 0.01,
        intent_override: dict | None = None,
    ) -> None:
        self.invalid_agent_response = invalid_agent_response
        self.fail_agent = fail_agent
        self.delay = delay
        self.intent_override = intent_override
        self.calls = []
        self.agent_inputs = []
        self.active = 0
        self.max_active = 0

    async def generate(self, request):
        self.calls.append(request)
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(self.delay)
        self.active -= 1
        schema_name = (request.response_schema or {}).get("title")
        if schema_name == "IntentAnalysis":
            result = self.intent_override or self._intent(
                json.loads(request.messages[-1].content)["user_goal"]
            )
        elif schema_name == "AgentStructuredResponse":
            if self.fail_agent:
                raise ProviderError("private provider details are not exposed")
            if self.invalid_agent_response:
                result = {"not_an_agent_response": True}
            else:
                task_data = json.loads(request.messages[-1].content)
                self.agent_inputs.append(task_data)
                result = {
                    "answer": f"Model output for {task_data['assigned_subtask']['title']}.",
                    "assumptions": [],
                    "caveats": ["Not independently verified."],
                    "unsupported_claims": [],
                }
        elif schema_name == "SynthesisResponse":
            result = {
                "final_response": "Nexus synthesized the returned specialist results.",
                "completed_work": ["Specialist outputs were combined."],
                "partial_work": [],
                "unresolved_issues": [],
            }
        else:
            raise AssertionError(f"Unexpected response schema: {schema_name}")
        return ModelResponse(
            status="completed",
            content=json.dumps(result),
            provider=self.name,
            model=request.model,
            input_tokens=20,
            output_tokens=15,
            usage_source="provider",
        )

    @staticmethod
    def _intent(goal: str) -> dict:
        text = goal.casefold()
        detected = []
        for keyword, category in (
            ("learn", "learning"),
            ("teach", "learning"),
            ("explain", "learning"),
            ("code", "coding"),
            ("implement", "coding"),
            ("research", "research"),
            ("write", "writing"),
            ("analy", "analytics"),
            ("secur", "security"),
            ("email", "communication"),
            ("creative", "creative"),
        ):
            if keyword in text and category not in detected:
                detected.append(category)
        if not detected:
            detected = ["general"]
        capability_by_category = {
            "learning": "learning",
            "coding": "coding",
            "research": "research",
            "writing": "writing",
            "analytics": "analytics",
            "security": "security",
            "communication": "communication",
            "creative": "creative",
            "general": "clarification",
        }
        return {
            "category": detected[0] if len(detected) == 1 else "multi_step",
            "detected_categories": detected,
            "extracted_requirements": [f"{item} support requested" for item in detected],
            "complexity": "medium" if len(detected) > 1 else "low",
            "required_capabilities": [capability_by_category[item] for item in detected],
        }


def use_fake_provider(monkeypatch, provider: FakeModelProvider) -> None:
    def fake_provider_for(agent_id="nexus"):
        return provider if agent_registry.get_agent(agent_id) else None

    def fake_model_for(agent_id):
        return "test-model" if agent_registry.get_agent(agent_id) else None

    monkeypatch.setattr(runtime.settings, "model_provider", "gemini")
    monkeypatch.setattr(runtime.settings, "gemini_model", "test-model")
    monkeypatch.setattr(runtime.provider_registry, "get_provider", fake_provider_for)
    monkeypatch.setattr(runtime.provider_registry, "model_for_agent", fake_model_for)


def _wait_for_status(client: TestClient, mission_id: str, expected: str) -> dict:
    for _ in range(500):
        response = client.get(f"/api/missions/{mission_id}")
        assert response.status_code == 200
        mission = response.json()
        if mission["status"] == expected:
            return mission
        time.sleep(0.01)
    raise AssertionError(
        f"Mission did not reach status {expected!r}; last state was {mission!r}."
    )


def test_health_and_agent_endpoints(client: TestClient) -> None:
    assert client.get("/api/health").json() == {
        "status": "ok",
        "service": "nexora-api",
    }
    profiles = client.get("/api/agents").json()
    assert profiles["total"] == 8
    assert {agent["id"] for agent in profiles["agents"]} == {
        "nexus", "atlas", "nova", "cipher", "sage", "echo", "oracle", "sentinel",
    }
    nexus = client.get("/api/agents/nexus")
    assert nexus.status_code == 200
    assert nexus.json()["system_instruction"].startswith("You are Nexus")
    assert client.get("/api/agents/not-a-profile").status_code == 404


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


@pytest.mark.parametrize(
    ("goal", "agent_id", "category"),
    [
        ("Explain photosynthesis so I can learn it.", "sage", "learning"),
        ("Implement a Python function to sort records.", "cipher", "coding"),
    ],
)
def test_rule_planning_selects_matching_agents(
    client: TestClient,
    goal: str,
    agent_id: str,
    category: str,
) -> None:
    response = client.post("/api/missions/plan", json={"goal": goal})
    assert response.status_code == 201
    mission = response.json()
    assert mission["planning_mode"] == "rules"
    assert mission["intent"]["category"] == category
    assert mission["selected_agents"] == [agent_id]


def test_research_and_writing_goal_creates_dependency_plan(client: TestClient) -> None:
    response = client.post(
        "/api/missions/plan",
        json={"goal": "Research renewable energy and write a summary."},
    )
    mission = response.json()
    assert response.status_code == 201
    assert mission["selected_agents"] == ["atlas", "nova"]
    assert mission["dependencies"] == [
        {"task_id": "task-2-nova", "depends_on": "task-1-atlas"}
    ]


def test_complex_coding_plan_adds_dependent_sentinel_review(client: TestClient) -> None:
    goal = "Implement a production-ready coding workflow. " + ("Preserve reliability requirements. " * 12)
    mission = client.post("/api/missions/plan", json={"goal": goal}).json()
    assert mission["selected_agents"] == ["cipher", "sentinel"]
    assert mission["subtasks"][1]["dependencies"] == ["task-1-cipher"]


def test_provider_intent_is_grounded_by_explicit_learning_language(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider(
        intent_override={
            "category": "creative",
            "detected_categories": ["creative"],
            "extracted_requirements": ["Create a creative response"],
            "complexity": "low",
            "required_capabilities": ["creative"],
        }
    )
    use_fake_provider(monkeypatch, provider)
    response = client.post(
        "/api/missions/plan",
        json={"goal": "Explain why sleep matters and give one practical tip."},
    )
    assert response.status_code == 201
    mission = response.json()
    assert mission["planning_mode"] == "provider"
    assert mission["intent"]["category"] == "learning"
    assert mission["selected_agents"] == ["sage"]


def test_council_plan_validates_and_selects_registered_specialists(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider()
    use_fake_provider(monkeypatch, provider)
    response = client.post(
        "/api/missions/plan",
        json={
            "goal": "Compare the tradeoffs and produce a considered recommendation.",
            "agent_ids": ["atlas", "nova", "sentinel"],
        },
    )
    assert response.status_code == 201
    mission = response.json()
    assert mission["selected_agents"] == ["atlas", "nova", "sentinel"]
    assert [task["agent_id"] for task in mission["subtasks"]] == [
        "atlas",
        "nova",
        "sentinel",
    ]
    assert mission["subtasks"][0]["dependencies"] == []
    assert mission["subtasks"][1]["dependencies"] == ["task-1-atlas"]
    assert mission["subtasks"][2]["dependencies"] == [
        "task-1-atlas",
        "task-2-nova",
    ]
    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    completed = _wait_for_status(client, mission["id"], "completed")
    assert completed["result"]["execution_mode"] == "provider"
    nova_input = next(
        item
        for item in provider.agent_inputs
        if item["assigned_subtask"]["title"].startswith("Nova")
    )
    sentinel_input = next(
        item
        for item in provider.agent_inputs
        if item["assigned_subtask"]["title"].startswith("Sentinel")
    )
    assert [item["agent_id"] for item in nova_input["upstream_agent_results"]] == [
        "atlas"
    ]
    assert [item["agent_id"] for item in sentinel_input["upstream_agent_results"]] == [
        "atlas",
        "nova",
    ]
    messages = client.get(f"/api/missions/{mission['id']}/messages").json()["messages"]
    assert {
        (message["sender_agent"], message["recipient_agent"])
        for message in messages
        if message["message_type"] == "result_sharing"
    } >= {
        ("atlas", "nova"),
        ("atlas", "sentinel"),
        ("nova", "sentinel"),
    }
    assert next(
        message["content"]
        for message in messages
        if message["sender_agent"] == "atlas"
        and message["recipient_agent"] == "nova"
        and message["message_type"] == "result_sharing"
    ) == "Model output for Atlas: research."
    assert client.post(
        "/api/missions/plan",
        json={
            "goal": "Compare several perspectives on this topic.",
            "agent_ids": ["nexus", "atlas"],
        },
    ).status_code == 422
    assert client.post(
        "/api/missions/plan",
        json={
            "goal": "Compare several perspectives on this topic.",
            "agent_ids": ["atlas"],
        },
    ).status_code == 422
    assert client.post(
        "/api/missions/plan",
        json={
            "goal": "Compare several perspectives on this topic.",
            "agent_ids": ["atlas", "atlas"],
        },
    ).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [{"goal": ""}, {"goal": "short"}, {"goal": "Please explain this clearly.", "extra": True}],
)
def test_invalid_mission_requests_are_rejected(client: TestClient, payload: dict) -> None:
    assert client.post("/api/missions/plan", json=payload).status_code == 422


def test_missing_provider_is_explicit_and_never_returns_scaffold(
    client: TestClient,
) -> None:
    status_response = client.get("/api/orchestrator/status").json()
    assert status_response["provider_status"] == "provider_not_configured"
    assert status_response["execution_mode"] == "rules"

    plan = client.post(
        "/api/missions/plan",
        json={"goal": "Explain how gravity works."},
    ).json()
    assert client.post(f"/api/missions/{plan['id']}/execute").status_code == 202
    failed = _wait_for_status(client, plan["id"], "failed")
    assert failed["execution_mode"] == "not_started"
    assert failed["subtasks"][0]["status"] == "failed"
    assert "provider_not_configured" in failed["subtasks"][0]["error"]
    assert failed["result"] is None


def test_model_planning_specialist_execution_synthesis_and_usage(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider()
    use_fake_provider(monkeypatch, provider)
    plan_response = client.post(
        "/api/missions/plan",
        json={"goal": "Research renewable energy and write a summary."},
    )
    assert plan_response.status_code == 201
    planned = plan_response.json()
    assert planned["planning_mode"] == "provider"
    assert planned["selected_agents"] == ["atlas", "nova"]

    assert client.post(f"/api/missions/{planned['id']}/execute").status_code == 202
    completed = _wait_for_status(client, planned["id"], "completed")
    assert completed["result"]["execution_mode"] == "provider"
    assert completed["result"]["summary"] == "Nexus synthesized the returned specialist results."
    assert all(task["result"]["execution_mode"] == "provider" for task in completed["subtasks"])
    nova_input = next(item for item in provider.agent_inputs if "Nova" in item["assigned_subtask"]["title"])
    assert nova_input["upstream_agent_results"][0]["agent_id"] == "atlas"
    assert any(
        "Do not claim sources, files, data, or learning materials were supplied"
        in constraint
        for constraint in nova_input["constraints"]
    )

    messages = client.get(f"/api/missions/{planned['id']}/messages").json()["messages"]
    assert {message["message_type"] for message in messages} >= {
        "task_assignment", "result_sharing", "synthesis",
    }
    assert any(
        message["sender_agent"] == "atlas"
        and message["recipient_agent"] == "nova"
        and message["message_type"] == "result_sharing"
        for message in messages
    )
    usage = client.get("/api/usage").json()
    assert usage["total_calls"] == 4
    assert usage["completed_calls"] == 4
    assert usage["input_tokens"] == 80
    assert usage["output_tokens"] == 60


def test_provider_failure_and_invalid_structured_output_fail_tasks(
    client: TestClient,
    monkeypatch,
) -> None:
    for provider, expected_code in (
        (FakeModelProvider(fail_agent=True), "provider_request_failed"),
        (FakeModelProvider(invalid_agent_response=True), "invalid_model_response"),
    ):
        use_fake_provider(monkeypatch, provider)
        mission = client.post(
            "/api/missions/plan",
            json={"goal": "Explain ocean tides so I can learn."},
        ).json()
        assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
        failed = _wait_for_status(client, mission["id"], "failed")
        assert failed["result"] is None
        assert failed["subtasks"][0]["status"] == "failed"
        assert expected_code in failed["subtasks"][0]["error"]
        assert "private provider details" not in str(failed)


def test_independent_specialist_tasks_run_concurrently(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider(delay=0.04)
    use_fake_provider(monkeypatch, provider)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Research a topic and analyze the provided data."},
    ).json()
    assert len(mission["subtasks"]) == 2
    assert all(not task["dependencies"] for task in mission["subtasks"])
    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    _wait_for_status(client, mission["id"], "completed")
    assert provider.max_active >= 2


def test_model_call_budget_is_enforced(client: TestClient, monkeypatch) -> None:
    provider = FakeModelProvider()
    use_fake_provider(monkeypatch, provider)
    monkeypatch.setattr(runtime.settings, "max_model_calls_per_mission", 1)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Explain a learning concept."},
    ).json()
    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    failed = _wait_for_status(client, mission["id"], "failed")
    assert "model_call_limit_exceeded" in failed["subtasks"][0]["error"]
    assert len(provider.calls) == 1


def test_conversation_messages_persist_and_support_specialist_turns(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider()
    use_fake_provider(monkeypatch, provider)
    conversation = client.post("/api/conversations", json={}).json()
    response = client.post(
        f"/api/conversations/{conversation['id']}/messages",
        json={
            "content": "Teach me about tides and give me a small exercise.",
            "requested_agent_id": "sage",
        },
    )
    assert response.status_code == 202
    mission_id = response.json()["mission_id"]
    assert mission_id
    _wait_for_status(client, mission_id, "completed")

    for _ in range(100):
        payload = client.get(
            f"/api/conversations/{conversation['id']}/messages"
        ).json()
        if payload["messages"][-1]["status"] == "completed":
            break
        time.sleep(0.01)
    assert payload["total"] == 2
    assert payload["messages"][0]["role"] == "user"
    assert payload["messages"][1]["agent_id"] == "nexus"
    assert payload["messages"][1]["content"] == "Nexus synthesized the returned specialist results."
    assert client.get("/api/conversations").json()["total"] == 1

    restored_store = MissionStateStore(database)
    assert restored_store.get_conversation(conversation["id"]) is not None
    assert len(restored_store.conversation_messages(conversation["id"])) == 2


def test_invalid_conversation_requests_and_missing_ids(client: TestClient) -> None:
    assert client.post(
        "/api/conversations/missing/messages",
        json={"content": "This is a valid length message."},
    ).status_code == 404
    assert client.post(
        "/api/conversations",
        json={"unexpected": True},
    ).status_code == 422
    conversation = client.post("/api/conversations", json={}).json()
    assert client.post(
        f"/api/conversations/{conversation['id']}/messages",
        json={"content": "A valid message", "requested_agent_id": "unknown-agent"},
    ).status_code == 422


def test_execution_can_be_cancelled_and_not_started_twice(
    client: TestClient,
    monkeypatch,
) -> None:
    provider = FakeModelProvider()
    use_fake_provider(monkeypatch, provider)

    async def slow_handler(mission, subtask, upstream_results=None):
        assert mission.status == "executing"
        assert subtask.agent_id == "sage"
        assert upstream_results == []
        await asyncio.sleep(5)
        raise AssertionError("Cancellation should prevent a task result.")

    monkeypatch.setattr(runtime.agent_executor, "execute", slow_handler)
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Explain the water cycle to me."},
    ).json()
    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 202
    time.sleep(0.03)
    assert runtime.mission_store.update_subtask(
        mission["id"],
        mission["subtasks"][0]["id"],
        status="running",
    ) is None
    assert client.post(f"/api/missions/{mission['id']}/execute").status_code == 409
    cancelled = client.post(f"/api/missions/{mission['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get(f"/api/missions/{mission['id']}").json()["status"] == "cancelled"


def test_mission_listing_and_missing_mission_errors(client: TestClient) -> None:
    mission = client.post(
        "/api/missions/plan",
        json={"goal": "Explain why leaves change color."},
    ).json()
    listed = client.get("/api/missions")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["missions"][0]["id"] == mission["id"]
    assert client.get("/api/missions/missing").status_code == 404
    assert client.get("/api/missions/missing/messages").status_code == 404
