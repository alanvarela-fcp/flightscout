# FlightScout — Claude Code Project Brief

> **Nota:** cola este documento inteiro como primeiro prompt no Claude Code, dentro de uma pasta vazia chamada `flightscout`. O prompt está em inglês porque os agentes de código trabalham melhor assim; toda a interface do produto fica em português, como definido abaixo.

---

## 1. Context and mission

You are building **FlightScout**, a football (soccer) talent identification and backtesting platform. It is a personal project, intended to later become a sellable product if validated.

The core thesis: the football transfer market is inefficient. A transparent, data-driven scoring model applied to public data can identify systematically undervalued young players. The way to validate this WITHOUT any clients is **backtesting**: freeze the world at a past date, let the model pick players, then measure how those players actually performed in the following seasons against a market baseline.

Primary use case for v1:
1. Ingest public player data (FBref + Transfermarkt) for 9 leagues.
2. Score and rank players with a transparent, user-configurable scoring model.
3. Run point-in-time backtests: cohort selected with data up to 2023, evaluated on real outcomes 2024–2026.
4. Present everything in a clean React web app (Portuguese UI), running locally.

## 2. Hard constraints

- **Budget: €0.** No paid APIs, no paid proxies, no cloud hosting. Everything runs locally.
- **Data sources: scraping only** — FBref (via the `soccerdata` Python library where possible) and Transfermarkt (custom scraper or an open-source scraper library). StatsBomb open data is OUT of scope for v1 (planned v2).
- Scrapers must be polite: rate limiting (min 3–6s between requests), caching of raw responses to disk so a full re-run never re-hits the sites, clear User-Agent, resume-on-failure. Scraping these sites breaks often — isolate scraping code behind adapters so fixes are localized.
- **Runs locally** on the developer's machine. PostgreSQL via Docker Compose. No auth/multi-user in v1 (single local user), but don't paint the architecture into a corner.
- **LLM integration: Google Gemini free tier** (the developer already has this working in another project). API key via `.env`. All LLM features must degrade gracefully if the key is missing or quota is exhausted.
- Private GitHub repo. Conventional commits.

## 3. Scope

### Leagues (v1)
Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Primeira Liga (Portugal), Eredivisie (Netherlands), Belgian Pro League, Ekstraklasa (Poland).

Note: FBref coverage/detail varies by league (advanced stats exist for top-5 + a few others; Ekstraklasa and Belgium may only have standard stats). The schema and scoring must handle **heterogeneous feature availability**: score players on the features available for their league, and expose a data-completeness indicator per player.

### Seasons
Ingest 2017-18 through 2025-26 where available. Backtest design:
- **Selection date:** end of season 2022-23 (cutoff: 2023-07-01). Model sees NOTHING after this date.
- **Evaluation window:** outcomes from 2023-24 through 2025-26.
- Architecture must support arbitrary cutoff dates so additional cohorts (e.g., 2021 → 2024) can be run later.

### Players
All outfield positions. **Goalkeepers excluded in v1** (flag them in DB, filter everywhere). All ages ingested; the scoring model weights age, and the UI can filter (e.g., U23 view).

## 4. Architecture

Monorepo:

```
flightscout/
├── backend/          # Python 3.11+, FastAPI, SQLAlchemy, Alembic migrations
│   ├── app/
│   │   ├── api/          # REST endpoints
│   │   ├── ingest/       # scrapers + adapters (fbref, transfermarkt), raw cache layer
│   │   ├── scoring/      # scoring engine, success-definition engine
│   │   ├── backtest/     # cohort selection, baseline construction, evaluation
│   │   ├── llm/          # Gemini client, player summary generation
│   │   └── models/       # SQLAlchemy models
│   ├── cli.py            # Typer CLI: ingest, refresh, score, backtest commands
│   └── tests/
├── frontend/         # React + Vite + TypeScript, TailwindCSS, Recharts
├── docker-compose.yml    # PostgreSQL 16 + (optional) pgAdmin
├── Makefile              # make db-up, make ingest, make backtest, make dev, make test
└── README.md             # setup in <10 steps
```

- **FastAPI backend** serving a REST API; React frontend consumes it. Run both with `make dev`.
- **CLI-first data operations**: ingestion, scoring runs and backtests are CLI commands (long-running, resumable, with progress output), NOT triggered from the UI in v1. The UI reads results.
- **Update model: snapshot-based.** `make refresh` re-scrapes current-season data and creates a new dated snapshot. No schedulers/cron in v1.

## 5. Data model — non-negotiable principles

### Point-in-time integrity (anti-leakage)
This is the single most important requirement. The backtest is worthless if future data leaks into past decisions.

- Every fact is stored with the **season/date it refers to** AND retrieval metadata. Market values from Transfermarkt must be stored as a **time series of historical valuations** (Transfermarkt publishes valuation history per player — scrape the history, not just the current value).
- All scoring/backtest queries go through a single data-access layer that takes an `as_of_date` parameter and physically cannot return rows referring to periods after it. No direct table access from the scoring engine.
- Age, contract expiry, club, league level: all computed as-of the cutoff date.
- Write unit tests that PROVE leakage is impossible (e.g., insert a 2025 stat row, run scoring as-of 2023-07-01, assert it is invisible).

### Core entities
`players` (with TM id + FBref id, name, DOB, position group, foot, nationality), `clubs`, `leagues` (with a league-strength coefficient table, editable, seeded with sensible defaults — e.g., based on UEFA coefficients or ClubElo-style tiers), `player_season_stats` (one row per player/season/competition, wide table of per-90 and totals, nullable columns for unavailable features), `market_valuations` (player, date, value — full TM history), `transfers`, `injuries_availability` (if scrapeable from TM: games missed per season), `snapshots` (ingestion runs), plus app tables: `watchlists`, `player_notes`, `alerts`, `recommendation_log`, `scoring_profiles`.

### Entity resolution
Matching FBref players to Transfermarkt players is a known hard problem. Build a matcher (name normalization + DOB + nationality + club-season overlap), store match confidence, and keep an `unmatched` review queue exportable to CSV. Do not silently drop unmatched players.

## 6. Scoring engine (transparent, configurable)

**No ML in v1.** The score is a weighted combination of interpretable features, so every ranking is fully explainable.

### Feature groups (compute per player, as-of a date)
1. **Production (per-90, league-adjusted):** goals, assists, xG, xA, npxG, shot-creating actions, progressive passes/carries, key passes, dribbles completed, tackles+interceptions, aerial win % — availability varies by league. All normalized as **percentiles within position group + league season**, then adjusted by league-strength coefficient.
2. **Finishing sustainability:** goals minus xG (persistent overperformance flagged as regression risk; high xG with low goals flagged as potential undervaluation).
3. **Development trajectory:** season-over-season delta of the production percentile (the derivative matters more than the level).
4. **Age & exposure:** age relative to league (dominating at 19 ≫ at 24); senior minutes accumulated before age 21; current-season minutes share (coach-trust proxy).
5. **Reliability/behaviour proxies:** availability % (games not missed through injury/suspension), yellow+red per 90, response to adversity where computable.
6. **Market context:** current TM value, value trajectory (12/24-month change), club size vs. performance mismatch, contract time remaining.

### Scoring profiles (user-configurable "definition of success")
A `scoring_profile` = named set of weights over feature groups **plus** a configurable **success definition** used in backtests, itself a weighted blend of three outcome metrics:
- **Market value growth** (TM value at eval date ÷ value at cutoff),
- **League/club quality jump** (moved to a stronger league or a top-N club),
- **Top-league minutes accumulated** in the evaluation window.

Defaults ship with one sensible profile ("Equilibrado": e.g., 50% value growth / 25% quality jump / 25% minutes), and the user can create/edit profiles in the app (sliders, must sum to 100%). Changing a profile re-ranks players live (server-side recompute; cache feature percentiles so re-weighting is fast).

### Output per player
- **Score 0–100** (percentile of composite within the eligible universe).
- **Tier A/B/C data-completeness badge** (how many feature groups were computable).
- **Score breakdown**: contribution of each feature group (for the explainability UI and radar chart).

## 7. Backtest module

For a given cutoff date + scoring profile:
1. **Universe:** all outfield players with ≥900 league minutes in the season ending at cutoff, in covered leagues.
2. **Portfolio:** top 25 by score. Also store top 100 for sensitivity analysis.
3. **Baseline (critical):** for each portfolio player, construct a matched peer group (same position group, age ±1 year, market value within ±30%, similar league tier at cutoff). Baseline outcome = median success metric of the peer group. This answers: *did the model beat the market's implicit pricing, not just pick players who grew because young players grow?*
4. **Evaluation:** apply the profile's success definition over the evaluation window. Report: portfolio median/mean success vs. baseline, hit rate (% of picks beating their matched baseline), distribution chart, and the full pick list with realized outcomes.
5. **Dumb-heuristic comparisons:** also report the same metrics for two naive strategies — (a) youngest 25 players with most minutes in sub-top-5 leagues, (b) 25 biggest 12-month value gainers. The model must beat these to be considered signal.
6. Persist every backtest run (config + results) to `recommendation_log` so runs are reproducible and auditable.

## 8. LLM features (Gemini free tier, v1)

- **Player summary:** on demand from the player profile page, generate a short Portuguese scouting summary from structured data only (stats, trajectory, score breakdown, flags). Prompt must instruct the model to only reference provided data — no invented facts. Cache summaries in DB.
- **Backtest narrative:** one-paragraph Portuguese explanation of a backtest result.
- Graceful degradation: if no API key / quota exhausted, UI shows the structured data with a subtle notice, never an error page.

## 9. Frontend (React + Vite + TS + Tailwind + Recharts)

**Language: Portuguese (pt-PT).** Keep all strings in a single i18n dictionary file from day one so EN can be added later.

**Aesthetic: clean and modern.** Light theme, generous whitespace, one accent color (suggestion: deep green or petrol blue), Inter or similar typeface, card-based layout, subtle shadows, no clutter. Think Linear/Notion polish, not Football Manager density. Data tables must still be dense enough to be useful: sticky headers, sortable columns, inline sparklines where cheap.

### Views (v1)
1. **Dashboard / Rankings** — main table of ranked players for the active scoring profile. Filters: league, position group, age range, market value range, minutes, data-completeness tier. Columns: rank, player, age, club/league, score, score trend, TM value, value trend. Row click → profile.
2. **Pesquisa de jogador** — search any player by name; result page shows the player's **rank and score under the current parameters**, where they sit in the distribution (percentile visual), and their score breakdown. This is the "search a player → get a ranking" feature and must work even for players outside the top lists.
3. **Perfil de jogador** — header (photo placeholder, bio, club, contract, TM value + history line chart), radar chart of feature-group percentiles, score breakdown bars, season-by-season stats table, value & score evolution over time, availability/discipline flags, LLM summary button, add-to-watchlist, "jogadores semelhantes" (cosine similarity on the feature-percentile vector, same position group).
4. **Comparação** — 2–3 players side by side: overlaid radar charts, stat table, value trajectories.
5. **Backtest** — list of runs; run detail page with portfolio vs. baseline vs. naive strategies (bar + distribution charts), hit rate, scatter of score-at-cutoff vs. realized outcome (this is the key "value relevance" scatter: does a higher score actually predict a better outcome?), full pick table with per-player realized results.
6. **Watchlist e alertas** — watchlists with personal notes per player; alert rules ("score crossed X", "value changed >20%", "moved club") evaluated on each `make refresh`, shown as an in-app inbox (no email in v1).
7. **Definições** — scoring profile editor (weight sliders for feature groups and for the success definition, live re-rank preview), league coefficient table editor, data snapshot status.

### Charts
Radar (player feature groups), line (value/score over time), scatter (score vs. outcome in backtests; value vs. score in rankings for undervaluation spotting), distribution/histogram (backtest outcomes). All via Recharts.

### Exports
Player profile → PDF (print stylesheet is acceptable in v1). Rankings and backtest results → Excel/CSV download.

## 10. Testing & quality (pragmatic)

- Unit tests are REQUIRED for: the anti-leakage data-access layer (the leakage test described in §5), the scoring engine (percentile math, weight application, profile changes), baseline matching, and success-metric computation.
- Scrapers: at minimum, fixture-based parser tests (saved HTML samples in `tests/fixtures/`) so site changes are caught by re-recording fixtures, not in production runs.
- No CI pipeline needed in v1; `make test` must pass locally.
- Type hints throughout backend; `ruff` for linting.

## 11. Build order (work in this sequence, verify each phase before the next)

1. **Phase 0 — Skeleton:** repo structure, Docker Compose Postgres, Alembic baseline, Makefile, README.
2. **Phase 1 — Ingestion:** FBref adapter (via `soccerdata`) + Transfermarkt adapter (incl. valuation history), raw-response caching, entity resolution + review queue, snapshot bookkeeping. Deliverable: `make ingest` fills the DB for all 9 leagues, 2017-18 →  present. Print coverage report (players, seasons, match rate, feature availability per league).
3. **Phase 2 — Scoring:** feature computation as-of-date, percentile normalization, league coefficients, default profile, CLI `score --as-of 2023-07-01`. Leakage tests green.
4. **Phase 3 — Backtest:** cohort selection, matched baseline, naive strategies, evaluation, persisted runs. Deliverable: CLI produces the full 2023→2026 backtest report as JSON + printed summary.
5. **Phase 4 — API:** FastAPI endpoints for rankings, player, search, compare, backtests, watchlists, alerts, profiles, exports.
6. **Phase 5 — Frontend:** all views in §9.
7. **Phase 6 — LLM + polish:** Gemini summaries, alerts evaluation on refresh, PDF/Excel exports, README walkthrough.

At the end of each phase, summarize what was built, show how to verify it, and list known limitations before moving on.

## 12. Explicit non-goals for v1
No authentication/multi-user, no cloud deployment, no StatsBomb event data, no video, no goalkeepers, no ML models, no social-media analysis, no email notifications, no mobile app. Do not build placeholders for these; keep the code open to them.
