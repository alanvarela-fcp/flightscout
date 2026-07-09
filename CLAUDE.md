# CLAUDE.md — FlightScout

Football talent-identification and backtesting platform. Personal project, €0 budget, runs 100% locally. The full specification lives in [docs/BRIEF.md](docs/BRIEF.md) ("the BRIEF") — read it before starting any phase; this file is only the operating summary.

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

## Current state (updated 2026-07-08)

**Phase 0 complete.** Repo skeleton, Dockerized Postgres 16, Alembic baseline (+ ruff post-write hooks), FastAPI `/health`, Typer CLI stubs, Makefile, README.

**Phase 1 (Ingestion) in progress** — decomposed into 5 sub-plans under `docs/superpowers/plans/`, executed subagent-driven with per-task + whole-sub-plan reviews. Sub-plans 1–4 DONE; sub-plan 5 (loader) is next.

- **Sub-plan 1 — schema/cache/transport (done):** 10 SQLAlchemy models (`app/models/{reference,facts,ingest}.py`) + one Alembic migration, all with anti-leakage metadata (every fact carries the period it refers to + `retrieved_at`/`snapshot_id`/`source`); 9-league registry (`app/ingest/leagues.py`); season/position normalizers (`app/ingest/normalize.py`); raw-response disk cache (`app/ingest/cache.py`, keyed by `sha1(url)`); polite requests transport (`app/ingest/fetchers.py`, `RequestsFetcher` over the `Fetcher` protocol); `app/data/asof.py` as-of seed + anti-leakage test.
- **Sub-plan 2 — FBref adapter (done):** `app/ingest/browser.py` (undetected-Chrome `BrowserFetcher`, same `Fetcher` protocol), `fbref_urls.py`, `fbref_parse.py` (comment-unwrap + `data-stat`), `fbref.py` (`FbrefPlayerSeason`, one per player-team stint). **GO: cleared FBref's Cloudflare headless, first try.** Real Primeira Liga fixtures + golden tests. Non-Big-5 leagues lack the xG family on FBref (schema tolerates nulls).
- **Sub-plan 3 — Transfermarkt adapter (done):** `tm_values.py` (money/date/height parsers written from scratch), `tm_urls.py`, `tm_parse.py` (row-wise HTML parsers), `tm_json.py` (`/ceapi/` valuation + transfer JSON), `transfermarkt.py` (`TmAdapter`). **GO: plain requests scraped TM, no blocks.** Real fixtures + golden. Deviation from the BRIEF's "prefer soccerdata": we built our own FBref adapter (soccerdata can't deliver the advanced tables or the 4 non-Big-5 leagues) and our own TM adapter.
- **Sub-plan 4 — entity resolution (done):** `names.py` (name normalization), `entity_resolution.py` (`FbrefIdentity`/`TmIdentity`, `score_pair` = name-sim + birth-year, `resolve()` greedy one-to-one + banding, deterministic, nobody dropped), `review_queue.py` (CSV export). v1 matches on **name + birth-year only** (FBref stat pages give only `birth_year`); nationality + club-season overlap are **deferred soft signals** (documented).

**Verification:** `cd backend && uv run pytest -q` → 184 passed; `uv run ruff check .` → clean. **The suite is Docker-independent** — `app/db.py` engine has a `connect_timeout` so `/health` fast-fails when Postgres is down (don't remove it). Docker/Chrome only needed for live re-recording of fixtures and real ingest runs.

**Environment quirks (this machine):** shells inherit a stale PATH after winget installs — refresh from the registry before `docker`/`make`. Docker Desktop's engine hung on first boot once; killing its processes and relaunching fixed it. `grep -P` fails in this Git Bash (locale) — use `cat -A`.

### Next: sub-plan 5 — loader / orchestration / snapshots / coverage

The last piece before the **Stage A gate**. Write a spec-aligned plan and get the owner's approval before code (working agreement). Full task-by-task history + the accumulated per-sub-plan carry-over notes are in **`.superpowers/sdd/progress.md`** — read its "CARRY INTO SUB-PLAN 5" blocks before planning. The load-bearing ones:

- **Schema gap:** `FbrefPlayerSeason` carries `xag` + `birth_year` that `player_season_stats`/`players` have no column for → add an `xag` column via migration; do NOT fabricate a DOB from `birth_year` (leave DOB null for FBref-only players). `player_season_stats.team` is NOT NULL and part of the unique key `(player, league, season, team)`.
- **Anti-leakage (Rule #1) trap:** TM **profile** facts (`contract_expires`, `current_club`) are retrieval-time truth (2026 scrape), NOT historical — the as-of layer must never surface them as facts for a past cutoff. The **only** authoritative dated valuation source is the `/ceapi/` history (fetched once per player, never per season); the squad-page market value is undated — don't persist it as a dated fact.
- **Cache vs refresh collision:** `RawCache` is keyed by `sha1(url)` only and player URLs are season-independent → a `make refresh` snapshot would read stale cached bodies forever. Partition the cache per-snapshot OR invalidate player-scoped entries.
- **Orchestration:** build ONE fetcher per sweep (client reuse), not one per player; catch per-player failures + longer 429 backoff (the fetcher aborts a run on exhausted 429 retries, but is resumable via cache); consider dropping the optional transfers fetch from the default sweep (cuts per-player cost ~⅓). FBref browser: restart the Chrome driver periodically (cache makes restarts free); a full sweep is a multi-day job.
- **Idempotency:** `Transfer`/`InjuryAvailability` have no unique constraint → loader must delete-and-replace per (player, season, snapshot); injuries are spec-optional and currently NOT scraped.
- **Entity resolution persistence:** dedup FBref stints to unique identities + sort inputs deterministically before `resolve()`; fill `entity_matches.candidate_payload` with both birth years + normalized names + score (so a reviewer can adjudicate "Danilo vs Danilo"); set a versioned `method` string (`name_birth_year_v1`); write one review CSV per league-season; **enforce one-to-one at CONFIRM time** (a pending row can point at a TM id already auto-accepted — `entity_matches` has no unique constraint on `tm_player_id`); **manual `confirmed`/`rejected` decisions must survive re-resolution** (never overwritten); thread thresholds from settings, not hardcoded.

### Stage A gate (human authorization before the full sweep)

After sub-plan 5, run the first real ingest on **Primeira Liga, seasons 2022-23 + 2023-24**, and present to the owner: the **coverage report** + the **review-queue CSV**. the owner authorizes before proceeding. Gate criteria: (1) coverage looks sane; (2) **review-queue size** — if too many pairs need manual review, reactivate the nationality (or club-season) signal in entity resolution before Stage C; (3) record Big-5 golden fixtures (Premier League) to validate the FBref xG-family `data-stat` mappings that Primeira Liga couldn't (it lacks those columns). Then **Stage B** (Ekstraklasa, same seasons, another gate) → **Stage C** (full 9-league / 2017-18→2025-26 sweep — a multi-day run; season-ordering decided at the Stage C gate).

### Pending / known limitations
- No private GitHub remote yet (needs `gh` install + auth) — the only unmet Phase 0 item.
- Frontend not scaffolded (Phase 5). DB-dependent checks (migration apply) are manual, not pytest.

> Keep this section updated at every phase boundary.
