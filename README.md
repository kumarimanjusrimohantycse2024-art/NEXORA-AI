# NEXORA AI

**One Intelligence. Many Minds. Infinite Possibilities.**

NEXORA AI is the foundation of a universal AI workspace built around a configurable
agent registry and a modular API. This milestone provides a working React
dashboard and FastAPI service; it does not connect to AI providers or claim to
run agents.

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
    schemas/               Pydantic response models
    services/              Agent registry
  tests/                   API endpoint tests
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

## Current scope

The dashboard, Agent Universe, Mission Control, Agent Messenger, Creative
Studio, Knowledge Vault, and Settings are navigable and responsive. Agent
profiles load from the backend. Mission execution, messaging, creative
generation, persistence, authentication, and provider integrations are not
implemented in this foundation and are presented as unavailable rather than
simulated.

See [docs/architecture.md](docs/architecture.md) for the architecture and
extension points.
