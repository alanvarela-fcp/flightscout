# FlightScout

Football talent identification and backtesting platform. Scores young players with a
transparent, configurable model over public data (FBref + Transfermarkt) and validates
the model with point-in-time backtests against a market baseline. Runs 100% locally,
budget €0. Product UI (from Phase 5) is in Portuguese (pt-PT).

Full specification: [docs/BRIEF.md](docs/BRIEF.md) · Working rules: [CLAUDE.md](CLAUDE.md)

## Prerequisites

- Windows/macOS/Linux with [Docker Desktop](https://docs.docker.com/desktop/) running
- [uv](https://docs.astral.sh/uv/) (manages Python 3.11 automatically)
- GNU Make (`winget install ezwinports.make` on Windows) and git

## Setup (8 steps)

1. Clone the repo and `cd` into it
2. `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`)
3. `make setup` — install backend dependencies
4. `make db-up` — start PostgreSQL 16 in Docker
5. `make migrate` — apply database migrations
6. `make test` — everything should pass
7. `make dev` — API at http://localhost:8000 (docs at /docs)
8. Open http://localhost:8000/health — expect `{"status":"ok","db":"ok"}`

## Commands

| Command | What it does |
|---|---|
| `make help` | list all targets |
| `make db-up` / `make db-down` / `make db-logs` | manage the Postgres container |
| `make dev` | run the API with reload |
| `make test` / `make lint` | pytest / ruff |
| `make ingest` / `make refresh` | data ingestion (Phase 1) |
| `make score AS_OF=2023-07-01` | scoring run (Phase 2) |
| `make backtest` | point-in-time backtest (Phase 3) |

Optional pgAdmin: `docker compose --profile admin up -d` → http://localhost:5050.

## Structure

    backend/   Python 3.11 · FastAPI · SQLAlchemy + Alembic · Typer CLI · pytest
    frontend/  React + Vite + TS + Tailwind + Recharts (Phase 5)
    docs/      BRIEF.md (full spec) and implementation plans

## Roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Skeleton: repo, Docker Postgres, Alembic, Makefile, README | done |
| 1 | Ingestion: FBref + Transfermarkt, entity resolution, snapshots | next |
| 2 | Scoring engine (as-of-date, anti-leakage proven by tests) | |
| 3 | Backtest: matched baseline + naive strategies | |
| 4 | REST API | |
| 5 | Frontend (pt-PT) | |
| 6 | LLM summaries + polish | |
