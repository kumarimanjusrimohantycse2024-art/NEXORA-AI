# NEXORA AI

**One Intelligence. Many Minds. Infinite Possibilities.**

NEXORA AI is a universal AI workspace with a capability-based mission planner,
a bounded shared execution service, and an optional server-side
OpenAI-compatible model adapter. When no model provider is configured, execution
uses clearly labelled deterministic scaffolds; it never presents those as AI
responses or completed task deliverables.

## Repository layout

```text
frontend/                 React, TypeScript, Vite, Tailwind CSS
  src/
    components/           Shared navigation and UI components
    lib/                  API client
    types/                Shared frontend types
    App.tsx                Seven-screen application shell
    index.css              Design tokens and global styles
backend/                  FastAPI application
  app/
    api/                   Versionable API routes
    core/                  Environment configuration
    schemas/               Pydantic inputs and outputs
    services/
      execution/            Dependency-aware bounded executor
      orchestrator/         Intent, planning, selection, synthesis
      providers/            Provider interface and adapter
      mission_state.py      Process-local mission state
  tests/                   API and execution tests
docs/                      Architecture notes
.env.example               Local configuration template
```

## Requirements

- Node.js 20.19+ or 22.12+
- Python 3.11+

No paid services, API keys, database, or external AI provider are required.

## Run locally

From the repository root, copy `.env.example` to `.env` if you want to customize
the backend settings. The defaults work for local development.

### Backend

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --app-dir backend --reload
```

The API is available at `http://127.0.0.1:8000`. Interactive API documentation is
at `http://127.0.0.1:8000/docs`.

### Frontend

In a second terminal from the repository root:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`).
The frontend reads `VITE_API_BASE_URL`, which defaults to
`http://localhost:8000/api`. To override it, copy `frontend/.env.example` to
`frontend/.env.local` and edit the value.

### Verification

```powershell
# Frontend
Set-Location frontend
npm run build

# Backend (from repository root, with the backend virtual environment active)
python -m pytest backend\tests
python -m compileall backend\app
```

## API

- `GET /api/health` — service status
- `GET /api/agents` — all configured agent profiles
- `GET /api/agents/{agent_id}` — one profile, or a structured 404 response
- `POST /api/missions/plan` — classify a goal and create a dependency-aware plan
- `POST /api/missions/{mission_id}/execute` — start bounded asynchronous execution
- `GET /api/missions` and `GET /api/missions/{mission_id}` — mission state/results
- `GET /api/missions/{mission_id}/messages` — shared-service activity messages
- `POST /api/missions/{mission_id}/cancel` — cancel pending/running work
- `GET /api/orchestrator/status` — provider status and execution limits

## Current scope

The dashboard and Mission Control load mission history and status from the API.
Nexus classifies common task intents with local rules, extracts category
requirements, selects matching agent capabilities, and creates a dependency
graph. Independent tasks may run concurrently; dependencies, failures,
cancellation, maximum task count, concurrency, and mission timeout are handled
by the shared executor.

The eight agent profiles are not independent processes. A single backend
execution service assigns work and records messages. Without a configured model
provider, each specialist returns an explicit deterministic scaffold which
states that no model inference, external research, code generation, or task
deliverable was produced. A mission marked `completed` means the execution
workflow finished; inspect its result mode before treating it as a deliverable.
Mission state is process-local and is lost on backend restart.

An optional OpenAI-compatible provider can be configured through backend
environment variables documented in `.env.example`. The API key remains
server-side. With the default configuration, `/api/orchestrator/status` reports
`provider_not_configured`.

The Agent Universe, Agent Messenger, Creative Studio, Knowledge Vault, and
Settings screens remain available. Direct chat, content generation, persistent
storage, authentication, and real agent independence are not implemented.

See [docs/architecture.md](docs/architecture.md) for the architecture and
extension points.
