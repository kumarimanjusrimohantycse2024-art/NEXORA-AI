# NEXORA AI

**One Intelligence. Many Minds. Infinite Possibilities.**

NEXORA AI is a local-first AI workspace with a FastAPI orchestration backend,
role-specific specialist profiles, persistent missions and conversations, and a
provider-independent model gateway. Gemini is supported through Google's
official `google-genai` SDK. An OpenAI-compatible adapter remains available.
No provider credentials are needed to install or run the application; without
a configured provider, planning is rule-based and model execution reports an
explicit failure instead of generating placeholder answers.

## Repository layout

```text
frontend/                 React, TypeScript, Vite, Tailwind, Framer Motion
  src/
    components/           Shared navigation and UI components
    lib/                  Typed API client
    types/                Frontend API types
    App.tsx                Seven-screen application
    index.css              Design tokens and global styles
backend/                  FastAPI, Pydantic, SQLAlchemy services
  app/
    api/                   Health, agent, mission, conversation and usage routes
    core/                  Environment configuration
    db/                    Models, database session and Alembic migrations
    schemas/               Pydantic API and model contracts
    services/
      execution/            Dependency-aware bounded shared executor
      orchestrator/         Intent, planning, agent selection, synthesis
      providers/            Gemini/OpenAI-compatible adapters and usage gateway
      mission_state.py      Durable mission, message, and conversation state
  tests/                   Backend endpoint and service tests
docs/                      Architecture and operational notes
```

## Requirements

- Node.js 20.19+ or 22.12+
- Python 3.11+

No paid service is required to start the application. Gemini inference requires
your own Google AI API key and an account-enabled model. Credentials remain in
the backend environment and are never sent to the frontend.

## Run locally

From the repository root, copy `.env.example` to `.env` if you want to configure
the backend. SQLite is the default database and stores data in `nexora.db`.

### Backend

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
alembic upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

The API is available at `http://127.0.0.1:8000`; interactive documentation is
at `http://127.0.0.1:8000/docs`. Run the migration command whenever schema
migrations are added. To use PostgreSQL, install
`python -m pip install -e ".[postgres]"` and set `NEXORA_DATABASE_URL` to a
SQLAlchemy PostgreSQL URL.

### Configure Gemini (optional)

Set these in the backend `.env` and restart the API:

```dotenv
NEXORA_MODEL_PROVIDER=gemini
NEXORA_GEMINI_API_KEY=your-server-side-key
NEXORA_GEMINI_MODEL=your-enabled-gemini-model
```

The account's enabled model name is intentionally configurable rather than
assumed. Optional `NEXORA_AGENT_MODELS` can provide JSON model-name overrides
per agent, for example `{"nexus":"model-a","atlas":"model-b"}`. This does not
change the provider credentials.

The existing OpenAI-compatible adapter can be selected with
`NEXORA_MODEL_PROVIDER=openai_compatible` plus `NEXORA_MODEL_BASE_URL`,
`NEXORA_MODEL_NAME`, and `NEXORA_MODEL_API_KEY`. These settings are backend-only.

### Frontend

In a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). The frontend reads
`VITE_API_BASE_URL`, defaulting to `http://localhost:8000/api`.

## API

- `GET /api/health` — service status
- `GET /api/agents` and `GET /api/agents/{agent_id}` — configured profiles
- `POST /api/missions/plan` — plan a goal using the provider when configured,
  otherwise transparent local rules
- `POST /api/missions/{mission_id}/execute` — start bounded asynchronous work
- `GET /api/missions` and `GET /api/missions/{mission_id}` — persistent state/results
- `GET /api/missions/{mission_id}/messages` — persisted shared-service activity
- `POST /api/missions/{mission_id}/cancel` — cancel pending/running work
- `GET /api/conversations` and `POST /api/conversations` — create/list conversations
- `GET /api/conversations/{id}/messages` and `POST /api/conversations/{id}/messages`
  — persistent chat history and asynchronous model-backed turns
- `GET /api/orchestrator/status` — provider readiness and execution limits
- `GET /api/usage` — aggregate recorded model usage for this installation

## Architecture and limitations

Nexus first classifies and plans the goal, then chooses registered profiles by
capability. Independent tasks may run concurrently; dependencies pass upstream
task output to downstream agents. Specialist work, planning (when configured),
and final synthesis use the shared provider gateway with structured Pydantic
validation. Agent messages are records emitted by the shared execution service;
the profiles are not independent processes or separate models.

Model calls are bounded by per-call and per-mission timeouts, execution-step
limits, call-count limits, token reservations, and concurrency limits. Provider
usage metadata is stored when available; otherwise token counts are estimated.
Model failures, invalid structured responses, missing configuration, partial
results, and cancellation are exposed explicitly. Generated code is never
executed. Atlas does not have web search, Nova does not generate image files,
and Sentinel does not perform external security testing.

Missions, tasks, conversations, messages, usage records, and execution events
are persisted through SQLAlchemy and Alembic. SQLite is the local default;
PostgreSQL is supported by the schema and optional driver. There is currently
no authentication, user/workspace ownership enforcement, or data isolation.
Do not expose this service to untrusted users or the public internet without
adding those controls.

## Verification

```powershell
# Backend, from repository root with the backend environment active
python -m pytest backend\tests
python -m compileall backend\app
alembic check

# Frontend
Set-Location frontend
npm run build
```

See [docs/architecture.md](docs/architecture.md) for implementation details.
