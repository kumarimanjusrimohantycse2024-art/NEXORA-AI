# NEXORA AI

One Intelligence. Many Minds. Infinite Possibilities.

**Live Application:** Not publicly deployed. Public deployment is blocked until
authentication and authorization protect the AI-consuming API.

**GitHub Repository:** [kumarimanjusrimohantycse2024-art/NEXORA-AI](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI)

[![CI](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/ci.yml)
[![GitHub stars](https://img.shields.io/github/stars/kumarimanjusrimohantycse2024-art/NEXORA-AI)](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/stargazers)

NEXORA AI is a local-first AI workspace built around Nexus, a central
orchestrator that plans missions and routes bounded work to specialist agent
profiles. It includes a React client, FastAPI service, Gemini provider adapter,
persistent missions and conversations, and a shared model gateway.

## Current availability

This repository is **not deployed as a public application**. The API currently
has no authentication, authorization, user/workspace ownership, or data
isolation. Its mission and conversation endpoints can consume the configured
model quota. CORS does not authenticate callers, so publishing this backend
would expose an unrestricted AI API. Do not deploy it publicly until a real
identity and authorization boundary is implemented and configured.

No live frontend or backend URL is claimed. No hosted database or production
environment has been configured. Local Gemini requests have been verified with
the configured account, but provider availability depends on the account and
its selected model.

## Product capabilities

- **Dashboard:** configured agent profiles, persisted mission history, system
  status, and navigation to primary workflows.
- **Agent Universe:** searchable profiles for the eight configured agents.
- **Mission Control:** plan and execute goals, inspect task dependencies,
  monitor persisted status and messages, and cancel running work.
- **Agent Messenger:** persistent conversations routed through Nexus or a
  selected specialist.
- **Agent Council:** optionally select two to four specialists. The shared
  executor passes completed prior results to later participants and records
  handoffs; the agents are not independent processes.
- **Creative Studio:** model-backed text generation through Nova, saved in
  conversation history. Image, audio, document analysis, and export actions
  remain unavailable and are labelled accordingly.
- **Knowledge Vault:** shown as unavailable; document upload, indexing, and
  semantic retrieval are not implemented.
- **Settings:** local API/provider status and aggregate model usage.

### Specialist profiles

| Agent | Role |
|---|---|
| Nexus | Plans missions, coordinates bounded execution, and synthesizes returned results. |
| Atlas | Explains research topics using supplied context and general model knowledge; no web search is configured. |
| Nova | Generates creative text and concepts; no image, audio, or video output. |
| Cipher | Explains and drafts code; generated code is never executed by the service. |
| Sage | Teaches concepts step by step and creates examples. |
| Echo | Drafts audience-aware communications and summaries. |
| Oracle | Analyzes supplied data; does not invent missing measurements. |
| Sentinel | Reviews supplied outputs for quality and risks; performs no external security testing. |

## Architecture

```mermaid
flowchart LR
    Browser[React + TypeScript frontend] -->|HTTP JSON| API[FastAPI routers]
    API --> Nexus[Nexus orchestrator]
    Nexus --> Planner[Intent, agent selection, task planning]
    Planner --> Executor[Bounded shared execution engine]
    Executor --> Agents[Role-specific specialist profiles]
    Agents --> Gateway[Provider-independent model gateway]
    Nexus --> Gateway
    Gateway --> Gemini[Google Gemini via google-genai]
    Gateway --> Compatible[OpenAI-compatible provider]
    API --> Store[SQLAlchemy mission and conversation store]
    Executor --> Store
    Store --> SQLite[(SQLite local)]
    Store -. optional driver .-> PostgreSQL[(PostgreSQL)]
```

Independent tasks can run concurrently; dependency-aware tasks receive
completed upstream outputs. A council runs selected participants in order.
Agent activity records are written by the shared execution service; they are
not autonomous agent-to-agent network sessions. The gateway validates
structured model outputs, tracks usage, reserves bounded budgets, and surfaces
provider failures without generating fallback answers.

See [docs/architecture.md](docs/architecture.md) for service and persistence
details.

## Technology

- Frontend: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide
- Backend: Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2.x, Alembic
- Models: official Google `google-genai` SDK; optional OpenAI-compatible adapter
- Database: SQLite locally; PostgreSQL driver available as an optional extra
- Tests/build: pytest, TypeScript compiler, Vite production build

## Repository structure

```text
backend/
  app/
    api/routes/             FastAPI route modules
    core/                   Environment configuration
    db/                     SQLAlchemy models, sessions, Alembic migrations
    schemas/                Pydantic request/response contracts
    services/
      execution/            Dependency-aware bounded execution
      orchestrator/         Intent, planning, selection, synthesis
      providers/            Gemini and OpenAI-compatible adapters
      mission_state.py      Persistent mission/conversation state
  tests/                    API, provider, persistence, startup tests
frontend/
  src/
    App.tsx                 Responsive application screens
    lib/api.ts              Typed backend client
    types/                  Frontend response types
    index.css               Design tokens and component styles
docs/
  architecture.md           Architecture, limits, and known constraints
.env.example                Safe local configuration template
pyproject.toml              Backend package and test configuration
alembic.ini                 Migration configuration
```

## Local setup

Requirements: Python 3.11+ and Node.js 20.19+ or 22.12+.

### Backend

Run backend commands from the repository root:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
alembic upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

The application also applies Alembic migrations at startup before mission
recovery. Relative SQLite database paths and the root `.env` are resolved
independently of the current directory. The local API is at
`http://127.0.0.1:8000`; local OpenAPI documentation is at
`http://127.0.0.1:8000/docs`.

### Frontend

In a second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Vite normally serves the UI at `http://localhost:5173`. The browser API base
defaults to `http://localhost:8000/api`; override it locally using
`VITE_API_BASE_URL` in `frontend/.env.local`.

## Configuration

Copy `.env.example` to the repository-root `.env` for local settings. Never
commit `.env`; it is ignored by Git. Secrets are consumed by the backend and
must never be added to `VITE_*` variables or frontend source.

| Variable | Purpose |
|---|---|
| `NEXORA_DATABASE_URL` | SQLAlchemy URL; defaults to repository-root SQLite. Use a persistent PostgreSQL service for a future production deployment. |
| `NEXORA_CORS_ORIGINS` | JSON array of allowed browser origins. CORS is not authentication. |
| `NEXORA_MODEL_PROVIDER` | `gemini` or `openai_compatible`; unset means no model provider. |
| `NEXORA_GEMINI_API_KEY` | Server-side Gemini credential. |
| `NEXORA_GEMINI_MODEL` | Account-enabled Gemini model name. |
| `NEXORA_AGENT_MODELS` | Optional JSON mapping of agent IDs to model names. |
| `NEXORA_MODEL_BASE_URL` | Base URL for the optional OpenAI-compatible adapter. |
| `NEXORA_MODEL_NAME` | Model name for the OpenAI-compatible adapter or fallback model setting. |
| `NEXORA_MODEL_API_KEY` | Server-side key for the OpenAI-compatible adapter. |
| `NEXORA_MAX_EXECUTION_STEPS` | Maximum planned tasks per mission. |
| `NEXORA_MAX_CONCURRENT_TASKS` | Maximum concurrent specialist tasks. |
| `NEXORA_MISSION_TIMEOUT_SECONDS` | Mission execution timeout. |
| `NEXORA_MODEL_CALL_TIMEOUT_SECONDS` | Per-model-call timeout. |
| `NEXORA_MAX_MODEL_CALLS_PER_MISSION` | Model call budget per mission. |
| `NEXORA_MAX_MODEL_TOKENS_PER_MISSION` | Token budget per mission. |
| `NEXORA_MAX_MODEL_OUTPUT_TOKENS` | Maximum output tokens per model call. |
| `VITE_API_BASE_URL` | Frontend API base URL; this is public configuration, never a secret. |

To make a manual live Gemini connectivity request, run
`python -m app.services.providers.diagnostics` from the repository root. It
consumes provider quota and prints a sanitized result.

## Persistence and migrations

Missions, tasks, agent messages, conversations, conversation messages, usage,
and execution events are persisted through SQLAlchemy. SQLite is the local
default; PostgreSQL support requires `python -m pip install -e ".[postgres]"`
and a configured PostgreSQL URL. Alembic migrations are applied with
`alembic upgrade head` and automatically at application startup. Never deploy
SQLite to an ephemeral host filesystem.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Service health. |
| GET | `/api/agents` | List configured agent profiles. |
| GET | `/api/agents/{agent_id}` | Get one profile. |
| POST | `/api/missions/plan` | Plan a goal; optional `agent_ids` selects two to four specialists. |
| POST | `/api/missions/{mission_id}/execute` | Start bounded mission execution. |
| GET | `/api/missions` | List persisted missions. |
| GET | `/api/missions/{mission_id}` | Get mission plan and results. |
| GET | `/api/missions/{mission_id}/messages` | Read persisted activity/handoff messages. |
| POST | `/api/missions/{mission_id}/cancel` | Cancel pending or running work. |
| GET, POST | `/api/conversations` | List or create conversations. |
| GET, POST | `/api/conversations/{id}/messages` | Read history or submit a turn. |
| GET | `/api/orchestrator/status` | Provider configuration and execution limits. |
| GET | `/api/usage` | Installation-wide usage totals. |

All API routes currently lack authentication and ownership checks. Local
OpenAPI documentation is available at `http://127.0.0.1:8000/docs`; no public
API URL exists.

## Security and deployment status

**Public deployment is intentionally blocked.** The current backend exposes
mission, conversation, usage, and provider operations without authentication
or authorization. CORS only controls browser origins and does not prevent
direct API calls. Do not deploy this API to Render or any public host until
every AI-consuming endpoint has an authenticated identity, authorization
checks, and abuse/rate controls. Do not put a shared API token in the static
frontend; browser-delivered secrets are public.

For production, also configure a persistent PostgreSQL database, server-side
provider credentials, production CORS origins, migration execution, monitoring,
and backups. No Cloudflare Pages or Render deployment, production database, or
live application URL has been configured or verified. The current repository
does not claim public deployment readiness.

## Verification

```powershell
# From repository root
python -m pytest backend\tests
python -m compileall -q backend\app
alembic upgrade head
alembic check

# Frontend
Set-Location frontend
npm ci
npm run build
```

The repository does not currently include committed screenshots. No license
file is present; licensing is unspecified.
