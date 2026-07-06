# FlightScout Phase 1 — Ingestion: Design / Spec

**Status:** approved in brainstorming 2026-07-06; awaiting the owner's written-spec review before the implementation plan is written.

**Scope:** Phase 1 of the FlightScout build order (BRIEF §11). Fill the database with player, club, stats, and market-value data for 9 leagues across 2017-18 → 2025-26, through isolated scraping adapters, with point-in-time integrity, entity resolution, snapshot bookkeeping, and a coverage report. No scoring, no backtest, no API/UI (later phases).

**Languages:** code/comments/commits/docs in English; product UI (later phases) in pt-PT.

---

## 1. Decisions locked (with rationale)

These were settled during brainstorming and drive the rest of the design.

1. **Own browser-backed FBref adapter** (not `soccerdata` as a runtime dependency). Research (2026-07-06) found `soccerdata` v1.9.0 (a) now requires Selenium + undetected-Chrome because FBref serves Cloudflare challenges, (b) natively supports only 5 of our 9 leagues, and (c) does **not** scrape the advanced stat tables (passing, passing_types, GCA/SCA, defense, possession) that the BRIEF §6 scoring model needs. Because `soccerdata` alone cannot deliver the feature set or the league coverage, we build one owned adapter for all 9 leagues and all stat tables, borrowing the proven undetected-Chrome transport technique. This is a conscious, justified deviation from the BRIEF's "prefer soccerdata" line.
2. **Custom Transfermarkt adapter.** Market-value **history** comes from the confirmed-live JSON endpoint `GET /ceapi/marketValueDevelopment/graph/<playerId>` (full time series in one call per player, no auth). Profile/transfer/squad data via HTML parsing modeled on the MIT-licensed `felipeall/transfermarkt-api` selectors, re-implemented inside our adapter with our own cache/politeness/resume. Plain `httpx` first; browser fallback only if we observe blocking.
3. **Seasons 2017-18 → 2025-26**, architecture supports arbitrary cutoffs (BRIEF §3).
4. **Unmatched-player policy:** FBref players we cannot confidently match to TM are still ingested and scorable on FBref-only features; market-context features are null and their data-completeness tier drops (A/B/C, BRIEF §6). They appear in rankings with a lower-tier badge but are **excluded from the backtest universe** (which requires a market value for the matched peer baseline). Never silently dropped; always in the review queue.
5. **Entity-resolution thresholds (starting point, tunable):** auto-accept ≥ 0.90; 0.70–0.90 → review queue; < 0.70 → unmatched (FBref-only).
6. **The loader ingests everything, unfiltered.** Every player FBref/TM exposes is stored — all positions, all minutes, goalkeepers included (flagged `is_goalkeeper`). Eligibility filtering (≥ 900 league minutes, outfield-only, backtest-universe selection) belongs to Phases 2/3 and never to the ingestion layer. This keeps the raw store complete and lets later phases redefine eligibility without re-scraping.

---

## 2. Architecture overview

A CLI-first ingestion pipeline. `make ingest` (a Typer command) orchestrates, per league × season: **fetch** (adapters, disk-cached) → **parse** → **normalize** → **entity-resolve** → **load** into Postgres, all wrapped in a *snapshot* record, resumable, ending with a coverage report and a review-queue CSV. All scraping is isolated behind adapters in `backend/app/ingest/`. The UI (later phases) only reads results. No schedulers/cron (BRIEF §4); `make refresh` creates a new dated snapshot.

---

## 3. Module layout (`backend/app/ingest/`)

Each module has one responsibility and a small, testable interface.

- **`leagues.py`** — the single source of truth for the 9 leagues: canonical code, FBref competition name, TM competition code, default strength coefficient, season-start/end months. All identifiers live here so the rest of the pipeline is league-agnostic.
- **`cache.py`** — raw-response disk cache. Key = normalized URL/request key. Stores raw bytes **plus retrieval metadata** (url, `fetched_at`, HTTP status, source). Read-through: cached (and fresh per policy) → return; else fetch via the transport, store, return. A full re-run never re-hits the sites.
- **`fetchers.py`** — polite transports behind one `Fetcher` protocol: `RequestsFetcher` (httpx + clear User-Agent + 3–6 s randomized delay + retry/backoff) for Transfermarkt; `BrowserFetcher` (seleniumbase undetected-Chrome + 7 s delay) for FBref. `cache.py` depends on the protocol, not the concrete class.
- **`fbref.py`** — FBref adapter. Given (league, season), builds the stat-table URLs, fetches via `BrowserFetcher` (through the cache), and parses the 9 tables (`standard, shooting, passing, passing_types, gca, defense, possession, playing_time, misc`) into normalized player-season records. Missing tables → nulls (heterogeneous availability by league). Emits typed records (dataclasses/`TypedDict`), never ORM objects.
- **`transfermarkt.py`** — TM adapter. competition → clubs (per season) → squads (enumerate players); player profile (full name, DOB, nationality, position, current club, contract, foot, height); market-value **history** via `/ceapi/`. Emits typed records.
- **`entity_resolution.py`** — FBref↔TM matcher. Name normalization + DOB + nationality + club-season overlap → confidence 0–1. Auto-accept, review, or unmatched per the thresholds. Manual overrides persist.
- **`normalize.py`** — shared helpers: name normalization (unidecode, casefold, strip punctuation, "Last, First" handling), season-code parsing (FBref `2223` ↔ canonical), position-group mapping (+ goalkeeper flag), value parsing.
- **`pipeline.py`** — the resumable orchestrator. Iterates leagues × seasons, calls the adapters, resolves entities, upserts within a snapshot, prints progress, resumes after failure using `ingest_progress`.
- **`coverage.py`** — coverage-report generator (players, seasons, match rate, per-league feature availability).
- **`review_queue.py`** — CSV export of unmatched / low-confidence matches.

---

## 4. Data model (SQLAlchemy models + one Alembic migration)

**Anti-leakage backbone (BRIEF §5, Rule #1):** every fact table carries **(a) the period it refers to** and **(b) retrieval metadata** (`retrieved_at`, `snapshot_id`, `source`). Phase 1 only needs to *store* these faithfully; the physical as-of-date data-access layer that reads them is Phase 2. Seasons are stored as `season_start_year` (int, e.g. `2022` for 2022-23) for cheap as-of comparisons, plus a `season_label` (e.g. `"2022-2023"`) for display.

Tables created in Phase 1:

- **`leagues`** — `id`, `code` (unique, e.g. `ENG-Premier League`), `name`, `country`, `strength_coefficient` (float, editable, seeded with sensible defaults), `fbref_name`, `tm_competition_code` (nullable), `season_start_month`, `season_end_month`.
- **`clubs`** — `id`, `tm_club_id` (int, nullable, unique), `fbref_id` (str, nullable, unique), `name`, `country` (nullable), `retrieved_at`. (Club↔league membership changes by season and is captured on the season rows / valuations, not as a mutable field here — avoids leakage; a `club_season` table can be added later if needed.)
- **`players`** — `id`, `fbref_id` (nullable, unique), `tm_player_id` (nullable, unique), `full_name`, `normalized_name` (indexed), `date_of_birth` (nullable), `nationality` (nullable), `position_group` (`DF`/`MF`/`FW`/`GK`), `is_goalkeeper` (bool), `foot` (nullable), `height_cm` (nullable), `created_at`, `updated_at`.
- **`player_season_stats`** — wide, **nullable** columns. `id`, `player_id`, `league_id`, `season_start_year`, `season_label`, `team` (str), `club_id` (nullable FK). Stat columns store **raw totals + minutes** (per-90 and percentiles are derived in Phase 2 — Phase 1 stays a pure loader): `minutes, starts, matches, goals, assists, xg, npxg, xa, sca, gca, progressive_passes, progressive_carries, key_passes, tackles, interceptions, aerials_won, aerials_won_pct, yellow_cards, red_cards, …` (final column list mirrors the 9 FBref tables). Plus `source` (`"fbref"`), `retrieved_at`, `snapshot_id`. Unique on `(player_id, league_id, season_start_year, team)`.
- **`market_valuations`** — `id`, `player_id`, `valuation_date` (refers-to), `value_eur` (bigint), `club_at_date` (str, nullable), `club_id` (nullable), `source` (`"transfermarkt"`), `retrieved_at`, `snapshot_id`. **Full TM history → many rows per player**, never just the current value. Unique on `(player_id, valuation_date)`.
- **`transfers`** *(optional; only if reliably scrapeable)* — `id`, `player_id`, `transfer_date`, `from_club`, `to_club`, `fee_eur` (nullable), `is_loan` (bool), `source`, `retrieved_at`, `snapshot_id`.
- **`injuries_availability`** *(optional; only if reliably scrapeable)* — `id`, `player_id`, `season_start_year`, `games_missed` (nullable), `days_missed` (nullable), `reason` (nullable), `source`, `retrieved_at`, `snapshot_id`.
- **`snapshots`** — `id`, `created_at`, `kind` (`full`/`refresh`/`slice`), `status` (`running`/`completed`/`failed`/`partial`), `leagues` (json), `seasons` (json), `notes`.
- **`ingest_progress`** — resume granularity. `id`, `snapshot_id`, `league_code`, `season_start_year`, `stage` (`fbref`/`tm`/`resolved`/`loaded`), `status`, `error` (nullable), `updated_at`. A killed run resumes by skipping completed units (and never re-fetching, thanks to the cache).
- **`entity_matches`** — `id`, `fbref_id`, `tm_player_id` (nullable), `player_id` (nullable until confirmed), `confidence` (float), `method` (str), `status` (`auto_accepted`/`pending_review`/`confirmed`/`rejected`/`unmatched`), `candidate_payload` (json, for review), `reviewer_note` (nullable), `created_at`, `updated_at`. The **review queue** is the set with status `pending_review`/`unmatched`, exportable to CSV.

**Deferred to later phases (YAGNI, not built in Phase 1):** `watchlists`, `player_notes`, `alerts`, `recommendation_log`, `scoring_profiles` — created in the phases that use them (3/4/5). The schema above leaves room for them without rework.

---

## 5. Data flow (one league-season)

1. `pipeline` picks a (league, season) not yet completed in this snapshot (from `ingest_progress`).
2. **FBref:** fetch each stat table (browser, cached) → parse → merge into player-season records keyed by FBref id. The loader stores **every** player found — all positions, all minutes, goalkeepers flagged; no eligibility/minutes filtering here (that is Phase 2/3, per decision 6).
3. **Transfermarkt:** competition → clubs → squads to enumerate players; per player, fetch profile + market-value history (httpx, cached).
4. **Entity resolution:** match FBref ↔ TM (name + DOB + nationality + club-season overlap); auto-accept, queue, or mark unmatched.
5. **Load:** upsert players, clubs, `player_season_stats`, `market_valuations`, and (if available) transfers/injuries — every row tagged with `snapshot_id`, `retrieved_at`, and its refers-to period.
6. Mark the (league, season) unit done in `ingest_progress` (resume checkpoint).
7. After all units: generate the coverage report + review-queue CSV.

---

## 6. Entity resolution

- **Normalization:** unidecode, casefold, strip punctuation, handle "Last, First" and name-order variance.
- **Candidate generation:** club-season roster overlap + a global normalized-name index.
- **Scoring:** weighted 0–1 over exact DOB match (strong), name similarity (token/Levenshtein via `rapidfuzz`), nationality match, club-season overlap.
- **Bands:** ≥ 0.90 auto-accept; 0.70–0.90 → review queue; < 0.70 → unmatched (FBref-only). Thresholds are config, not hardcoded magic numbers. Manual confirmations/rejections persist and win over auto-matching.

---

## 7. Caching, politeness, resume

- **Cache:** raw responses on disk under `data/cache/{source}/…`. **`data/` is added to `.gitignore` before the first scrape** (carried recommendation from the Phase 0 final review — a large cache accidentally committed is the classic failure here). Historical/complete data cached indefinitely; current season honors a max-age.
- **Politeness:** TM 3–6 s randomized; FBref 7 s (browser). Clear User-Agent. Retry with backoff on transient errors.
- **Resume:** the snapshot + `ingest_progress` record completion per (league, season) and stage; a killed run resumes without re-fetching (cache) or re-processing completed units.

---

## 8. Error handling

- Site-structure changes are caught by **fixture tests**, not in production. Missing tables → nulls, logged, surfaced in coverage.
- Network errors → retry, then skip-and-log the unit (never abort the whole run).
- FBref Cloudflare challenge detected (challenge-page signature) → backoff/alert rather than silently storing a challenge page as data.
- Goalkeepers → ingested with `is_goalkeeper = true`, filtered everywhere in scoring (BRIEF: flag in DB, filter everywhere).

---

## 9. Staged rollout with human-in-the-loop gates

The adapter is built for all 9 leagues and arbitrary cutoffs regardless, but the *runs* are gated:

- **Stage A — prove the machine.** Ingest **Primeira Liga (Portugal), seasons 2022-23 and 2023-24**. Deliverable: DB filled for that slice + coverage report + review-queue CSV. **Gate: present both to the owner; wait for authorization.** (Portuguese players make the review queue easy for the owner to eyeball, and being non-Big-5 it already exercises the custom league config and thinner FBref coverage.)
- **Stage B — prove a hard league.** Ingest **Ekstraklasa (Poland), seasons 2022-23 and 2023-24**. Confirm smaller leagues have usable advanced-stat availability and matching. Deliverable: coverage + review queue. **Gate: present to the owner; wait for authorization.**
- **Stage C — full sweep.** Only after A and B are approved: all 9 leagues, 2017-18 → 2025-26. At the mandated politeness (TM 3–6 s per player, and per-player TM calls dominate) this is realistically a **multi-day run**, not a single night. The season-ordering strategy — recent seasons first (fastest path to a usable backtest) vs. full history in one pass — is decided at the Stage C gate, not now. Final coverage report.

---

## 10. Testing (BRIEF §10)

- **Fixture-based parser tests:** saved FBref HTML and TM HTML/JSON in `backend/tests/fixtures/`; site changes are caught by re-recording fixtures, not in production.
- **Entity-resolution unit tests:** known match/non-match cases; name-normalization edge cases (diacritics, "Last, First", Jr/Sr, one-name players).
- **Cache tests:** read-through, no re-fetch when cached, `no_store`/`no_cache` behavior.
- **Early anti-leakage pattern test:** insert a 2025 stat row and a valuation dated after a cutoff; a thin as-of helper must exclude them — establishes the Rule #1 pattern now, ahead of the full Phase 2 data-access layer.
- No live scraping in tests (all fixtures). `make test` stays green without Docker/Chrome.

---

## 11. Deliverable (BRIEF §11 Phase 1)

`make ingest` (flags `--leagues`, `--seasons`, `--slice`, resumable) fills the DB and prints a coverage report: players, seasons, match rate, and feature availability per league. Validate via Stage A → gate → Stage B → gate → Stage C.

---

## 12. Dependencies and risks

- **New dependencies:** `seleniumbase` (undetected-Chrome transport), `lxml` + `pandas` (table parsing), `httpx` (promote from dev group), `unidecode`, `rapidfuzz`. **Chrome required on the host** (not in the backend container). All versions pinned; all scraping isolated behind adapters. README prerequisites updated in Phase 1.
- **Risks:** exact TM competition codes and FBref competition names for the 4 non-Big-5 leagues are unconfirmed — the adapter verifies them against the sites; failures stay localized. FBref may not publish advanced tables for Ekstraklasa/Belgium at all — the schema tolerates nulls and coverage exposes it (this is exactly what Stage B verifies before the full sweep). Cloudflare blocking could worsen — browser fallback is already the design.

---

## 13. Out of scope for Phase 1

Scoring/percentiles (Phase 2), backtest (Phase 3), API/frontend (4/5), LLM (6). The full as-of-date data-access layer (Phase 2) — Phase 1 stores the metadata that makes it possible plus the early pattern test. The deferred app tables listed in §4.

---

## 14. Implementation-plan note

Phase 1 is large. The implementation plan will be decomposed into chained sub-plans, each with an independently testable deliverable: (1) schema + migration + cache + the requests transport + leagues registry + core normalizers (season-code, position group), (2) FBref adapter incl. the undetected-Chrome browser transport, (3) TM adapter, (4) entity resolution + name normalization + review queue, (5) orchestration + snapshots + coverage + staged rollout. Each sub-plan is a normal spec→plan→review cycle within Phase 1.
