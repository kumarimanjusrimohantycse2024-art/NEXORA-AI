# Architecture

## Application boundary

The repository is a Vite/React client and a separately packaged FastAPI
service. The browser uses a typed API client at `frontend/src/lib/api.ts`.
Provider credentials and model execution stay on the backend. API routes
validate requests and delegate business behavior to services; Pydantic defines
the public API and structured model contracts.

## Provider gateway

`ModelProvider` is the provider-independent asynchronous interface. The Google
Gemini adapter uses the official `google-genai` SDK. The OpenAI-compatible
adapter remains available for `/chat/completions` endpoints. `ProviderRegistry`
selects an adapter using `NEXORA_MODEL_PROVIDER`, resolves global or per-agent
model names, and reports readiness without attempting an external request.

`ModelGateway` adds per-call timeouts, JSON-schema output requests, Pydantic
response validation, durable usage reservations, and safe provider errors.
Provider-reported usage is persisted when available; missing token counts are
estimated for local accounting. A missing provider is an explicit
`provider_not_configured` failure during execution. There is no deterministic
answer fallback after a missing or failed model request.

## Nexus planning and selection

`MissionOrchestrator` creates a durable planning record before classification.
With a configured provider, Nexus classifies the request and conversation
context into a validated intent schema. If no provider is configured, a
transparent local rule classifier can still create an initial plan. A
configured provider failure or invalid model output fails planning instead of
silently switching to heuristic output.

When clear task-category language is present, the local classifier grounds the
provider's category and capability selection so a model misclassification does
not route an explicit learning, coding, or research request to an unrelated
specialist. Provider-extracted details are retained when their categories
agree with the explicit request.

`AgentSelector` maps each required capability to the registered profiles.
`TaskPlanner` produces ordered tasks and dependencies; research is a
prerequisite to writing when both are requested. A user-selected council is
limited to two through four specialists, executes in order, and passes prior
completed outputs to later participants. Explicit specialist chat turns are
routed to the selected profile. Tasks carry mission context, recent
conversation messages, and completed upstream outputs to dependent agents.

## Specialist execution and synthesis

One `ExecutionEngine` executes assignments through a shared `AgentExecutor`.
The engine respects dependencies, runs independent work concurrently, prevents
duplicate mission starts, caps task count and concurrency, enforces execution
and model-call timeouts, records failures, and supports cancellation. Every
specialist has its own role-specific system instruction and uses the configured
provider abstraction. The engine does not execute generated code.

When specialist tasks succeed, Nexus makes one structured synthesis call. If
some tasks fail after others returned results, Nexus may synthesize the
available work as partial output; the mission remains `failed` and the response
includes the failures. If no specialist result exists, no synthesis or success
claim is produced. Sentinel is selected for security/quality capabilities; it
does not run external tools or tests.

Agent activity messages represent assignments, progress, completion, result
sharing, and errors recorded by this shared service. Council result-sharing
messages identify the actual upstream specialist and downstream recipient; the
shared execution service includes those outputs in downstream model requests.
The profiles do not autonomously communicate or operate as separate processes.

## Persistent state

`MissionStateStore` is the persistence boundary over SQLAlchemy 2.x sessions.
Alembic migrations create tables for missions, ordered subtasks, agent
messages, conversations, conversation messages, model usage, and execution
events. JSON columns store validated plan/result payloads; task uniqueness and
indexes support safe retrieval and status tracking. SQLite is the local
default; PostgreSQL-compatible types and an optional psycopg driver are
provided for deployment.

Migrations are applied explicitly with `alembic upgrade head`. At startup,
missions left in `planning` or `executing` are marked failed with
`backend_restarted_during_execution`; the application does not pretend to
resume lost in-process work. Active asyncio task handles remain process-local.

Conversation messages, mission plans/results, usage, and sanitized execution
events persist across restarts. Prompt bodies and provider credentials are not
copied into execution-event metadata. No authentication or user/workspace
ownership system is implemented; nullable workspace identifiers are schema
extension points only and are not security boundaries.

## Conversation and frontend

Conversation routes create/list persistent threads, return stored messages, and
accept user turns. A turn is planned by Nexus, linked to a mission, executed
asynchronously, and updated with the final or explicit failure response.
Conversation history is supplied as context for planning and specialist work.

The Dashboard and Mission Control show persisted mission state and the
configured provider status. Agent Messenger displays persistent conversation
history, allows Nexus or a selected specialist to receive a request, and shows
pending, failed, and completed message states. Usage and configured limits are
visible in Settings. Aggregate usage is installation-wide until authenticated
ownership is designed.

## Configuration and operational limits

Settings use the `NEXORA_` environment prefix and load the repository-root
`.env` independently of the process working directory. Gemini uses
`NEXORA_GEMINI_API_KEY` and
`NEXORA_GEMINI_MODEL`; model names are account-configurable. The retained
OpenAI-compatible adapter uses `NEXORA_MODEL_BASE_URL`, `NEXORA_MODEL_NAME`,
and `NEXORA_MODEL_API_KEY`. `NEXORA_AGENT_MODELS` can override model names by
agent ID. Secrets are `SecretStr` values and are never exposed in status
responses.

`NEXORA_MAX_EXECUTION_STEPS`, `NEXORA_MAX_CONCURRENT_TASKS`,
`NEXORA_MISSION_TIMEOUT_SECONDS`, `NEXORA_MODEL_CALL_TIMEOUT_SECONDS`,
`NEXORA_MAX_MODEL_CALLS_PER_MISSION`, `NEXORA_MAX_MODEL_TOKENS_PER_MISSION`,
and `NEXORA_MAX_MODEL_OUTPUT_TOKENS` bound work. Budgets reserve estimated
input and requested output tokens before each call and reconcile to reported
usage afterward.

No web-search integration, image/audio generation, vector memory, LangGraph
orchestration, authentication, or independent agent process is included.
Atlas must not claim web access or fabricated citations; Nova generates text
only; Cipher never executes generated code; Sentinel does not claim independent
security verification.
