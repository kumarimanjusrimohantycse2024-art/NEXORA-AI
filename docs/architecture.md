# Architecture

## Current foundation

The repository is a small monorepo with a Vite/React client and a separately
packaged FastAPI service. The browser calls the API through a single typed
client (`frontend/src/lib/api.ts`). The UI reports request failures and does
not invent agent data or AI outputs.

The backend separates HTTP routes, Pydantic schemas, environment settings, and
the agent registry service. The registry returns configured profile records;
these records are definitions, not independently running models or agents.

## Agent profiles

Profiles have stable IDs, role descriptions, capability labels, a lifecycle
status, a frontend icon key, and a system-instruction placeholder. The registry
is the single source of truth for the initial eight profiles. API response
schemas provide a stable boundary for future storage or orchestration.

## Extension points

- Replace the in-memory registry implementation with a persistence adapter
  while retaining the API schema.
- Add orchestration behind a dedicated service boundary; do not make route
  handlers call model providers directly.
- Add PostgreSQL/Supabase and pgvector after defining persistence and tenant
  boundaries.
- Add provider adapters behind a provider-independent model interface. No
  provider credentials are part of this milestone.
- Introduce LangGraph only when real workflow state, error handling, and
  human-approval requirements are specified.

## Configuration and local development

Backend settings use the `NEXORA_` environment prefix and read `.env` from the
current working directory. Configure CORS origins as a JSON array, for example
`NEXORA_CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`. The Vite
API URL is configured with `VITE_API_BASE_URL`.
