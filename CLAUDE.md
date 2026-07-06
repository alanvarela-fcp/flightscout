# CLAUDE.md — FlightScout

Football talent-identification and backtesting platform. Personal project, €0 budget, runs 100% locally. The full specification lives in [flightscout_claude_code_prompt.md](flightscout_claude_code_prompt.md) ("the BRIEF") — read it before starting any phase; this file is only the operating summary.

**Languages:** product UI in pt-PT (all strings in one i18n dictionary from day one). Code, comments, commits, docs in English. Conversation with the owner in Portuguese (pt-PT).

## Rule #1 — Point-in-time integrity (anti-leakage)

The backtest is worthless if future data leaks into past decisions. Non-negotiable:

- Every fact is stored with the season/date it **refers to** plus retrieval metadata. Transfermarkt market values are stored as the full historical valuation time series, never just the current value.
- Scoring and backtesting read the DB **only** through a single data-access layer that takes an `as_of_date` parameter and physically cannot return rows referring to periods after it. No direct table/ORM access from the scoring or backtest engines.
- Age, contract expiry, club, league level: always computed as-of the cutoff date.
- Leakage unit tests are mandatory and must stay green (e.g., insert a 2025 stat row, run scoring as-of 2023-07-01, assert it is invisible).

## Scraping constraints

- Sources: FBref (prefer the `soccerdata` library) and Transfermarkt (custom or open-source scraper). Scraping only — no paid APIs, no paid proxies.
- Politeness: minimum 3–6 s between requests; clear User-Agent; raw responses cached to disk so a full re-run never re-hits the sites; resume-on-failure.
- All scraping isolated behind adapters (`backend/app/ingest/`) — these sites break often; fixes must stay localized.
- Parsers tested against saved HTML fixtures in `backend/tests/fixtures/` (site changes are caught by re-recording fixtures, not in production runs).

## Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy + Alembic, Typer CLI (`backend/cli.py`), pytest, ruff, type hints throughout.
- **DB:** PostgreSQL 16 via Docker Compose (optional pgAdmin).
- **Frontend:** React + Vite + TypeScript, TailwindCSS, Recharts. Clean/modern light theme, one accent color, Linear/Notion polish.
- **LLM:** Google Gemini free tier, key via `.env`; every LLM feature degrades gracefully when the key/quota is missing (subtle notice, never an error page).
- **Monorepo:** `backend/` (`app/{api,ingest,scoring,backtest,llm,models}`), `frontend/`, `docker-compose.yml`, `Makefile` (`db-up`, `ingest`, `refresh`, `score`, `backtest`, `dev`, `test`), `README.md` (setup in <10 steps).
- **Git:** private GitHub repo, Conventional Commits.

## Other hard rules

- **No ML in v1** — scoring is a transparent, user-configurable weighted model; every ranking fully explainable (score 0–100, breakdown per feature group, A/B/C data-completeness tier).
- **Goalkeepers excluded** in v1 (flag in DB, filter everywhere).
- **CLI-first data ops:** ingest/refresh/score/backtest are resumable CLI commands with progress output; the UI only reads results.
- **Snapshot-based updates:** `make refresh` creates a new dated snapshot; no schedulers/cron in v1.
- Single local user, no auth — but don't paint the architecture into a corner.
- v1 non-goals (do **not** build placeholders): auth/multi-user, cloud, StatsBomb, video, goalkeepers, ML, social media, e-mail, mobile app.

## Scope anchors

- **Leagues (9):** Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Primeira Liga, Eredivisie, Belgian Pro League, Ekstraklasa. Feature availability is heterogeneous by league — schema and scoring must tolerate nulls and expose per-player data completeness.
- **Seasons:** 2017-18 → 2025-26 where available.
- **Reference backtest:** cutoff 2023-07-01 (model sees nothing after it), evaluation window 2023-24 → 2025-26. Architecture must support arbitrary cutoffs.
- **Backtest design:** universe = outfield players with ≥900 league minutes in the cutoff season; portfolio = top 25 (store top 100); matched peer baseline (position group, age ±1, value ±30%, similar league tier); must also beat two naive strategies to count as signal.

## Phases (build in order; verify each before the next)

0. **Skeleton** — repo structure, Docker Compose Postgres, Alembic baseline, Makefile, README.
1. **Ingestion** — FBref + Transfermarkt adapters (incl. valuation history), raw-response cache, entity resolution + unmatched review queue (CSV-exportable), snapshot bookkeeping. Deliverable: `make ingest` fills the DB (9 leagues, 2017-18 → present) + coverage report.
2. **Scoring** — as-of-date feature computation, percentile normalization (position group × league season), league coefficients, default profile ("Equilibrado"), CLI `score --as-of 2023-07-01`. Leakage tests green.
3. **Backtest** — cohort selection, matched baseline, naive strategies, evaluation, runs persisted to `recommendation_log`. Deliverable: full 2023→2026 report (JSON + printed summary).
4. **API** — FastAPI endpoints (rankings, player, search, compare, backtests, watchlists, alerts, profiles, exports).
5. **Frontend** — all seven views of BRIEF §9.
6. **LLM + polish** — Gemini summaries, alert evaluation on refresh, PDF/Excel exports, README walkthrough.

**Working agreement:** at each phase boundary, present a plan and wait for the owner's approval before writing code; at the end of each phase, summarize what was built, show how to verify it, and list known limitations.

## Current state (updated 2026-07-06)

- **Phase 0 complete (2026-07-06).** Repo skeleton, Dockerized Postgres 16, Alembic
  baseline, Makefile, README all verified (`make test`, `make lint`, `/health` db ok).
- Known limitations: frontend not scaffolded (Phase 5); DB-dependent checks are manual
  commands, not pytest; no GitHub remote unless Task 9 optional step was done.
- **Next: Phase 1 — Ingestion** (present plan for approval first, per working agreement).

> Keep this section updated at every phase boundary.
