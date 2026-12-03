# NEXORA AI

One Intelligence. Many Minds. Infinite Possibilities.

**Live Frontend:** [nexora-ai.kumarimanjusrimohantycse2024.workers.dev](https://nexora-ai.kumarimanjusrimohantycse2024.workers.dev)

- **Backend API:** [nexora-ai-api-x2sa.onrender.com](https://nexora-ai-api-x2sa.onrender.com)
- **API Health:** [/api/health](https://nexora-ai-api-x2sa.onrender.com/api/health)
- **Production API docs:** Disabled.

**GitHub Repository:** [kumarimanjusrimohantycse2024-art/NEXORA-AI](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI)

[![CI](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/ci.yml)
[![Cloudflare deployment](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/deploy-worker.yml/badge.svg?branch=main)](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/actions/workflows/deploy-worker.yml)
[![GitHub stars](https://img.shields.io/github/stars/kumarimanjusrimohantycse2024-art/NEXORA-AI)](https://github.com/kumarimanjusrimohantycse2024-art/NEXORA-AI/stargazers)

NEXORA AI is a local-first AI workspace built around Nexus, a central
orchestrator that plans missions and routes bounded work to specialist agent
profiles. It includes a React client, FastAPI service, Gemini provider adapter,
persistent missions and conversations, and a shared model gateway. Account
authentication and database-enforced ownership isolate each user's existing
missions, conversations, messages, and usage.

## Current availability

The frontend is deployed on Cloudflare Workers and the FastAPI backend is
deployed on Render. The same-origin Worker proxy connects `/api/*` to FastAPI.
Live checks on 2026-12-03 confirmed:

- Frontend returns HTTP 200.
- Proxied and direct `/api/health` return HTTP 200 after the health route's
  database connection check.
- CORS preflight from the frontend origin returns HTTP 200.
- An unauthenticated request to `/api/agents` returns HTTP 401.
- An intentionally incomplete registration body returns HTTP 422 with required
  field validation.
- The user confirmed live signup succeeded; an authenticated session check
  returned HTTP 200.
- A Gemini-backed conversation mission completed through Nexus and Echo using
  `gemini-3.5-flash-lite`. A separate two-agent council mission completed with
  Atlas and Echo (2/2 subtasks; 3 result-sharing handoffs). The smoke-test
  records remain in that signed-in user's workspace.

The previous static-site API `405` is resolved. Live signup/session creation,
one real Gemini response, and provider-backed mission execution are verified.
Separate login/logout flows and cross-account isolation have not been tested
live; the automated backend suite covers those authentication and ownership
flows.

The backend requires an account for all API routes except the basic health check.
Passwords are hashed with Argon2id, session tokens are stored only as hashes,
write requests require a CSRF token, and data queries are scoped to the
authenticated account. Registration/login throttles and per-user daily model
budgets are enforced by the backend.

Production uses a PostgreSQL connection configured in Render, and its health
query succeeds. The specific database host identity and persistence across a
service restart have not been independently verified.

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
    Browser[React + TypeScript frontend] -->|HttpOnly session + CSRF| Worker[Cloudflare Worker: assets + same-origin API proxy]
    Worker -->|/api/*| API[FastAPI routers on Render]
    API --> Auth[Argon2id accounts and opaque sessions]
    API --> Nexus[Nexus orchestrator]
    Nexus --> Planner[Intent, agent selection, task planning]
    Planner --> Executor[Bounded shared execution engine]
    Executor --> Agents[Role-specific specialist profiles]
    Agents --> Gateway[Provider-independent model gateway]
    Nexus --> Gateway
    Gateway --> Gemini[Google Gemini via google-genai]
    Gateway --> Compatible[OpenAI-compatible provider]
    API --> Store[SQLAlchemy owner-scoped store]
    Executor --> Store
    Store --> PostgreSQL[(PostgreSQL production)]
    Store -. local development .-> SQLite[(SQLite)]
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
- Backend: Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2.x, Alembic, Argon2id via `pwdlib`
- Models: official Google `google-genai` SDK; optional OpenAI-compatible adapter
- Database: SQLite locally; PostgreSQL driver available as an optional extra
- Deployment: Cloudflare Workers, Render, and GitHub Actions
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
independently of the current directory. On first run, register an account in
the frontend. Existing records from before account ownership was added are
preserved with no owner and are deliberately not exposed to newly registered
accounts. Arrange an explicit safe transfer before relying on those records.
The local API is at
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
| `NEXORA_ENVIRONMENT` | `development` or `production`; production requires HTTPS cookies, HTTPS CORS origins, and PostgreSQL. |
| `NEXORA_AUTH_COOKIE_SECURE` | Set to `true` in production. |
| `NEXORA_AUTH_COOKIE_SAMESITE` | `lax`, `strict`, or `none`; `none` requires secure cookies. |
| `NEXORA_AUTH_SESSION_TTL_SECONDS` | Session lifetime, bounded to 15 minutes–30 days. |
| `NEXORA_MAX_MODEL_CALLS_PER_USER_PER_DAY` | Per-account rolling daily model-call budget. |
| `NEXORA_MAX_MODEL_TOKENS_PER_USER_PER_DAY` | Per-account rolling daily token budget. |
| `NEXORA_MAX_REGISTRATION_PER_IP_PER_HOUR` | Registration attempts permitted per IP window. |
| `NEXORA_MAX_LOGIN_ATTEMPTS_PER_EMAIL_IP_PER_15MIN` | Login attempts permitted per email/IP window. |
| `NEXORA_MAX_REQUEST_BODY_BYTES` | Maximum API write body size, enforced for both declared and streamed bodies. |
| `NEXORA_DATABASE_POOL_SIZE` | PostgreSQL connection pool size. |
| `NEXORA_DATABASE_MAX_OVERFLOW` | Maximum overflow connections beyond the pool. |
| `NEXORA_BACKEND_ORIGIN` | Cloudflare Worker or Pages Function runtime origin for the FastAPI service; keep this server-side, not in a `VITE_*` variable. |
| `VITE_API_BASE_URL` | Frontend API base URL; this is public configuration, never a secret. |

To make a manual live Gemini connectivity request, run
`python -m app.services.providers.diagnostics` from the repository root. It
consumes provider quota and prints a sanitized result.

## Persistence and migrations

Missions, tasks, agent messages, conversations, conversation messages, usage,
and execution events are persisted through SQLAlchemy. SQLite is the local
default; PostgreSQL support requires `python -m pip install -e ".[postgres]"`
and a configured PostgreSQL URL. Plain `postgresql://` URLs are normalized to
the installed psycopg 3 driver. Alembic migrations are applied with
`alembic upgrade head` and automatically at application startup. Never deploy
SQLite to an ephemeral host filesystem.

## Deployment configuration

The application is deployed as a Cloudflare Worker frontend/API proxy and a
Render Python web service described by `render.yaml`. The Worker serves Vite
assets and runs its handler first for `/api/*`; `frontend/worker/index.ts`
proxies those requests to FastAPI so browser sessions stay same-origin.
`frontend/functions/api/[[path]].ts` keeps the equivalent proxy available if
the frontend is later hosted on Pages.

The [Deploy Cloudflare Worker workflow](.github/workflows/deploy-worker.yml)
runs on relevant pushes to `main`. It installs dependencies, builds and
type-checks the frontend and Worker, deploys with Cloudflare's official
Wrangler action, then smoke-tests the live API health route. Repository
**Settings → Secrets and variables → Actions** must contain the
`CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` secrets. Scope the token to
the account and Workers deployment permissions only. The non-secret backend
origin is configured in `frontend/wrangler.jsonc`; it is a server-side Worker
variable, not a `VITE_*` frontend setting.

For a manual Worker deployment, from `frontend`, run `npm ci`, `npm run build`,
and `npx wrangler deploy`. Set `NEXORA_BACKEND_ORIGIN` in Cloudflare Workers
**Settings → Variables and Secrets** to the HTTPS origin of the Render service.
Do not define it as a `VITE_*` build variable. Set the backend's
`NEXORA_CORS_ORIGINS` to the exact
frontend origin:
`["https://nexora-ai.kumarimanjusrimohantycse2024.workers.dev"]`.

The backend blueprint intentionally asks for `NEXORA_DATABASE_URL`,
`NEXORA_CORS_ORIGINS`, `NEXORA_GEMINI_API_KEY`, and `NEXORA_GEMINI_MODEL` as
hosting-managed values; never commit them or put them in frontend build
variables. Use a PostgreSQL connection URL from a persistent database provider.
The configured startup applies Alembic migrations before mission recovery.
Take and verify a database backup before any production migration.

The current frontend build produced a 341.91 KB JavaScript bundle (105.68 KB
gzip) and 56.52 KB CSS (12.56 KB gzip). One warm request measurement from the
deployment environment was 0.41 s for the frontend, 0.92 s for proxied health,
and 0.71 s for direct Render health. These single-request timings include
network/CDN overhead; they are not load-test or cold-start benchmarks.

Free plans have material limits and are not an uptime or backup guarantee.
Render documents that free web services sleep after 15 minutes idle, can take
about a minute to wake, use ephemeral filesystems, and that free Render
PostgreSQL expires after 30 days; therefore the blueprint does not create a
Render database. Neon currently lists a 1 GB per-project storage cap and 100
compute-hours per month on its Free plan, with compute scaling to zero after
five idle minutes. Verify current provider terms and arrange tested backups
before storing irreplaceable data. References:
[Render free-instance limits](https://render.com/docs/free) and
[Neon Free plan quotas](https://neon.com/faqs/free-plan-limits-and-quotas).

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register and start an account session. |
| POST | `/api/auth/login` | Start an account session. |
| GET | `/api/auth/me` | Return the current authenticated account. |
| POST | `/api/auth/logout` | Revoke the current session. |
| GET | `/api/health` | Basic service and database health; public. |
| GET | `/api/agents` | List configured agent profiles; authentication required. |
| GET | `/api/agents/{agent_id}` | Get one profile; authentication required. |
| POST | `/api/missions/plan` | Plan a goal; optional `agent_ids` selects two to four specialists; authentication required. |
| POST | `/api/missions/{mission_id}/execute` | Start bounded mission execution. |
| GET | `/api/missions` | List persisted missions. |
| GET | `/api/missions/{mission_id}` | Get mission plan and results. |
| GET | `/api/missions/{mission_id}/messages` | Read persisted activity/handoff messages. |
| POST | `/api/missions/{mission_id}/cancel` | Cancel pending or running work. |
| GET, POST | `/api/conversations` | List or create conversations. |
| GET, POST | `/api/conversations/{id}/messages` | Read history or submit a turn. |
| GET | `/api/orchestrator/status` | Provider configuration and execution limits; authentication required. |
| GET | `/api/usage` | Usage totals for the authenticated account. |

All application routes except `/api/health` require a valid session. Authenticated
write requests require the session's CSRF token and an allowed `Origin`.
Production disables OpenAPI and ReDoc. Local OpenAPI documentation is available
at `http://127.0.0.1:8000/docs`; the public API service and health URL are
listed at the top of this README.

## Security and deployment status

Authentication and ownership checks are implemented. The live health route
verifies a database connection, CORS preflight succeeds for the frontend
origin, and private routes reject unauthenticated requests. The proxy keeps
session requests same-origin. Signup and an authenticated session were
verified; one Gemini-backed mission and one two-agent handoff mission completed.
Separate login/logout, cross-user access attempts, and persistence across a
service restart have not been tested live. Provider credentials remain
backend-only and are configured through Render, not frontend build variables.

The additive ownership migration preserves pre-existing records but leaves
their `user_id` null. New accounts cannot access those records; do not assign
them automatically on a public service. This release has no email verification,
password reset, or account recovery flow, and does not yet implement document
uploads, Knowledge Vault storage, or user settings persistence.

## Verification

```powershell
# From repository root
python -m pytest backend\tests
python -m compileall -q backend\app backend\tests
python -m alembic upgrade head
python -m alembic check

# Frontend
Set-Location frontend
npm ci
npm run build
```

The repository does not currently include committed screenshots. No license
file is present; licensing is unspecified.
