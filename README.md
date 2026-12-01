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

## Usage example

With the database up and migrated, ingest one league slice and read the coverage report:

```bash
make ingest SLICE=stage-a          # Primeira Liga, 2022-23 + 2023-24
# equivalent, with explicit scope:
cd backend && uv run python cli.py ingest --leagues "POR-Primeira Liga" --seasons 2022-2023
```

The run prints a per-league coverage table and writes `data/reports/coverage-<snapshot>.json`
plus a review queue (`data/reports/review-queue-*.csv`) of player matches that need a human
decision. Resume an interrupted run with `uv run python cli.py ingest --resume <snapshot_id>`.
Ingestion needs Chrome installed (FBref is fetched through a real browser). `score` and
`backtest` are CLI stubs until Phases 2 and 3.

## Data

This repository contains **code only**. No FBref or Transfermarkt data is distributed:
scraped pages, the response cache and generated reports live in `data/` and in
`backend/tests/fixtures/*/real/`, both git-ignored.

To obtain the data yourself:

- **Database contents:** run `make ingest` (see above). Requests are rate-limited
  (3-7 s apart) and every raw response is cached under `data/cache/`, so re-runs do not
  hit the sites again.
- **Golden-test fixtures (optional):** from `backend/`, run
  `uv run python -m scripts.record_fbref_fixtures` (needs Chrome) and
  `uv run python -m scripts.record_tm_fixtures`. Without them the golden tests skip and
  the rest of the suite still passes.

The data belongs to its respective sources. Check the terms of use of FBref
(Sports Reference) and Transfermarkt before scraping, keep it to personal,
non-commercial use, and do not republish what you collect.

## Structure

    backend/   Python 3.11 · FastAPI · SQLAlchemy + Alembic · Typer CLI · pytest
    frontend/  React + Vite + TS + Tailwind + Recharts (Phase 5)
    docs/      BRIEF.md (full spec) and implementation plans

## Roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Skeleton: repo, Docker Postgres, Alembic, Makefile, README | done |
| 1 | Ingestion: FBref + Transfermarkt, entity resolution, snapshots | pipeline built; staged rollout pending |
| 2 | Scoring engine (as-of-date, anti-leakage proven by tests) | |
| 3 | Backtest: matched baseline + naive strategies | |
| 4 | REST API | |
| 5 | Frontend (pt-PT) | |
| 6 | LLM summaries + polish | |

## License

[MIT](LICENSE) - applies to the source code in this repository, not to any third-party data.
