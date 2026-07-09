# FlightScout Phase 1 — Sub-plan 5: Loader / Orchestration / Snapshots / Coverage — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the typed records the adapters already produce into idempotent Postgres rows inside a resumable *snapshot*, with entity-resolution persisted, ending in a coverage report + per-league review-queue CSVs — so `make ingest` fills the DB for real.

**Architecture:** A CLI-first orchestrator. Per (league × season): **fetch** (FBref browser + TM requests, disk-cached) → **parse** → **entity-resolve** (on squad data alone) → fetch TM profile+valuations **only for auto-accepted matches** → **load** (idempotent upserts) → checkpoint in `ingest_progress`. All wrapped in a `Snapshot`, resumable, error-isolated per unit and per player. Everything is unit-tested **without Docker, Chrome, or network**: in-memory SQLite (the pattern already in `tests/test_asof_leakage.py`) plus injected fake adapters.

**Tech Stack:** Python 3.11, SQLAlchemy 2.0 (ORM), Alembic, Typer, pytest. All backend commands run with `uv run …` from `backend/`.

## Global Constraints

- Python 3.11+, full type hints; `ruff` clean (`select = ["E","F","I","UP","B"]`, line-length 100) — run `uv run ruff check .` before every commit.
- Conventional Commits; every commit body ends with `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- `make test` must pass **without Docker, Chrome, or network** — loader/pipeline tests use in-memory SQLite (`create_engine("sqlite://")`) + injected fake adapters; no real fetchers, no fixtures re-recorded.
- **Rule #1 (anti-leakage):** only dated `/ceapi/` valuations are persisted as facts. The squad-page market value (undated) and TM profile facts (`contract_expires`, `current_club` — retrieval-time truth) are **never** stored as historical facts. The Phase-1 `Player` schema has no columns for them, so they are simply not loaded.
- **Never silently drop a player:** every FBref player is loaded (matched or not); every non-auto match lands in the review-queue CSV and an `entity_matches` row.
- **Entity-resolution thresholds come from settings, not hardcoded:** `auto ≥ 0.90`, `review 0.70–0.90`, `margin 0.05` (verbatim from the spec; threaded via `config.py`).
- **Manual review decisions win:** re-resolution must never overwrite an `entity_matches` row whose status is `confirmed` or `rejected`.

**Repo:** `<repo>`. Backend root: `backend/`. Base commit before Task 1: current `main` HEAD (SP4 complete, `85f157e` + docs).

## Confirmed scope decisions (the owner, 2026-07-09)

1. **`refresh` is functional now** (new snapshot + current-season re-run with cache-freshness bypass). The **`apply-reviews`** step (fetch valuations for matches the owner confirms) is a **separate later sub-plan** — but it is a **HARD GATE before Stage C**: the owner's Stage A/B confirmations must be applied before the full sweep. Recorded in §"Deliverable & gates" and to be carried into the ledger.
2. **Transfers are opt-in** (`--with-transfers`, default OFF) — cuts per-player TM cost by ~⅓ (default sweep = profile + valuations = 2 req per auto-accepted player).
3. **TM profile+valuations fetched only for auto-accepted matches.** Pending-review players get an `entity_matches` row with a full `candidate_payload` (enough to adjudicate) but no valuations until `apply-reviews` runs.

## Carry-in notes honored (from the SP1–SP4 ledger)

- `xag` column missing on `player_season_stats` → **Task 1** adds it via migration; DOB stays **null** for FBref-only players (never fabricated from `birth_year`).
- `player_season_stats.team` is NOT NULL and part of `uq_player_season_team` → the pipeline **drops teamless stints** before load (the adapter already skips them; defense-in-depth).
- `Transfer`/`InjuryAvailability` have no unique constraint → **delete-and-replace per (player, snapshot)** (Task 4). Injuries are spec-optional and **not scraped** in v1.
- Cache-vs-refresh collision (`sha1(url)` keying, season-independent player URLs) → **Task 2** freshness policy (`cache_max_age_seconds`), no Fetcher-protocol/adapter change.
- One fetcher per sweep (client reuse); per-player failure isolated; run never aborts; resume via cache; periodic Chrome-driver restart per league-season (**Tasks 8–9**).
- ER: `candidate_payload` (both birth years, normalized names, score), versioned `method="name_birth_year_v1"`, one review CSV per league-season, deterministic input sort, load-time one-to-one guard on `tm_player_id` (**Tasks 5–7**).
- Silent `_to_int`/`_to_float` coercion → surfaced as **per-column null-rate** in coverage (**Task 6**); a true coercion-vs-absence counter needs adapter instrumentation and stays **deferred** (documented).

---

### Task 1: Add `xag` column to `player_season_stats`

**Files:**
- Modify: `backend/app/models/facts.py` (add `xag` column after `xa`)
- Create: `backend/alembic/versions/<generated>_add_xag_column.py`
- Test: `backend/tests/test_models_metadata.py` (extend)

**Interfaces:**
- Produces: `PlayerSeasonStats.xag: Mapped[float | None]` — consumed by the loader (Task 4) mapping `FbrefPlayerSeason.xag`.

- [ ] **Step 1: Write the failing test** — append to `backend/tests/test_models_metadata.py`:

```python
def test_player_season_stats_has_xag() -> None:
    cols = Base.metadata.tables["player_season_stats"].columns
    assert "xag" in cols
    assert cols["xag"].nullable is True
```

- [ ] **Step 2: Run to verify it fails**

Run (from `backend/`): `uv run pytest tests/test_models_metadata.py::test_player_season_stats_has_xag -q`
Expected: FAIL — `KeyError: 'xag'`.

- [ ] **Step 3: Add the model column** — in `backend/app/models/facts.py`, immediately after the `xa` line (line 46):

```python
    xag: Mapped[float | None] = mapped_column(Float, nullable=True)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/test_models_metadata.py -q` → PASS.

- [ ] **Step 5: Generate and fill the migration**

Run (from `backend/`): `uv run alembic revision -m "add xag column to player_season_stats"` (no DB needed; `down_revision` auto-set to head `282e29b30214`).
Then set the body of the generated file:

```python
def upgrade() -> None:
    op.add_column(
        "player_season_stats",
        sa.Column("xag", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("player_season_stats", "xag")
```

Verify `down_revision = "282e29b30214"` in the generated file. Run `uv run ruff check alembic/versions/` (the post-write hook may already fix imports).

- [ ] **Step 6: Commit**

```bash
git add app/models/facts.py alembic/versions/ tests/test_models_metadata.py
git commit -m "feat(schema): add xag column to player_season_stats"
```

---

### Task 2: Cache-freshness policy on the fetchers (`cache_max_age_seconds`)

**Files:**
- Modify: `backend/app/ingest/fetchers.py`
- Modify: `backend/app/ingest/browser.py`
- Test: `backend/tests/ingest/test_fetchers.py` (extend), `backend/tests/ingest/test_browser.py` (extend)

**Interfaces:**
- Consumes: `CachedResponse.fetched_at` (ISO-8601 string, already stored).
- Produces: `RequestsFetcher(..., cache_max_age_seconds: float | None = None, clock: Callable[[], datetime] = ...)` and `BrowserFetcher(..., cache_max_age_seconds: float | None = None, clock=...)`. When set, a cached entry older than the limit is treated as a miss and re-fetched. `None` = cache forever (the `ingest` default). Tasks 8–9 build the `refresh` fetchers with a short limit.

**Why:** `RawCache` keys on `sha1(url)` and player URLs are season-independent, so a `make refresh` would read stale player bodies forever. A freshness limit on the fetcher (which owns the cache read) fixes this **without** touching the `Fetcher` protocol signature or any adapter call site — `refresh` only re-runs the current season, so a small limit re-fetches everything fresh there while historical seasons are never revisited.

- [ ] **Step 1: Write the failing tests** — append to `backend/tests/ingest/test_fetchers.py`:

```python
from datetime import UTC, datetime, timedelta


def test_stale_cache_entry_is_refetched(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    cache.set("tm", "http://x", b"OLD", 200, old)

    calls: list[str] = []

    class _Client:
        headers: dict = {}

        def get(self, url: str):
            calls.append(url)

            class _R:
                status_code = 200
                content = b"NEW"

            return _R()

    f = RequestsFetcher(
        cache, "tm", "UA", 0.0, 0.0, client=_Client(),
        sleep=lambda _s: None, cache_max_age_seconds=60.0,
    )
    assert f.fetch("http://x").content == b"NEW"  # 2h old > 60s -> re-fetch
    assert calls == ["http://x"]


def test_fresh_cache_entry_is_served(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    cache.set("tm", "http://x", b"OLD", 200, datetime.now(UTC).isoformat())

    class _Client:
        headers: dict = {}

        def get(self, url: str):  # must never be called
            raise AssertionError("should not fetch")

    f = RequestsFetcher(
        cache, "tm", "UA", 0.0, 0.0, client=_Client(),
        sleep=lambda _s: None, cache_max_age_seconds=3600.0,
    )
    assert f.fetch("http://x").content == b"OLD"


def test_no_max_age_serves_any_cached_entry(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(days=999)).isoformat()
    cache.set("tm", "http://x", b"OLD", 200, old)

    class _Client:
        headers: dict = {}

        def get(self, url: str):
            raise AssertionError("should not fetch")

    f = RequestsFetcher(cache, "tm", "UA", 0.0, 0.0, client=_Client(), sleep=lambda _s: None)
    assert f.fetch("http://x").content == b"OLD"  # cache_max_age_seconds default None
```

- [ ] **Step 2: Run to verify they fail**

Run: `uv run pytest tests/ingest/test_fetchers.py -q -k max_age or cache_entry` → FAIL (`RequestsFetcher` has no `cache_max_age_seconds`).

- [ ] **Step 3: Implement in `fetchers.py`** — add the import `from datetime import UTC, datetime` (already present) and edit `RequestsFetcher`:

```python
    def __init__(
        self,
        cache: RawCache,
        source: str,
        user_agent: str,
        min_delay: float,
        max_delay: float,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _default_now,
        rng: Callable[[], float] = random.random,
        cache_max_age_seconds: float | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        # ... existing assignments ...
        self._cache_max_age_seconds = cache_max_age_seconds
        self._clock = clock
```

Add a helper and use it in `fetch`:

```python
    def _is_fresh(self, cached: CachedResponse) -> bool:
        if self._cache_max_age_seconds is None:
            return True
        try:
            fetched = datetime.fromisoformat(cached.fetched_at)
        except ValueError:
            return False
        return (self._clock() - fetched).total_seconds() <= self._cache_max_age_seconds
```

In `fetch`, change the cache hit line:

```python
        cached = self._cache.get(self._source, url)
        if cached is not None and self._is_fresh(cached):
            return cached
```

- [ ] **Step 4: Mirror the change in `browser.py`** — add `from datetime import UTC, datetime` (already imported), add the same two params to `BrowserFetcher.__init__` (`cache_max_age_seconds: float | None = None`, `clock: Callable[[], datetime] = lambda: datetime.now(UTC)`), the same `_is_fresh` method, and the same guarded cache-hit line in `fetch`.

- [ ] **Step 5: Add a browser freshness test** — append to `backend/tests/ingest/test_browser.py` a test mirroring `test_stale_cache_entry_is_refetched` using `BrowserFetcher(cache, "fbref", 0.0, page_fetch=..., cache_max_age_seconds=60.0)` where `page_fetch` records calls and returns fresh HTML.

- [ ] **Step 6: Run all transport tests**

Run: `uv run pytest tests/ingest/test_fetchers.py tests/ingest/test_browser.py -q` → PASS.

- [ ] **Step 7: Commit**

```bash
git add app/ingest/fetchers.py app/ingest/browser.py tests/ingest/test_fetchers.py tests/ingest/test_browser.py
git commit -m "feat(ingest): cache-freshness policy on fetchers for refresh"
```

---

### Task 3: Loader — reference upserts (`leagues`, `clubs`, `players`)

**Files:**
- Create: `backend/app/ingest/loader.py`
- Test: `backend/tests/ingest/test_loader_reference.py`

**Interfaces:**
- Consumes: `app.ingest.leagues.League` (dataclass registry), `app.models.reference.{League,Club,Player}` (ORM), `sqlalchemy.orm.Session`.
- Produces:
  - `upsert_league(session, lg: LeagueDC) -> League` — get-or-create ORM league by `code`, seeded from the registry dataclass; returns the ORM row (with `id`).
  - `upsert_club(session, tm_club_id: int, name: str, country: str | None, retrieved_at: datetime) -> Club` — get-or-create by `tm_club_id`.
  - `upsert_player(session, *, fbref_id: str | None, tm_player_id: int | None, full_name: str, normalized_name: str, date_of_birth: date | None, nationality: str | None, position_group: str | None, is_goalkeeper: bool, foot: str | None, height_cm: int | None) -> Player` — get-or-create by `fbref_id` (else by `tm_player_id`); **coalesces** (never overwrites a non-null field with null); attaches `tm_player_id` **only if free** (load-time one-to-one guard). Consumed by Tasks 4, 7.

Import alias to disambiguate the two `League` classes: `from app.ingest.leagues import League as LeagueDC` and `from app.models.reference import League`.

- [ ] **Step 1: Write the failing tests** — `backend/tests/ingest/test_loader_reference.py`:

```python
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.leagues import get_league
from app.ingest.loader import upsert_club, upsert_league, upsert_player
from app.models.base import Base
from app.models.reference import Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_upsert_league_is_idempotent(session: Session) -> None:
    lg = get_league("POR-Primeira Liga")
    a = upsert_league(session, lg)
    session.flush()
    b = upsert_league(session, lg)
    assert a.id == b.id
    assert a.fbref_name == "Primeira Liga"


def test_upsert_club_by_tm_id(session: Session) -> None:
    now = datetime.now(UTC)
    a = upsert_club(session, 294, "Benfica", "Portugal", now)
    session.flush()
    b = upsert_club(session, 294, "SL Benfica", "Portugal", now)
    assert a.id == b.id  # same tm_club_id -> same row


def test_upsert_player_creates_then_coalesces(session: Session) -> None:
    p = upsert_player(
        session, fbref_id="abc123", tm_player_id=None, full_name="Joao Neves",
        normalized_name="joao neves", date_of_birth=None, nationality="POR",
        position_group="MF", is_goalkeeper=False, foot=None, height_cm=None,
    )
    session.flush()
    # Re-upsert with richer TM data attaches tm id + fills nulls, never nulls existing.
    p2 = upsert_player(
        session, fbref_id="abc123", tm_player_id=555, full_name="Joao Neves",
        normalized_name="joao neves", date_of_birth=date(2004, 9, 27), nationality="POR",
        position_group="MF", is_goalkeeper=False, foot="right", height_cm=174,
    )
    assert p.id == p2.id
    assert p2.tm_player_id == 555
    assert p2.date_of_birth == date(2004, 9, 27)
    assert p2.foot == "right"


def test_upsert_player_does_not_steal_taken_tm_id(session: Session) -> None:
    upsert_player(
        session, fbref_id="first", tm_player_id=999, full_name="A", normalized_name="a",
        date_of_birth=None, nationality=None, position_group="FW", is_goalkeeper=False,
        foot=None, height_cm=None,
    )
    session.flush()
    # A different fbref player must NOT grab tm id 999 (load-time one-to-one guard).
    other = upsert_player(
        session, fbref_id="second", tm_player_id=999, full_name="B", normalized_name="b",
        date_of_birth=None, nationality=None, position_group="FW", is_goalkeeper=False,
        foot=None, height_cm=None,
    )
    session.flush()
    assert other.tm_player_id is None
    assert session.query(Player).filter_by(tm_player_id=999).count() == 1
```

- [ ] **Step 2: Run to verify it fails** — `uv run pytest tests/ingest/test_loader_reference.py -q` → FAIL (`No module named 'app.ingest.loader'`).

- [ ] **Step 3: Implement `backend/app/ingest/loader.py`** (reference section):

```python
"""Idempotent upserts from typed ingest records into ORM rows (one snapshot at a time).

Reference upserts (leagues/clubs/players) live here alongside fact upserts and entity-match
persistence — they change together (all part of loading one league-season) and share the
one-to-one identity guards.
"""

import logging
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.leagues import League as LeagueDC
from app.models.reference import Club, League, Player

logger = logging.getLogger(__name__)


def upsert_league(session: Session, lg: LeagueDC) -> League:
    row = session.execute(select(League).where(League.code == lg.code)).scalar_one_or_none()
    if row is not None:
        return row
    row = League(
        code=lg.code,
        name=lg.name,
        country=lg.country,
        strength_coefficient=lg.strength_coefficient,
        fbref_name=lg.fbref_name,
        tm_competition_code=lg.tm_competition_code,
        season_start_month=lg.season_start_month,
        season_end_month=lg.season_end_month,
    )
    session.add(row)
    return row


def upsert_club(
    session: Session, tm_club_id: int, name: str, country: str | None, retrieved_at: datetime
) -> Club:
    row = session.execute(
        select(Club).where(Club.tm_club_id == tm_club_id)
    ).scalar_one_or_none()
    if row is not None:
        return row
    row = Club(tm_club_id=tm_club_id, name=name, country=country, retrieved_at=retrieved_at)
    session.add(row)
    return row


def upsert_player(
    session: Session,
    *,
    fbref_id: str | None,
    tm_player_id: int | None,
    full_name: str,
    normalized_name: str,
    date_of_birth: date | None,
    nationality: str | None,
    position_group: str | None,
    is_goalkeeper: bool,
    foot: str | None,
    height_cm: int | None,
) -> Player:
    row: Player | None = None
    if fbref_id is not None:
        row = session.execute(
            select(Player).where(Player.fbref_id == fbref_id)
        ).scalar_one_or_none()
    if row is None and tm_player_id is not None:
        row = session.execute(
            select(Player).where(Player.tm_player_id == tm_player_id)
        ).scalar_one_or_none()

    # Load-time one-to-one guard: never steal a tm_player_id already held by another player.
    if tm_player_id is not None:
        holder = session.execute(
            select(Player).where(Player.tm_player_id == tm_player_id)
        ).scalar_one_or_none()
        if holder is not None and holder is not row:
            logger.warning(
                "tm_player_id %s already held by player %s; not attaching to fbref %s",
                tm_player_id, holder.id, fbref_id,
            )
            tm_player_id = None

    if row is None:
        row = Player(
            fbref_id=fbref_id,
            tm_player_id=tm_player_id,
            full_name=full_name,
            normalized_name=normalized_name,
            date_of_birth=date_of_birth,
            nationality=nationality,
            position_group=position_group,
            is_goalkeeper=is_goalkeeper,
            foot=foot,
            height_cm=height_cm,
        )
        session.add(row)
        return row

    # Coalesce: fill nulls / attach identity, never overwrite a non-null with null.
    row.fbref_id = row.fbref_id or fbref_id
    row.tm_player_id = row.tm_player_id or tm_player_id
    row.full_name = full_name or row.full_name
    row.normalized_name = normalized_name or row.normalized_name
    row.date_of_birth = date_of_birth or row.date_of_birth
    row.nationality = nationality or row.nationality
    row.position_group = position_group or row.position_group
    row.is_goalkeeper = is_goalkeeper or row.is_goalkeeper
    row.foot = foot or row.foot
    row.height_cm = height_cm or row.height_cm
    return row
```

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/ingest/test_loader_reference.py -q` → PASS. Then `uv run ruff check app/ingest/loader.py`.

- [ ] **Step 5: Commit**

```bash
git add app/ingest/loader.py tests/ingest/test_loader_reference.py
git commit -m "feat(ingest): loader reference upserts (leagues/clubs/players)"
```

---

### Task 4: Loader — fact upserts (`player_season_stats`, `market_valuations`, `transfers`)

**Files:**
- Modify: `backend/app/ingest/loader.py`
- Test: `backend/tests/ingest/test_loader_facts.py`

**Interfaces:**
- Consumes: `FbrefPlayerSeason` (Task-1 `xag` included), `TmValuation`, `TmTransfer`, `app.ingest.normalize.season_label`.
- Produces:
  - `upsert_season_stats(session, *, player_id, league_id, rec: FbrefPlayerSeason, snapshot_id: int | None, retrieved_at) -> None` — idempotent on `(player_id, league_id, season_start_year, team)`; maps every stat column incl. `xag`. Caller guarantees `rec.team is not None`.
  - `upsert_valuation(session, *, player_id, v: TmValuation, snapshot_id, retrieved_at) -> None` — idempotent on `(player_id, valuation_date)`; stores `club_at_date = v.club_name` (undated club string, no id).
  - `replace_transfers(session, *, player_id, transfers: list[TmTransfer], snapshot_id, retrieved_at) -> None` — **delete-and-replace** all rows for `(player_id, snapshot_id)`, then insert (skips transfers with `transfer_date is None`).

- [ ] **Step 1: Write the failing tests** — `backend/tests/ingest/test_loader_facts.py`:

```python
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.loader import replace_transfers, upsert_season_stats, upsert_valuation
from app.ingest.tm_json import TmTransfer, TmValuation
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats, Transfer


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _rec(**kw) -> FbrefPlayerSeason:
    base = dict(fbref_id="p1", league_code="POR-Primeira Liga", season_start_year=2022,
                team="Benfica", minutes=2000, goals=5, xg=4.2, xag=3.1)
    base.update(kw)
    return FbrefPlayerSeason(**base)


def test_season_stats_upsert_is_idempotent(session: Session) -> None:
    now = datetime.now(UTC)
    upsert_season_stats(session, player_id=1, league_id=1, rec=_rec(), snapshot_id=1, retrieved_at=now)
    upsert_season_stats(session, player_id=1, league_id=1, rec=_rec(goals=7), snapshot_id=1, retrieved_at=now)
    rows = list(session.execute(select(PlayerSeasonStats)).scalars())
    assert len(rows) == 1  # same unique key -> updated, not duplicated
    assert rows[0].goals == 7
    assert rows[0].xag == 3.1
    assert rows[0].season_label == "2022-2023"


def test_valuation_upsert_dedups_by_date(session: Session) -> None:
    now = datetime.now(UTC)
    v = TmValuation(valuation_date=date(2023, 1, 1), value_eur=10_000_000, club_name="Benfica")
    upsert_valuation(session, player_id=1, v=v, snapshot_id=1, retrieved_at=now)
    upsert_valuation(session, player_id=1, v=v, snapshot_id=1, retrieved_at=now)
    rows = list(session.execute(select(MarketValuation)).scalars())
    assert len(rows) == 1
    assert rows[0].club_at_date == "Benfica"


def test_replace_transfers_is_delete_and_replace(session: Session) -> None:
    now = datetime.now(UTC)
    t1 = TmTransfer(transfer_date=date(2022, 7, 1), from_club="A", to_club="B", fee_raw=None,
                    fee_eur=None, is_loan=False, season="22/23", upcoming=False)
    t_none = TmTransfer(transfer_date=None, from_club="X", to_club="Y", fee_raw=None,
                        fee_eur=None, is_loan=False, season=None, upcoming=True)
    replace_transfers(session, player_id=1, transfers=[t1, t_none], snapshot_id=1, retrieved_at=now)
    replace_transfers(session, player_id=1, transfers=[t1], snapshot_id=1, retrieved_at=now)
    rows = list(session.execute(select(Transfer)).scalars())
    assert len(rows) == 1  # dateless transfer skipped; second call replaced, no dup
    assert rows[0].from_club == "A"
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/ingest/test_loader_facts.py -q` → FAIL (functions missing).

- [ ] **Step 3: Implement in `loader.py`** — add imports and the three functions:

```python
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.normalize import season_label
from app.ingest.tm_json import TmTransfer, TmValuation
from app.models.facts import MarketValuation, PlayerSeasonStats, Transfer


def upsert_season_stats(
    session: Session,
    *,
    player_id: int,
    league_id: int,
    rec: FbrefPlayerSeason,
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    row = session.execute(
        select(PlayerSeasonStats).where(
            PlayerSeasonStats.player_id == player_id,
            PlayerSeasonStats.league_id == league_id,
            PlayerSeasonStats.season_start_year == rec.season_start_year,
            PlayerSeasonStats.team == rec.team,
        )
    ).scalar_one_or_none()
    if row is None:
        row = PlayerSeasonStats(
            player_id=player_id,
            league_id=league_id,
            season_start_year=rec.season_start_year,
            season_label=season_label(rec.season_start_year),
            team=rec.team,
        )
        session.add(row)
    for col in (
        "minutes", "starts", "matches", "goals", "assists", "xg", "npxg", "xa", "xag",
        "sca", "gca", "progressive_passes", "progressive_carries", "key_passes",
        "tackles", "interceptions", "aerials_won", "aerials_won_pct",
        "yellow_cards", "red_cards",
    ):
        setattr(row, col, getattr(rec, col))
    row.source = "fbref"
    row.retrieved_at = retrieved_at
    row.snapshot_id = snapshot_id


def upsert_valuation(
    session: Session,
    *,
    player_id: int,
    v: TmValuation,
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    row = session.execute(
        select(MarketValuation).where(
            MarketValuation.player_id == player_id,
            MarketValuation.valuation_date == v.valuation_date,
        )
    ).scalar_one_or_none()
    if row is None:
        row = MarketValuation(player_id=player_id, valuation_date=v.valuation_date)
        session.add(row)
    row.value_eur = v.value_eur
    row.club_at_date = v.club_name
    row.source = "transfermarkt"
    row.retrieved_at = retrieved_at
    row.snapshot_id = snapshot_id


def replace_transfers(
    session: Session,
    *,
    player_id: int,
    transfers: list[TmTransfer],
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    session.query(Transfer).filter(
        Transfer.player_id == player_id, Transfer.snapshot_id == snapshot_id
    ).delete()
    for t in transfers:
        if t.transfer_date is None:
            continue
        session.add(
            Transfer(
                player_id=player_id,
                transfer_date=t.transfer_date,
                from_club=t.from_club,
                to_club=t.to_club,
                fee_eur=t.fee_eur,
                is_loan=t.is_loan,
                source="transfermarkt",
                retrieved_at=retrieved_at,
                snapshot_id=snapshot_id,
            )
        )
```

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/ingest/test_loader_facts.py -q` → PASS; `uv run ruff check app/ingest/loader.py`.

- [ ] **Step 5: Commit**

```bash
git add app/ingest/loader.py tests/ingest/test_loader_facts.py
git commit -m "feat(ingest): loader fact upserts (stats/valuations/transfers)"
```

---

### Task 5: Loader — persist `entity_matches` (payload, versioned method, manual-wins)

**Files:**
- Modify: `backend/app/ingest/loader.py`
- Test: `backend/tests/ingest/test_loader_matches.py`

**Interfaces:**
- Consumes: `PlayerMatch` (from `entity_resolution`), `FbrefIdentity`, `TmIdentity`.
- Produces: `persist_matches(session, matches: list[PlayerMatch], *, fbref_by_id: dict[str, FbrefIdentity], tm_by_id: dict[int, TmIdentity], method: str, league_code: str, season_start_year: int) -> None`. For each match: upsert an `EntityMatch` by `fbref_id`, **skipping rows already `confirmed`/`rejected`** (manual wins); fills `candidate_payload` (both birth years, normalized names, score, league, season) so a reviewer can adjudicate. Does **not** confirm anything — confirming (and the confirm-time one-to-one enforcement) belongs to the future `apply-reviews` command.

- [ ] **Step 1: Write the failing tests** — `backend/tests/ingest/test_loader_matches.py`:

```python
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.entity_resolution import (
    AUTO_ACCEPTED, PENDING_REVIEW, FbrefIdentity, PlayerMatch, TmIdentity,
)
from app.ingest.loader import persist_matches
from app.models.base import Base
from app.models.ingest import EntityMatch


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _ids():
    fb = {"f1": FbrefIdentity("f1", "joao neves", 2004, "Joao Neves")}
    tm = {55: TmIdentity(55, ("joao neves",), 2004, "João Neves")}
    return fb, tm


def test_persist_writes_payload(session: Session) -> None:
    fb, tm = _ids()
    m = PlayerMatch("f1", 55, 0.94, AUTO_ACCEPTED, "Joao Neves", "João Neves")
    persist_matches(session, [m], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == AUTO_ACCEPTED
    assert row.method == "name_birth_year_v1"
    assert row.candidate_payload["fbref_birth_year"] == 2004
    assert row.candidate_payload["tm_birth_year"] == 2004
    assert row.candidate_payload["league"] == "POR-Primeira Liga"


def test_manual_decision_survives_reresolution(session: Session) -> None:
    fb, tm = _ids()
    session.add(EntityMatch(fbref_id="f1", tm_player_id=55, confidence=0.94,
                            method="name_birth_year_v1", status="confirmed"))
    session.flush()
    m = PlayerMatch("f1", 55, 0.80, PENDING_REVIEW, "Joao Neves", "João Neves")
    persist_matches(session, [m], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == "confirmed"  # not overwritten by re-resolution
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/ingest/test_loader_matches.py -q` → FAIL.

- [ ] **Step 3: Implement in `loader.py`**:

```python
from app.ingest.entity_resolution import FbrefIdentity, PlayerMatch, TmIdentity
from app.models.ingest import EntityMatch

_MANUAL_STATUSES = frozenset({"confirmed", "rejected"})


def persist_matches(
    session: Session,
    matches: list[PlayerMatch],
    *,
    fbref_by_id: dict[str, FbrefIdentity],
    tm_by_id: dict[int, TmIdentity],
    method: str,
    league_code: str,
    season_start_year: int,
) -> None:
    for m in matches:
        row = session.execute(
            select(EntityMatch).where(EntityMatch.fbref_id == m.fbref_id)
        ).scalar_one_or_none()
        if row is not None and row.status in _MANUAL_STATUSES:
            continue  # manual review decisions win over re-resolution
        f = fbref_by_id.get(m.fbref_id)
        t = tm_by_id.get(m.tm_player_id) if m.tm_player_id is not None else None
        payload = {
            "fbref_name": f.raw_name if f else None,
            "fbref_normalized": f.normalized_name if f else None,
            "fbref_birth_year": f.birth_year if f else None,
            "tm_name": t.raw_name if t else None,
            "tm_normalized": list(t.normalized_names) if t else None,
            "tm_birth_year": t.birth_year if t else None,
            "score": m.confidence,
            "league": league_code,
            "season": season_start_year,
        }
        if row is None:
            row = EntityMatch(fbref_id=m.fbref_id)
            session.add(row)
        row.tm_player_id = m.tm_player_id
        row.confidence = m.confidence
        row.method = method
        row.status = m.status
        row.candidate_payload = payload
```

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/ingest/test_loader_matches.py -q` → PASS; `uv run ruff check app/ingest/loader.py`.

- [ ] **Step 5: Commit**

```bash
git add app/ingest/loader.py tests/ingest/test_loader_matches.py
git commit -m "feat(ingest): persist entity_matches (payload, versioned method, manual-wins)"
```

---

### Task 6: Coverage report (`coverage.py`)

**Files:**
- Create: `backend/app/ingest/coverage.py`
- Test: `backend/tests/ingest/test_coverage.py`

**Interfaces:**
- Produces:
  - `@dataclass LeagueCoverage` — `league_code`, `n_players`, `n_seasons`, `n_stat_rows`, `auto`, `pending`, `unmatched`, `auto_rate`, `reviewable_rate`, `missing_birth_year`, `null_rates: dict[str, float]`.
  - `build_coverage(session) -> list[LeagueCoverage]` — reads the DB and computes per-league stats. `null_rates` covers the scoring-critical columns; it folds together genuine feature absence and silent `_to_int`/`_to_float` coercion (a true coercion-vs-absence split needs adapter instrumentation — **deferred**, documented here).
  - `render_coverage(rows) -> str` — a printed table.
  - `write_coverage_json(rows, path: Path) -> None` — JSON artifact.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_coverage.py`:

```python
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.coverage import build_coverage, render_coverage
from app.models.base import Base
from app.models.facts import PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import League, Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _seed(s: Session) -> None:
    lg = League(code="POR-Primeira Liga", name="Primeira Liga", country="Portugal",
                strength_coefficient=0.85, fbref_name="Primeira Liga",
                tm_competition_code="PO1", season_start_month=8, season_end_month=5)
    s.add(lg)
    s.flush()
    now = datetime.now(UTC)
    for i in range(2):
        p = Player(fbref_id=f"f{i}", full_name=f"P{i}", normalized_name=f"p{i}",
                   is_goalkeeper=False)
        s.add(p)
        s.flush()
        s.add(PlayerSeasonStats(
            player_id=p.id, league_id=lg.id, season_start_year=2022,
            season_label="2022-2023", team="Benfica", minutes=2000,
            xg=(4.0 if i == 0 else None), source="fbref", retrieved_at=now,
        ))
    s.add(EntityMatch(fbref_id="f0", tm_player_id=55, confidence=0.94,
                      method="name_birth_year_v1", status="auto_accepted"))
    s.add(EntityMatch(fbref_id="f1", tm_player_id=None, confidence=0.5,
                      method="name_birth_year_v1", status="unmatched"))
    s.commit()


def test_build_coverage_counts_and_rates(session: Session) -> None:
    _seed(session)
    rows = build_coverage(session)
    assert len(rows) == 1
    cov = rows[0]
    assert cov.league_code == "POR-Primeira Liga"
    assert cov.n_players == 2
    assert cov.n_stat_rows == 2
    assert cov.auto == 1 and cov.unmatched == 1
    assert cov.null_rates["xg"] == pytest.approx(0.5)  # 1 of 2 rows null
    assert "POR-Primeira Liga" in render_coverage(rows)
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/ingest/test_coverage.py -q` → FAIL.

- [ ] **Step 3: Implement `backend/app/ingest/coverage.py`**:

```python
"""Coverage report: per-league players/seasons/match-rate/feature-availability (BRIEF §11)."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models.facts import PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import League, Player

_FEATURE_COLS = (
    "minutes", "goals", "assists", "xg", "npxg", "xa", "xag", "sca", "gca",
    "progressive_passes", "progressive_carries", "key_passes", "tackles",
    "interceptions", "aerials_won_pct",
)


@dataclass(slots=True)
class LeagueCoverage:
    league_code: str
    n_players: int
    n_seasons: int
    n_stat_rows: int
    auto: int
    pending: int
    unmatched: int
    auto_rate: float
    reviewable_rate: float
    missing_birth_year: int
    null_rates: dict[str, float]


def build_coverage(session: Session) -> list[LeagueCoverage]:
    rows: list[LeagueCoverage] = []
    leagues = list(session.execute(select(League).order_by(League.code)).scalars())
    for lg in leagues:
        stat_rows = list(
            session.execute(
                select(PlayerSeasonStats).where(PlayerSeasonStats.league_id == lg.id)
            ).scalars()
        )
        n_stat_rows = len(stat_rows)
        n_players = session.execute(
            select(func.count(distinct(PlayerSeasonStats.player_id))).where(
                PlayerSeasonStats.league_id == lg.id
            )
        ).scalar_one()
        n_seasons = session.execute(
            select(func.count(distinct(PlayerSeasonStats.season_start_year))).where(
                PlayerSeasonStats.league_id == lg.id
            )
        ).scalar_one()

        fbref_ids = {
            fid
            for (fid,) in session.execute(
                select(distinct(Player.fbref_id))
                .join(PlayerSeasonStats, PlayerSeasonStats.player_id == Player.id)
                .where(PlayerSeasonStats.league_id == lg.id, Player.fbref_id.is_not(None))
            )
        }
        matches = list(
            session.execute(
                select(EntityMatch).where(EntityMatch.fbref_id.in_(fbref_ids))
            ).scalars()
        ) if fbref_ids else []
        auto = sum(1 for m in matches if m.status == "auto_accepted")
        pending = sum(1 for m in matches if m.status == "pending_review")
        unmatched = sum(1 for m in matches if m.status == "unmatched")
        denom = len(fbref_ids) or 1
        missing_birth_year = sum(
            1 for m in matches
            if (m.candidate_payload or {}).get("fbref_birth_year") is None
        )

        null_rates: dict[str, float] = {}
        if n_stat_rows:
            for col in _FEATURE_COLS:
                nulls = sum(1 for r in stat_rows if getattr(r, col) is None)
                null_rates[col] = round(nulls / n_stat_rows, 4)

        rows.append(
            LeagueCoverage(
                league_code=lg.code,
                n_players=n_players,
                n_seasons=n_seasons,
                n_stat_rows=n_stat_rows,
                auto=auto,
                pending=pending,
                unmatched=unmatched,
                auto_rate=round(auto / denom, 4),
                reviewable_rate=round(pending / denom, 4),
                missing_birth_year=missing_birth_year,
                null_rates=null_rates,
            )
        )
    return rows


def render_coverage(rows: list[LeagueCoverage]) -> str:
    lines = ["Coverage report", "=" * 60]
    for c in rows:
        lines.append(
            f"{c.league_code}: {c.n_players} players / {c.n_seasons} seasons / "
            f"{c.n_stat_rows} stat rows | auto={c.auto} pending={c.pending} "
            f"unmatched={c.unmatched} (auto_rate={c.auto_rate:.2%}) | "
            f"missing_birth_year={c.missing_birth_year}"
        )
    return "\n".join(lines)


def write_coverage_json(rows: list[LeagueCoverage], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(c) for c in rows], indent=2), encoding="utf-8"
    )
```

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/ingest/test_coverage.py -q` → PASS; `uv run ruff check app/ingest/coverage.py`.

- [ ] **Step 5: Commit**

```bash
git add app/ingest/coverage.py tests/ingest/test_coverage.py
git commit -m "feat(ingest): coverage report (counts, match-rate, null-rates)"
```

---

### Task 7: Pipeline — process one league-season (`process_unit`)

**Files:**
- Create: `backend/app/ingest/pipeline.py`
- Modify: `backend/app/config.py` (ER thresholds, reports dir, method string, season defaults)
- Test: `backend/tests/ingest/test_pipeline_unit.py`

**Interfaces:**
- Consumes: `FbrefAdapter` (duck-typed via a `FbrefLike` protocol: `read_player_season(league, season) -> list[FbrefPlayerSeason]`), `TmAdapter` (`TmLike`: `clubs`, `squad`, `profile`, `valuations`, `transfers`), `resolve`, all loader functions, `export_review_queue`, `map_position`, `normalize_name`.
- Produces: `@dataclass UnitResult(league_code, season_start_year, n_fbref, n_tm, auto, pending, unmatched, review_csv: Path)` and `process_unit(session, league: LeagueDC, season_start_year: int, *, fbref: FbrefLike, tm: TmLike, snapshot_id: int, settings, with_transfers: bool, now: datetime) -> UnitResult`. Consumed by Task 8.

**Config additions** (`app/config.py`, inside `Settings`):

```python
    entity_auto_threshold: float = 0.90
    entity_review_threshold: float = 0.70
    entity_ambiguity_margin: float = 0.05
    entity_method: str = "name_birth_year_v1"
    reports_dir: Path = REPO_ROOT / "data" / "reports"
    default_season_start: int = 2017
    default_season_end: int = 2025
    refresh_cache_max_age_seconds: float = 0.0
```

- [ ] **Step 1: Add the config fields** and a quick assert test in `backend/tests/test_config.py`:

```python
def test_entity_thresholds_present() -> None:
    from app.config import settings
    assert settings.entity_auto_threshold == 0.90
    assert settings.entity_review_threshold == 0.70
    assert settings.entity_method == "name_birth_year_v1"
```

Run: `uv run pytest tests/test_config.py -q` → PASS.

- [ ] **Step 2: Write the failing pipeline test** — `backend/tests/ingest/test_pipeline_unit.py`:

```python
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.config import settings
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.leagues import get_league
from app.ingest.pipeline import process_unit
from app.ingest.tm_json import TmValuation
from app.ingest.tm_parse import TmClubRef, TmPlayerProfile, TmSquadPlayer
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


class FakeFbref:
    def read_player_season(self, league, season):
        return [
            FbrefPlayerSeason(fbref_id="f_match", league_code=league.code,
                              season_start_year=season, player_name="Joao Neves",
                              position="MF", birth_year=2004, team="Benfica",
                              minutes=2000, goals=3, xg=2.1, xag=1.8),
            FbrefPlayerSeason(fbref_id="f_solo", league_code=league.code,
                              season_start_year=season, player_name="Ghost Player",
                              position="FW", birth_year=1990, team="Porto", minutes=900),
        ]


class FakeTm:
    def clubs(self, league, season):
        return [TmClubRef(tm_club_id=294, name="Benfica")]

    def squad(self, tm_club_id, season):
        return [TmSquadPlayer(tm_player_id=55, name="João Neves",
                              date_of_birth=date(2004, 9, 27), nationalities=["Portugal"])]

    def profile(self, tm_player_id):
        return TmPlayerProfile(tm_player_id=55, name="João Neves", full_name="João Maria Neves",
                               date_of_birth=date(2004, 9, 27), foot="right", height_cm=174)

    def valuations(self, tm_player_id):
        return [TmValuation(valuation_date=date(2023, 1, 1), value_eur=20_000_000,
                            club_name="Benfica")]

    def transfers(self, tm_player_id):
        return []


def test_process_unit_loads_matched_and_unmatched(session: Session) -> None:
    now = datetime.now(UTC)
    result = process_unit(
        session, get_league("POR-Primeira Liga"), 2022,
        fbref=FakeFbref(), tm=FakeTm(), snapshot_id=1, settings=settings,
        with_transfers=False, now=now,
    )
    session.commit()

    assert result.n_fbref == 2
    assert result.auto == 1 and result.unmatched == 1

    # Both players loaded; the unmatched one has NO tm id and NO valuation.
    players = {p.fbref_id: p for p in session.execute(select(Player)).scalars()}
    assert players["f_match"].tm_player_id == 55
    assert players["f_match"].foot == "right"          # TM profile merged (auto-accepted)
    assert players["f_match"].date_of_birth == date(2004, 9, 27)
    assert players["f_solo"].tm_player_id is None
    assert players["f_solo"].date_of_birth is None      # FBref-only -> DOB stays null

    stats = list(session.execute(select(PlayerSeasonStats)).scalars())
    assert len(stats) == 2 and any(s.xag == 1.8 for s in stats)

    vals = list(session.execute(select(MarketValuation)).scalars())
    assert len(vals) == 1  # only the auto-accepted player got valuations fetched

    match_statuses = {m.fbref_id: m.status for m in session.execute(select(EntityMatch)).scalars()}
    assert match_statuses["f_match"] == "auto_accepted"
    assert match_statuses["f_solo"] == "unmatched"
    assert result.review_csv.exists()
```

- [ ] **Step 3: Run to verify fail** — `uv run pytest tests/ingest/test_pipeline_unit.py -q` → FAIL.

- [ ] **Step 4: Implement `backend/app/ingest/pipeline.py`** (unit processor):

```python
"""Resumable ingestion orchestrator. process_unit does ONE league-season; run_ingest sweeps."""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.ingest.entity_resolution import (
    AUTO_ACCEPTED, PENDING_REVIEW, UNMATCHED, FbrefIdentity, TmIdentity,
    fbref_identity, resolve, tm_identity,
)
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.leagues import League as LeagueDC
from app.ingest.loader import (
    persist_matches, replace_transfers, upsert_club, upsert_league,
    upsert_player, upsert_season_stats, upsert_valuation,
)
from app.ingest.normalize import map_position
from app.ingest.names import normalize_name
from app.ingest.review_queue import export_review_queue
from app.ingest.tm_json import TmTransfer, TmValuation
from app.ingest.tm_parse import TmClubRef, TmPlayerProfile, TmSquadPlayer

logger = logging.getLogger(__name__)


class FbrefLike(Protocol):
    def read_player_season(
        self, league: LeagueDC, season_start_year: int
    ) -> list[FbrefPlayerSeason]: ...


class TmLike(Protocol):
    def clubs(self, league: LeagueDC, season_start_year: int) -> list[TmClubRef]: ...
    def squad(self, tm_club_id: int, season_start_year: int) -> list[TmSquadPlayer]: ...
    def profile(self, tm_player_id: int) -> TmPlayerProfile | None: ...
    def valuations(self, tm_player_id: int) -> list[TmValuation]: ...
    def transfers(self, tm_player_id: int) -> list[TmTransfer]: ...


@dataclass(slots=True)
class UnitResult:
    league_code: str
    season_start_year: int
    n_fbref: int
    n_tm: int
    auto: int
    pending: int
    unmatched: int
    review_csv: object  # pathlib.Path


def _slug(code: str) -> str:
    return code.replace(" ", "-")


def process_unit(
    session: Session,
    league: LeagueDC,
    season_start_year: int,
    *,
    fbref: FbrefLike,
    tm: TmLike,
    snapshot_id: int,
    settings,
    with_transfers: bool,
    now: datetime,
) -> UnitResult:
    league_row = upsert_league(session, league)
    session.flush()  # need league_row.id

    # --- FBref: one record per (player, team) stint; drop teamless rows defensively. ---
    fbref_records = [r for r in fbref.read_player_season(league, season_start_year) if r.team]

    fbref_idents: dict[str, FbrefIdentity] = {}
    for r in fbref_records:
        fbref_idents.setdefault(r.fbref_id, fbref_identity(r))
    fbref_ident_list = [fbref_idents[k] for k in sorted(fbref_idents)]

    # --- TM: enumerate squads (name + DOB suffice for ER; no per-player profile here). ---
    squad_by_id: dict[int, TmSquadPlayer] = {}
    for club in tm.clubs(league, season_start_year):
        upsert_club(session, club.tm_club_id, club.name, league.country, now)
        for sp in tm.squad(club.tm_club_id, season_start_year):
            squad_by_id.setdefault(sp.tm_player_id, sp)
    tm_idents: dict[int, TmIdentity] = {
        tid: tm_identity(sp) for tid, sp in squad_by_id.items()
    }
    tm_ident_list = [tm_idents[k] for k in sorted(tm_idents)]

    # --- Entity resolution (thresholds from settings). ---
    matches = resolve(
        fbref_ident_list,
        tm_ident_list,
        auto_threshold=settings.entity_auto_threshold,
        review_threshold=settings.entity_review_threshold,
        margin=settings.entity_ambiguity_margin,
    )
    match_by_fbref = {m.fbref_id: m for m in matches}
    auto_tm_by_fbref = {
        m.fbref_id: m.tm_player_id
        for m in matches
        if m.status == AUTO_ACCEPTED and m.tm_player_id is not None
    }

    # --- Load players + season stats (one player row per fbref_id; stats per stint). ---
    player_id_by_fbref: dict[str, int] = {}
    for r in fbref_records:
        pos_group, is_gk = map_position(r.position)
        attach_tm = auto_tm_by_fbref.get(r.fbref_id)
        player = upsert_player(
            session,
            fbref_id=r.fbref_id,
            tm_player_id=attach_tm,
            full_name=r.player_name or r.fbref_id,
            normalized_name=normalize_name(r.player_name),
            date_of_birth=None,  # FBref exposes only birth_year -> never fabricate a DOB
            nationality=r.nationality,
            position_group=pos_group,
            is_goalkeeper=is_gk,
            foot=None,
            height_cm=None,
        )
        session.flush()
        player_id_by_fbref[r.fbref_id] = player.id
        upsert_season_stats(
            session, player_id=player.id, league_id=league_row.id, rec=r,
            snapshot_id=snapshot_id, retrieved_at=now,
        )

    # --- TM enrichment: profile + valuations ONLY for auto-accepted matches. ---
    for fbref_id, tm_id in auto_tm_by_fbref.items():
        player_id = player_id_by_fbref.get(fbref_id)
        if player_id is None:
            continue
        try:
            profile = tm.profile(tm_id)
            squad = squad_by_id.get(tm_id)
            dob = (profile.date_of_birth if profile else None) or (
                squad.date_of_birth if squad else None
            )
            nat = None
            if profile and profile.citizenship:
                nat = profile.citizenship[0]
            elif squad and squad.nationalities:
                nat = squad.nationalities[0]
            upsert_player(
                session,
                fbref_id=fbref_id,
                tm_player_id=tm_id,
                full_name=(profile.full_name or profile.name) if profile else "",
                normalized_name="",  # coalesced away; fbref set it already
                date_of_birth=dob,
                nationality=nat,
                position_group=None,
                is_goalkeeper=False,
                foot=profile.foot if profile else None,
                height_cm=profile.height_cm if profile else None,
            )
            for v in tm.valuations(tm_id):
                upsert_valuation(
                    session, player_id=player_id, v=v, snapshot_id=snapshot_id, retrieved_at=now
                )
            if with_transfers:
                replace_transfers(
                    session, player_id=player_id, transfers=tm.transfers(tm_id),
                    snapshot_id=snapshot_id, retrieved_at=now,
                )
        except Exception:  # per-player isolation: never abort the unit
            logger.exception("TM enrichment failed for tm_player_id=%s (fbref=%s)", tm_id, fbref_id)

    # --- Persist matches + export this league-season's review queue. ---
    persist_matches(
        session, matches, fbref_by_id=fbref_idents, tm_by_id=tm_idents,
        method=settings.entity_method, league_code=league.code,
        season_start_year=season_start_year,
    )
    review_csv = settings.reports_dir / f"review-queue-{_slug(league.code)}-{season_start_year}.csv"
    export_review_queue(matches, review_csv)

    return UnitResult(
        league_code=league.code,
        season_start_year=season_start_year,
        n_fbref=len(fbref_idents),
        n_tm=len(tm_idents),
        auto=sum(1 for m in matches if m.status == AUTO_ACCEPTED),
        pending=sum(1 for m in matches if m.status == PENDING_REVIEW),
        unmatched=sum(1 for m in matches if m.status == UNMATCHED),
        review_csv=review_csv,
    )
```

> **Note on the second `upsert_player` call** (TM enrichment): it passes `normalized_name=""` and `position_group=None` deliberately — the coalescing upsert keeps the FBref-set values and only fills `foot`/`height`/`dob`/`tm_id`/`full_name`. `is_goalkeeper=False` is safe because `is_goalkeeper` coalesces with `or` (never demotes a GK already flagged by FBref).

- [ ] **Step 5: Run to verify pass** — `uv run pytest tests/ingest/test_pipeline_unit.py -q` → PASS; `uv run ruff check app/ingest/pipeline.py app/config.py`.

- [ ] **Step 6: Commit**

```bash
git add app/ingest/pipeline.py app/config.py tests/ingest/test_pipeline_unit.py tests/test_config.py
git commit -m "feat(ingest): process_unit — resolve+load one league-season"
```

---

### Task 8: Pipeline — sweep, snapshot lifecycle, resume (`run_ingest`)

**Files:**
- Modify: `backend/app/ingest/pipeline.py`
- Test: `backend/tests/ingest/test_pipeline_sweep.py`

**Interfaces:**
- Produces: `run_ingest(session, *, league_codes: list[str], seasons: list[int], kind: str, fbref: FbrefLike, tm: TmLike, settings, with_transfers: bool, resume_snapshot_id: int | None = None, process=process_unit) -> Snapshot`.
  - Creates (or reuses via `resume_snapshot_id`) a `Snapshot(kind, status="running", leagues, seasons)`.
  - For each (league_code, season): if an `IngestProgress` row for this snapshot+unit is `status="done"`, **skip** (resume — never re-fetch/re-load); else call `process(...)`, commit, write `IngestProgress(stage="loaded", status="done")`; on exception mark `status="failed"` + `error`, roll back the unit, continue.
  - Final snapshot status: `completed` if every unit is done, else `partial`.
- `process` is injected so the sweep is testable with a stub that never touches adapters/DB heavily.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_pipeline_sweep.py`:

```python
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.config import settings
from app.ingest.pipeline import UnitResult, run_ingest
from app.models.base import Base
from app.models.ingest import IngestProgress, Snapshot


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_sweep_isolates_failures_and_marks_partial(session: Session) -> None:
    calls: list[tuple[str, int]] = []

    def fake_process(sess, league, season, **kw):
        calls.append((league.code, season))
        if season == 2023:
            raise RuntimeError("boom")
        return UnitResult(league.code, season, 1, 1, 1, 0, 0, review_csv=None)

    snap = run_ingest(
        session, league_codes=["POR-Primeira Liga"], seasons=[2022, 2023],
        kind="slice", fbref=None, tm=None, settings=settings, with_transfers=False,
        process=fake_process,
    )
    assert snap.status == "partial"  # one unit failed
    prog = {(p.season_start_year, p.status) for p in session.execute(select(IngestProgress)).scalars()}
    assert (2022, "done") in prog and (2023, "failed") in prog


def test_resume_skips_completed_units(session: Session) -> None:
    snap = Snapshot(kind="slice", status="running", leagues=["POR-Primeira Liga"], seasons=[2022])
    session.add(snap)
    session.flush()
    session.add(IngestProgress(snapshot_id=snap.id, league_code="POR-Primeira Liga",
                               season_start_year=2022, stage="loaded", status="done"))
    session.commit()

    calls: list = []

    def fake_process(sess, league, season, **kw):
        calls.append((league.code, season))
        return UnitResult(league.code, season, 1, 1, 1, 0, 0, review_csv=None)

    run_ingest(
        session, league_codes=["POR-Primeira Liga"], seasons=[2022], kind="slice",
        fbref=None, tm=None, settings=settings, with_transfers=False,
        resume_snapshot_id=snap.id, process=fake_process,
    )
    assert calls == []  # already done -> not reprocessed
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/ingest/test_pipeline_sweep.py -q` → FAIL (`run_ingest` missing).

- [ ] **Step 3: Implement `run_ingest` in `pipeline.py`** — add imports and the function:

```python
from datetime import UTC, datetime

from app.ingest.leagues import get_league
from app.models.ingest import IngestProgress, Snapshot


def run_ingest(
    session: Session,
    *,
    league_codes: list[str],
    seasons: list[int],
    kind: str,
    fbref: FbrefLike,
    tm: TmLike,
    settings,
    with_transfers: bool,
    resume_snapshot_id: int | None = None,
    process=process_unit,
) -> Snapshot:
    if resume_snapshot_id is not None:
        snapshot = session.get(Snapshot, resume_snapshot_id)
        if snapshot is None:
            raise ValueError(f"snapshot {resume_snapshot_id} not found")
    else:
        snapshot = Snapshot(
            kind=kind, status="running", leagues=list(league_codes), seasons=list(seasons)
        )
        session.add(snapshot)
        session.commit()

    done = {
        (p.league_code, p.season_start_year)
        for p in session.execute(
            select(IngestProgress).where(
                IngestProgress.snapshot_id == snapshot.id,
                IngestProgress.status == "done",
            )
        ).scalars()
    }

    all_done = True
    for code in league_codes:
        league = get_league(code)
        for season in seasons:
            if (code, season) in done:
                continue
            try:
                process(
                    session, league, season,
                    fbref=fbref, tm=tm, snapshot_id=snapshot.id, settings=settings,
                    with_transfers=with_transfers, now=datetime.now(UTC),
                )
                session.add(IngestProgress(
                    snapshot_id=snapshot.id, league_code=code, season_start_year=season,
                    stage="loaded", status="done",
                ))
                session.commit()
            except Exception as exc:  # unit-level isolation: never abort the sweep
                session.rollback()
                logger.exception("unit failed: %s %s", code, season)
                session.add(IngestProgress(
                    snapshot_id=snapshot.id, league_code=code, season_start_year=season,
                    stage="loaded", status="failed", error=str(exc)[:500],
                ))
                session.commit()
                all_done = False

    snapshot.status = "completed" if all_done else "partial"
    session.commit()
    return snapshot
```

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/ingest/test_pipeline_sweep.py -q` → PASS; `uv run ruff check app/ingest/pipeline.py`.

- [ ] **Step 5: Commit**

```bash
git add app/ingest/pipeline.py tests/ingest/test_pipeline_sweep.py
git commit -m "feat(ingest): run_ingest — snapshot lifecycle + resume + failure isolation"
```

---

### Task 9: CLI wiring — `ingest` and `refresh`

**Files:**
- Modify: `backend/cli.py`
- Modify: `backend/app/config.py` (already has fields from Task 7 — no change unless a slug preset is added)
- Test: `backend/tests/test_cli.py` (extend)

**Interfaces:**
- Consumes: `run_ingest`, `build_coverage`/`render_coverage`/`write_coverage_json`, `SessionLocal`, `RawCache`, `RequestsFetcher`, `BrowserFetcher`/`SeleniumBrowser`, `FbrefAdapter`, `TmAdapter`, `all_league_codes`, `parse_season`.
- Produces: a real `ingest` command (flags `--leagues`, `--seasons`, `--slice`, `--with-transfers`, `--resume`) and a real `refresh` command. A small pure helper `_expand_leagues(spec: str) -> list[str]` and `_expand_seasons(spec: str) -> list[int]` are unit-tested; the wiring itself is tested with a monkeypatched `run_ingest`.

**Slice presets** (map the owner's gates to one flag): `stage-a` → `(["POR-Primeira Liga"], [2022, 2023])`; `stage-b` → `(["POL-Ekstraklasa"], [2022, 2023])`.

- [ ] **Step 1: Write the failing tests** — extend `backend/tests/test_cli.py`:

```python
def test_expand_leagues_all() -> None:
    from cli import _expand_leagues
    from app.ingest.leagues import all_league_codes
    assert _expand_leagues("all") == all_league_codes()
    assert _expand_leagues("POR-Primeira Liga,POL-Ekstraklasa") == [
        "POR-Primeira Liga", "POL-Ekstraklasa"
    ]


def test_expand_seasons_range() -> None:
    from cli import _expand_seasons
    assert _expand_seasons("2022-2024") == [2022, 2023, 2024]
    assert _expand_seasons("2022") == [2022]


def test_slice_preset_stage_a() -> None:
    from cli import _resolve_slice
    assert _resolve_slice("stage-a") == (["POR-Primeira Liga"], [2022, 2023])
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/test_cli.py -q` → FAIL (helpers missing).

- [ ] **Step 3: Implement the helpers + wiring in `backend/cli.py`** — replace the `ingest`/`refresh` stubs:

```python
"""FlightScout CLI - data operations entrypoint (ingest, refresh, score, backtest)."""

import typer

from app.config import settings
from app.ingest.coverage import build_coverage, render_coverage, write_coverage_json
from app.ingest.leagues import all_league_codes
from app.ingest.normalize import parse_season

app = typer.Typer(help="FlightScout data operations", no_args_is_help=True)

_SLICES = {
    "stage-a": (["POR-Primeira Liga"], [2022, 2023]),
    "stage-b": (["POL-Ekstraklasa"], [2022, 2023]),
}


def _expand_leagues(spec: str) -> list[str]:
    if spec.strip() == "all":
        return all_league_codes()
    return [c.strip() for c in spec.split(",") if c.strip()]


def _expand_seasons(spec: str) -> list[int]:
    spec = spec.strip()
    if "-" in spec and len(spec) > 4:
        start = parse_season(spec[:4])[0]
        end = parse_season(spec[-4:])[0]
        return list(range(start, end + 1))
    return [parse_season(spec)[0]]


def _resolve_slice(name: str) -> tuple[list[str], list[int]]:
    if name not in _SLICES:
        raise typer.BadParameter(f"unknown slice {name!r}; choices: {', '.join(_SLICES)}")
    return _SLICES[name]


def _build_adapters(cache_max_age_seconds: float | None):
    from app.ingest.browser import BrowserFetcher, SeleniumBrowser
    from app.ingest.cache import RawCache
    from app.ingest.fbref import FbrefAdapter
    from app.ingest.fetchers import RequestsFetcher
    from app.ingest.transfermarkt import TmAdapter

    cache = RawCache(settings.cache_dir)
    browser = SeleniumBrowser(
        headless=settings.chrome_headless, binary_location=settings.chrome_binary_path
    )
    fbref_fetcher = BrowserFetcher(
        cache, "fbref", settings.fbref_request_delay_seconds, page_fetch=browser.get_html,
        cache_max_age_seconds=cache_max_age_seconds,
    )
    tm_fetcher = RequestsFetcher(
        cache, "transfermarkt", settings.scraper_user_agent,
        settings.request_min_delay_seconds, settings.request_max_delay_seconds,
        cache_max_age_seconds=cache_max_age_seconds,
    )
    return FbrefAdapter(tm_or_browser := fbref_fetcher), TmAdapter(tm_fetcher), browser


def _run(league_codes, seasons, kind, with_transfers, cache_max_age, resume):
    from app.db import SessionLocal
    from app.ingest.pipeline import run_ingest

    fbref, tm, browser = _build_adapters(cache_max_age)
    try:
        with SessionLocal() as session:
            snapshot = run_ingest(
                session, league_codes=league_codes, seasons=seasons, kind=kind,
                fbref=fbref, tm=tm, settings=settings, with_transfers=with_transfers,
                resume_snapshot_id=resume,
            )
            rows = build_coverage(session)
            typer.echo(render_coverage(rows))
            write_coverage_json(rows, settings.reports_dir / f"coverage-{snapshot.id}.json")
            typer.echo(f"snapshot {snapshot.id}: {snapshot.status}")
    finally:
        browser.close()


@app.command()
def ingest(
    leagues: str = typer.Option("all", help="Comma-separated league codes, or 'all'"),
    seasons: str = typer.Option("2017-2026", help="Season range, e.g. 2017-2026"),
    slice: str = typer.Option("", help="Preset slice: stage-a | stage-b (overrides leagues/seasons)"),
    with_transfers: bool = typer.Option(False, help="Also fetch TM transfer history (~+1/3 cost)"),
    resume: int = typer.Option(0, help="Resume an existing snapshot id (0 = new snapshot)"),
) -> None:
    """Scrape FBref + Transfermarkt into the DB (Phase 1)."""
    if slice:
        league_codes, season_list = _resolve_slice(slice)
    else:
        league_codes, season_list = _expand_leagues(leagues), _expand_seasons(seasons)
    _run(league_codes, season_list, "full", with_transfers, None, resume or None)


@app.command()
def refresh(
    with_transfers: bool = typer.Option(False, help="Also fetch TM transfer history"),
) -> None:
    """Re-scrape the current season and create a new dated snapshot (Phase 1)."""
    current = settings.default_season_end
    _run(
        _expand_leagues("all"), [current], "refresh", with_transfers,
        settings.refresh_cache_max_age_seconds, None,
    )
```

Keep the existing `score`/`backtest` stubs and `if __name__ == "__main__": app()` unchanged. Remove the now-unused `_not_implemented` only if `score`/`backtest` are rewritten — they still use it, so **leave `_not_implemented` in place**.

> **Fix the walrus slip:** in `_build_adapters`, return `FbrefAdapter(fbref_fetcher)` directly — drop the `tm_or_browser :=` walrus (it was a copy-paste artifact). Final line: `return FbrefAdapter(fbref_fetcher), TmAdapter(tm_fetcher), browser`.

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/test_cli.py -q` → PASS; `uv run ruff check cli.py`.

- [ ] **Step 5: Update the Makefile** — change the `ingest` target to accept a slice, e.g. add a `SLICE ?=` var and pass `--slice $(SLICE)` when set (optional polish; keep `make ingest` working with no args). Minimal edit:

```make
SLICE ?=
ingest:
	cd backend && uv run python cli.py ingest $(if $(SLICE),--slice $(SLICE),)
```

- [ ] **Step 6: Full suite + lint**

Run: `uv run pytest -q` (expect **all green**, ~200+ tests) and `uv run ruff check .` (clean).

- [ ] **Step 7: Commit**

```bash
git add cli.py Makefile tests/test_cli.py
git commit -m "feat(cli): wire ingest + refresh to the pipeline with coverage output"
```

---

## Deliverable & gates (BRIEF §11, spec §9)

`make ingest` (flags `--leagues`, `--seasons`, `--slice stage-a|stage-b`, `--with-transfers`, `--resume`) fills the DB and prints/writes a coverage report; each league-season also drops a `review-queue-<league>-<season>.csv`. `make refresh` creates a `kind="refresh"` snapshot of the current season with cache-freshness bypass.

**Gate sequence (unchanged, human-in-the-loop):**
1. **Stage A** — `make ingest SLICE=stage-a` (Primeira Liga 2022-23 + 2023-24). Present coverage + review CSVs to the owner. Gate criteria: coverage sane; **review-queue size** (if too many pairs → reactivate nationality/club-season signal before Stage C); **missing-birth-year prevalence**; record Big-5 (Premier League) golden fixtures to validate the xG-family `data-stat` mappings Primeira Liga lacks.
2. **Stage B** — `make ingest SLICE=stage-b` (Ekstraklasa, same seasons). Gate.
3. **`apply-reviews` (separate sub-plan) — HARD PREREQUISITE BEFORE STAGE C.** the owner's Stage A/B `confirmed`/`rejected` decisions must be applied (confirmed matches attach TM ids + fetch their valuations; confirm-time one-to-one enforced on `tm_player_id`) **before** the full sweep runs. Stage C must not start until this exists and the owner's decisions are applied.
4. **Stage C** — full 9-league / 2017-18 → 2025-26 sweep (multi-day; season-ordering decided at the gate).

## Self-review (against the spec)

- **Spec §3 module layout:** `pipeline.py`, `coverage.py`, `loader.py` created; `review_queue.py` reused. ✓ (`loader.py` splits the "load" responsibility out of `pipeline.py` — cleaner, one responsibility each.)
- **Spec §4 schema:** `xag` added (Task 1); all other tables already exist (SP1). ✓
- **Spec §5 data flow:** unit picks incomplete (Task 8 resume) → FBref parse+load-all (Task 7) → TM squads/profile/valuations (Task 7) → resolve (Task 7) → load tagged with snapshot/retrieved_at/refers-to (Tasks 4,7) → checkpoint (Task 8) → coverage+CSV (Tasks 6,7,9). ✓
- **Spec §6 ER:** thresholds from settings; manual-wins; candidate_payload; versioned method. ✓
- **Spec §7 cache/politeness/resume:** freshness policy (Task 2); one fetcher per sweep + reuse (Task 9); resume via `ingest_progress` + cache (Task 8). ✓
- **Spec §8 errors:** per-player + per-unit isolation, never abort (Tasks 7,8); missing tables → nulls surfaced in coverage null-rates (Task 6); goalkeepers ingested+flagged (Task 7 `map_position`). ✓
- **Spec §10 testing:** all tests Docker/Chrome/network-free (SQLite + fakes). ✓
- **Rule #1:** only dated `/ceapi/` valuations stored; squad MV + profile retrieval-time facts never persisted as history. ✓
- **Placeholder scan:** none — every step has concrete code/commands.
- **Type consistency:** loader/pipeline/coverage signatures match across tasks; `UnitResult`, `LeagueCoverage`, `process_unit`, `run_ingest` referenced consistently.
