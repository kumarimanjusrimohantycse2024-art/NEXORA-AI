# Architecture

## Application boundary

The repository is a Vite/React client and a separately packaged FastAPI
service. The browser uses a typed API client at `frontend/src/lib/api.ts`.
Mission state and model credentials stay on the backend; credentials are not
included in any response schema.

Backend routes validate requests and delegate business behavior to services.
Pydantic schemas define the API and internal model request/result boundaries.
The agent registry is the single source of truth for eight configured profiles.
Profiles describe specialist roles; they are not independent running agents.

## Nexus planning

`MissionOrchestrator` composes the intent classifier, capability selector, task
planner, execution engine, and result synthesizer.

1. `IntentClassifier` uses explicit keyword/rule patterns to detect learning,
   coding, research, writing, creative, communication, analytics, and security
   categories. It derives requirements and a transparent complexity estimate;
   this is deterministic classification, not an LLM call.
2. `AgentSelector` maps each required capability to matching labels on registered
   specialist profiles. No random assignment is used. Nexus coordinates but is
   not a specialist task assignee.
3. `TaskPlanner` produces one bounded task per selected profile. Research tasks
   are a prerequisite to writing tasks when the goal requests both; otherwise
   tasks without dependencies can run concurrently.
4. The mission store tracks plan, execution status, results, errors, messages,
   and progress. State is process-local and thread-safe, but not durable across
   service restarts or shared across multiple workers.

## Shared execution and messages

One `ExecutionEngine` executes the specialist assignments through an
`AgentExecutor`. It respects the plan's dependency graph, bounds task
concurrency, caps total execution steps, enforces a mission timeout, refuses
duplicate starts, and cancels the running asyncio task on cancellation.
Assignments, progress, completion, result-sharing, and error messages are
records emitted by this shared service. Profiles do not autonomously message
one another.

When no provider is configured, the executor returns a `deterministic`
scaffold that explicitly says it did not perform model inference, external
research, code generation, or produce a task deliverable. A `completed` mission
then means the workflow ran to completion, not that the requested work was
produced. If a configured provider fails, the mission fails; the executor does
not silently fall back to a deterministic response.

## Provider abstraction

`ModelProvider` is the provider-independent asynchronous interface. The
OpenAI-compatible adapter sends validated Pydantic model requests to a
server-configured `/chat/completions` endpoint and converts responses back to
the internal model response schema. Provider URL, model name, API key, and
timeouts come from `NEXORA_` environment settings. The API key is a
`SecretStr`, never returned by status endpoints, and no credentials are needed
for default local execution. Missing provider configuration is exposed as
`provider_not_configured`.

## Configuration and extension points

Settings read `.env` from the current working directory. CORS origins are a
JSON array, e.g.
`NEXORA_CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`.
Execution limits are configured with `NEXORA_MAX_EXECUTION_STEPS`,
`NEXORA_MAX_CONCURRENT_TASKS`, and `NEXORA_MISSION_TIMEOUT_SECONDS`.
`VITE_API_BASE_URL` configures the browser API address.

Mission persistence should replace the in-memory store before deploying
multiple workers. PostgreSQL/Supabase and pgvector require tenant, retention,
and data-boundary decisions. LangGraph and independent agent runtimes should be
added only when their workflow state, retries, human approval, and operational
requirements are specified.
