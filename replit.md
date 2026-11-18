# NYC Ride-Hail Wait Time Explorer

A Python Streamlit case study of long pickup waits in January 2025 NYC TLC completed Uber trips.

## Run & Operate

- Product entry point: `app.py`; run the managed `artifacts/nyc-wait-explorer: web` workflow.
- Install Python dependencies with `requirements.txt`; `python ride_data.py` prepares the real TLC cache.
- See `README.md` for definitions, formulas, first-run expectations, and limitations.
- This product does not require the shared API server or a database.

- `pnpm --filter @workspace/api-server run dev` — run the API server (port 5000)
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from the OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- Required env: `DATABASE_URL` — Postgres connection string

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9
- API: Express 5
- DB: PostgreSQL + Drizzle ORM
- Validation: Zod (`zod/v4`), `drizzle-zod`
- API codegen: Orval (from OpenAPI spec)
- Build: esbuild (CJS bundle)

## Where things live

_Populate as you build — short repo map plus pointers to the source-of-truth file for DB schema, API contracts, theme files, etc._

## Architecture decisions

_Populate as you build — non-obvious choices a reader couldn't infer from the code (3-5 bullets)._

## Product

_Describe the high-level user-facing capabilities of this app once they exist._

## User preferences

- User explicitly requested Python Streamlit, Plotly, six sidebar pages, real January 2025 TLC data, local Parquet caching, and simple working functionality.
- Long wait is only a proxy for cancellation risk. Never present completed-trip data as observed cancellations.

_Populate as you build — explicit user instructions worth remembering across sessions._

## Gotchas

_Populate as you build — sharp edges, "always run X before Y" rules._

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
