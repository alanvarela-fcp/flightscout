# FlightScout Phase 1 — Sub-plan 1: Schema, Cache & Requests Transport — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the ingestion foundation — the full Phase 1 database schema (SQLAlchemy models + one Alembic migration), the 9-league registry, core normalizers, the raw-response disk cache, and the polite requests transport — so the FBref/TM adapters (later sub-plans) have everything they load into and fetch through.

**Architecture:** Pure-Python, dependency-light units under `backend/app/`. Models use SQLAlchemy 2.0 `Mapped`/`mapped_column` on the existing `Base`, with **portable column types only** (no PG-only JSONB/ARRAY) so the anti-leakage pattern test runs against in-memory SQLite while production runs Postgres. Every fact table stores the period it refers to plus retrieval metadata (`retrieved_at`, `snapshot_id`, `source`) — the physical as-of-date reader is Phase 2, but a thin seed helper + leakage test establish the pattern now. Cache and transport are separated behind a small `Fetcher` protocol; the requests transport is exercised via `httpx.MockTransport` so tests never hit the network.

**Tech Stack:** Python 3.11, SQLAlchemy 2.0, Alembic, Postgres 16 (prod) / SQLite (tests), httpx, pytest. Run all backend commands with `uv run …` from `backend/`.

## Global Constraints

- Python 3.11+, full type hints; `ruff` clean (`select = ["E","F","I","UP","B"]`, line-length 100) — run `uv run ruff check .` before every commit.
- Conventional Commits; every commit ends with a body trailer line: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- `make test` must pass **without Docker or Chrome** — every test in this sub-plan runs on pure Python or in-memory SQLite. DB-against-Postgres checks (the Alembic migration apply) are manual documented commands, not pytest.
- All scraping isolated behind adapters in `backend/app/ingest/`; the UI never scrapes (not relevant to this sub-plan, but keep modules import-clean of any FastAPI/UI code).
- The loader ingests everything, unfiltered — no minutes/eligibility/position filtering in the ingestion layer (Phases 2/3 own that). Goalkeepers are stored with `is_goalkeeper = true`.
- Anti-leakage (Rule #1): every fact row carries the period it refers to (`season_start_year` or `valuation_date`) plus `retrieved_at`, `snapshot_id`, `source`.
- New runtime dependency in this sub-plan: **httpx only** (promoted from the dev group). `seleniumbase`/`lxml`/`pandas` (sub-plan 2) and `unidecode`/`rapidfuzz` (sub-plan 4) are NOT added here.
- Season canonical form: `season_start_year` (int, e.g. `2022` for 2022-23) + `season_label` (str, e.g. `"2022-2023"`).
- Entity-resolution thresholds (referenced by later sub-plans, not built here): auto-accept ≥ 0.90; 0.70–0.90 review; < 0.70 unmatched.

**Repo:** `<repo>`. Backend root: `backend/`. A healthy Postgres container `flightscout-db` is available (`make db-up`).

---

### Task 1: Config settings, httpx dependency, and `data/` gitignore

**Files:**
- Modify: `backend/pyproject.toml` (promote `httpx` to runtime deps)
- Modify: `backend/app/config.py`
- Modify: `.gitignore` (repo root — add `data/`)
- Test: `backend/tests/test_config.py` (extend)

**Interfaces:**
- Consumes: existing `app.config.Settings` (Phase 0).
- Produces: `settings.cache_dir: Path`, `settings.scraper_user_agent: str`, `settings.request_min_delay_seconds: float`, `settings.request_max_delay_seconds: float`, `settings.fbref_request_delay_seconds: float`. Tasks 7–8 consume these.

- [ ] **Step 1: Add the failing test** — append to `backend/tests/test_config.py`:

```python
def test_cache_dir_defaults_under_repo_data() -> None:
    s = Settings(_env_file=None)
    assert s.cache_dir.parts[-2:] == ("data", "cache")


def test_scraper_politeness_defaults() -> None:
    s = Settings(_env_file=None)
    assert s.request_min_delay_seconds == 3.0
    assert s.request_max_delay_seconds == 6.0
    assert s.fbref_request_delay_seconds == 7.0
    assert "FlightScout" in s.scraper_user_agent
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL — `AttributeError: 'Settings' object has no attribute 'cache_dir'`.

- [ ] **Step 3: Implement** — in `backend/app/config.py`, add these fields to `Settings` (after `gemini_api_key`):

```python
    cache_dir: Path = REPO_ROOT / "data" / "cache"
    scraper_user_agent: str = (
        "FlightScout/0.1 (personal research project; contact via github)"
    )
    request_min_delay_seconds: float = 3.0
    request_max_delay_seconds: float = 6.0
    fbref_request_delay_seconds: float = 7.0
```

- [ ] **Step 4: Promote httpx to a runtime dependency** — in `backend/pyproject.toml`, add `"httpx>=0.27",` to the `[project].dependencies` list (keep it in the dev group too is fine, but it must be in runtime deps), then run `uv sync` from `backend/`.

- [ ] **Step 5: Add `data/` to `.gitignore`** — the repo-root `.gitignore` has a `# Node (Phase 5)` block; add above the `# OS / editor` block:

```gitignore
# Scraper cache / data (Phase 1+)
data/
```

- [ ] **Step 6: Run tests + lint**

Run: `uv run pytest tests/test_config.py -v` → Expected: all config tests pass.
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 7: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/app/config.py backend/tests/test_config.py .gitignore
git commit -m "feat: add scraper/cache settings, promote httpx, gitignore data/" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: League registry (`leagues.py`)

**Files:**
- Create: `backend/app/ingest/leagues.py`
- Test: `backend/tests/ingest/__init__.py` (empty), `backend/tests/ingest/test_leagues.py`

**Interfaces:**
- Consumes: nothing.
- Produces: frozen dataclass `League(code, name, country, strength_coefficient, fbref_name, tm_competition_code, season_start_month, season_end_month)`; `LEAGUES: tuple[League, ...]` (exactly 9); `get_league(code: str) -> League`; `all_league_codes() -> list[str]`. Later sub-plans (FBref/TM adapters, migration seed) consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_leagues.py`:

```python
from app.ingest.leagues import LEAGUES, all_league_codes, get_league


def test_there_are_exactly_nine_leagues() -> None:
    assert len(LEAGUES) == 9


def test_codes_are_unique() -> None:
    codes = all_league_codes()
    assert len(codes) == len(set(codes))


def test_the_nine_target_leagues_are_present() -> None:
    codes = set(all_league_codes())
    assert codes == {
        "ENG-Premier League",
        "ESP-La Liga",
        "GER-Bundesliga",
        "ITA-Serie A",
        "FRA-Ligue 1",
        "POR-Primeira Liga",
        "NED-Eredivisie",
        "BEL-Pro League",
        "POL-Ekstraklasa",
    }


def test_get_league_returns_fbref_name() -> None:
    assert get_league("ENG-Premier League").fbref_name == "Premier League"
    assert get_league("POR-Primeira Liga").fbref_name == "Primeira Liga"


def test_get_league_unknown_raises() -> None:
    import pytest

    with pytest.raises(KeyError):
        get_league("XXX-Nope")


def test_every_league_has_season_months() -> None:
    for lg in LEAGUES:
        assert 1 <= lg.season_start_month <= 12
        assert 1 <= lg.season_end_month <= 12
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_leagues.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.leagues'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/leagues.py`:

```python
"""The nine target leagues. Single source of truth for league identifiers.

fbref_name is the FBref competition name; tm_competition_code is the Transfermarkt
`/wettbewerb/<code>` segment. Codes marked None are unconfirmed and resolved by the
TM adapter against the live site (sub-plan 3). strength_coefficient seeds the editable
league-strength table (default 1.0, tuned later).
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class League:
    code: str
    name: str
    country: str
    strength_coefficient: float
    fbref_name: str
    tm_competition_code: str | None
    season_start_month: int
    season_end_month: int


LEAGUES: tuple[League, ...] = (
    League("ENG-Premier League", "Premier League", "England", 1.00, "Premier League", "GB1", 8, 5),
    League("ESP-La Liga", "La Liga", "Spain", 1.00, "La Liga", "ES1", 8, 5),
    League("GER-Bundesliga", "Bundesliga", "Germany", 1.00, "Fußball-Bundesliga", "L1", 8, 5),
    League("ITA-Serie A", "Serie A", "Italy", 1.00, "Serie A", "IT1", 8, 5),
    League("FRA-Ligue 1", "Ligue 1", "France", 0.95, "Ligue 1", "FR1", 8, 5),
    League("POR-Primeira Liga", "Primeira Liga", "Portugal", 0.85, "Primeira Liga", "PO1", 8, 5),
    League("NED-Eredivisie", "Eredivisie", "Netherlands", 0.85, "Eredivisie", "NL1", 8, 5),
    League("BEL-Pro League", "Belgian Pro League", "Belgium", 0.80, "Belgian Pro League", "BE1", 8, 5),
    League("POL-Ekstraklasa", "Ekstraklasa", "Poland", 0.75, "Ekstraklasa", "PL1", 7, 5),
)

_BY_CODE = {lg.code: lg for lg in LEAGUES}


def get_league(code: str) -> League:
    return _BY_CODE[code]


def all_league_codes() -> list[str]:
    return [lg.code for lg in LEAGUES]
```

Note: `tm_competition_code` values are best-known guesses (e.g. Bundesliga `L1` is confirmed; others are the conventional TM codes) and `fbref_name` for the 4 non-Big-5 leagues is unconfirmed — the TM/FBref adapters verify against the live sites and this file is the one place to fix them. Tests assert structure/known values only, never the unverified codes.

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_leagues.py -v`
Expected: PASS (6 tests).

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/leagues.py backend/tests/ingest/__init__.py backend/tests/ingest/test_leagues.py
git commit -m "feat: add nine-league registry" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Core normalizers (`normalize.py`)

**Files:**
- Create: `backend/app/ingest/normalize.py`
- Test: `backend/tests/ingest/test_normalize.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `parse_season(value: str | int) -> tuple[int, str]` (returns `(season_start_year, season_label)`); `season_label(start_year: int) -> str`; `map_position(raw: str | None) -> tuple[str | None, bool]` (returns `(position_group, is_goalkeeper)`); `season_end_date(start_year: int, end_month: int) -> datetime.date`. Task 4 (models), Task 6 (as-of helper), and the FBref adapter consume these. (Name normalization is a **later** sub-plan — do not add it here.)

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_normalize.py`:

```python
from datetime import date

import pytest

from app.ingest.normalize import map_position, parse_season, season_end_date, season_label


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2223", (2022, "2022-2023")),
        ("2022-2023", (2022, "2022-2023")),
        ("2022-23", (2022, "2022-2023")),
        (2022, (2022, "2022-2023")),
        ("1718", (2017, "2017-2018")),
        ("9899", (1998, "1998-1999")),
    ],
)
def test_parse_season(value, expected) -> None:
    assert parse_season(value) == expected


def test_parse_season_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        parse_season("not-a-season")


def test_season_label() -> None:
    assert season_label(2022) == "2022-2023"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("GK", ("GK", True)),
        ("DF", ("DF", False)),
        ("MF,FW", ("MF", False)),
        ("FW,MF", ("FW", False)),
        ("DF,MF", ("DF", False)),
        (None, (None, False)),
        ("", (None, False)),
    ],
)
def test_map_position(raw, expected) -> None:
    assert map_position(raw) == expected


def test_season_end_date() -> None:
    assert season_end_date(2022, 5) == date(2023, 5, 28)
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_normalize.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.normalize'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/normalize.py`:

```python
"""Pure normalization helpers shared across ingestion (season codes, positions)."""

import re
from datetime import date

_FOUR_DIGIT = re.compile(r"^\d{4}$")
_FULL_RANGE = re.compile(r"^(\d{4})-(\d{4})$")
_SHORT_RANGE = re.compile(r"^(\d{4})-(\d{2})$")


def parse_season(value: str | int) -> tuple[int, str]:
    """Normalize any accepted season form to (season_start_year, 'YYYY-YYYY')."""
    if isinstance(value, int):
        return value, season_label(value)
    v = value.strip()
    if _FULL_RANGE.match(v):
        start = int(v[:4])
        return start, season_label(start)
    if _SHORT_RANGE.match(v):
        start = int(v[:4])
        return start, season_label(start)
    if _FOUR_DIGIT.match(v):
        # FBref compact form, e.g. "2223" -> 2022-23; "9899" -> 1998-99.
        first, second = int(v[:2]), int(v[2:])
        century = 1900 if first >= 90 else 2000
        start = century + first
        return start, season_label(start)
    raise ValueError(f"Unrecognized season value: {value!r}")


def season_label(start_year: int) -> str:
    return f"{start_year}-{start_year + 1}"


def season_end_date(start_year: int, end_month: int) -> date:
    """The reference end date of a season, used for as-of visibility (Rule #1)."""
    return date(start_year + 1, end_month, 28)


def map_position(raw: str | None) -> tuple[str | None, bool]:
    """Map an FBref position string to (position_group, is_goalkeeper).

    FBref lists positions like 'GK', 'DF', 'MF,FW'. The first token is the primary
    group; presence of 'GK' flags a goalkeeper.
    """
    if not raw:
        return None, False
    tokens = [t.strip().upper() for t in raw.split(",") if t.strip()]
    if not tokens:
        return None, False
    is_gk = "GK" in tokens
    primary = tokens[0]
    return primary, is_gk
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_normalize.py -v`
Expected: PASS.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/normalize.py backend/tests/ingest/test_normalize.py
git commit -m "feat: add season-code and position normalizers" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: SQLAlchemy models for all Phase 1 tables

**Files:**
- Create: `backend/app/models/reference.py` (League, Club, Player)
- Create: `backend/app/models/facts.py` (PlayerSeasonStats, MarketValuation, Transfer, InjuryAvailability)
- Create: `backend/app/models/ingest.py` (Snapshot, IngestProgress, EntityMatch)
- Modify: `backend/app/models/__init__.py` (import all models so `Base.metadata` is populated)
- Test: `backend/tests/test_models_metadata.py`

**Interfaces:**
- Consumes: `app.models.base.Base` (Phase 0).
- Produces: ORM classes `League, Club, Player, PlayerSeasonStats, MarketValuation, Transfer, InjuryAvailability, Snapshot, IngestProgress, EntityMatch`, all registered on `Base.metadata`. Tasks 5 (migration) and 6 (as-of helper) consume these. **Portable types only** (Integer, BigInteger, String, Boolean, Float, Date, DateTime, JSON) so SQLite tests work.

- [ ] **Step 1: Write the failing test** — `backend/tests/test_models_metadata.py`:

```python
import app.models  # noqa: F401  (registers all models on Base.metadata)
from app.models.base import Base


def test_all_expected_tables_registered() -> None:
    assert set(Base.metadata.tables) == {
        "leagues",
        "clubs",
        "players",
        "player_season_stats",
        "market_valuations",
        "transfers",
        "injuries_availability",
        "snapshots",
        "ingest_progress",
        "entity_matches",
    }


def test_stat_columns_are_nullable() -> None:
    cols = Base.metadata.tables["player_season_stats"].columns
    for name in ["minutes", "xg", "npxg", "progressive_passes", "tackles", "aerials_won_pct"]:
        assert cols[name].nullable is True


def test_valuation_has_reference_and_retrieval_metadata() -> None:
    cols = Base.metadata.tables["market_valuations"].columns
    assert "valuation_date" in cols  # the period it refers to
    assert "retrieved_at" in cols and "snapshot_id" in cols and "source" in cols


def test_player_has_goalkeeper_flag() -> None:
    assert "is_goalkeeper" in Base.metadata.tables["players"].columns
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/test_models_metadata.py -v`
Expected: FAIL — tables missing / import errors.

- [ ] **Step 3: Implement `reference.py`** — `backend/app/models/reference.py`:

```python
"""Reference entities: leagues, clubs, players."""

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class League(Base):
    __tablename__ = "leagues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String, unique=True, index=True)
    name: Mapped[str] = mapped_column(String)
    country: Mapped[str] = mapped_column(String)
    strength_coefficient: Mapped[float] = mapped_column(Float, default=1.0)
    fbref_name: Mapped[str] = mapped_column(String)
    tm_competition_code: Mapped[str | None] = mapped_column(String, nullable=True)
    season_start_month: Mapped[int] = mapped_column(Integer)
    season_end_month: Mapped[int] = mapped_column(Integer)


class Club(Base):
    __tablename__ = "clubs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tm_club_id: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    fbref_id: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String)
    country: Mapped[str | None] = mapped_column(String, nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fbref_id: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    tm_player_id: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String)
    normalized_name: Mapped[str] = mapped_column(String, index=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    nationality: Mapped[str | None] = mapped_column(String, nullable=True)
    position_group: Mapped[str | None] = mapped_column(String, nullable=True)
    is_goalkeeper: Mapped[bool] = mapped_column(Boolean, default=False)
    foot: Mapped[str | None] = mapped_column(String, nullable=True)
    height_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
```

- [ ] **Step 4: Implement `facts.py`** — `backend/app/models/facts.py`:

```python
"""Fact tables. Every row carries the period it refers to + retrieval metadata (Rule #1)."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PlayerSeasonStats(Base):
    __tablename__ = "player_season_stats"
    __table_args__ = (
        UniqueConstraint(
            "player_id", "league_id", "season_start_year", "team",
            name="uq_player_season_team",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"), index=True)
    season_start_year: Mapped[int] = mapped_column(Integer, index=True)  # refers-to period
    season_label: Mapped[str] = mapped_column(String)
    team: Mapped[str] = mapped_column(String)
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"), nullable=True)

    # Raw totals + minutes; per-90 and percentiles are derived in Phase 2. All nullable.
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matches: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    xg: Mapped[float | None] = mapped_column(Float, nullable=True)
    npxg: Mapped[float | None] = mapped_column(Float, nullable=True)
    xa: Mapped[float | None] = mapped_column(Float, nullable=True)
    sca: Mapped[float | None] = mapped_column(Float, nullable=True)
    gca: Mapped[float | None] = mapped_column(Float, nullable=True)
    progressive_passes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progressive_carries: Mapped[int | None] = mapped_column(Integer, nullable=True)
    key_passes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tackles: Mapped[int | None] = mapped_column(Integer, nullable=True)
    interceptions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aerials_won: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aerials_won_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    yellow_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    red_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)

    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class MarketValuation(Base):
    __tablename__ = "market_valuations"
    __table_args__ = (
        UniqueConstraint("player_id", "valuation_date", name="uq_player_valuation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    valuation_date: Mapped[date] = mapped_column(Date, index=True)  # refers-to period
    value_eur: Mapped[int] = mapped_column(BigInteger)
    club_at_date: Mapped[str | None] = mapped_column(String, nullable=True)
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"), nullable=True)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class Transfer(Base):
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    transfer_date: Mapped[date] = mapped_column(Date)
    from_club: Mapped[str | None] = mapped_column(String, nullable=True)
    to_club: Mapped[str | None] = mapped_column(String, nullable=True)
    fee_eur: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_loan: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class InjuryAvailability(Base):
    __tablename__ = "injuries_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    season_start_year: Mapped[int] = mapped_column(Integer)  # refers-to period
    games_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    days_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)
```

- [ ] **Step 5: Implement `ingest.py`** — `backend/app/models/ingest.py`:

```python
"""Ingestion bookkeeping: snapshots, resume progress, entity-resolution matches."""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Snapshot(Base):
    __tablename__ = "snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    kind: Mapped[str] = mapped_column(String)  # full | refresh | slice
    status: Mapped[str] = mapped_column(String)  # running | completed | failed | partial
    leagues: Mapped[list] = mapped_column(JSON, default=list)
    seasons: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)


class IngestProgress(Base):
    __tablename__ = "ingest_progress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_id: Mapped[int] = mapped_column(ForeignKey("snapshots.id"), index=True)
    league_code: Mapped[str] = mapped_column(String)
    season_start_year: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String)  # fbref | tm | resolved | loaded
    status: Mapped[str] = mapped_column(String)  # pending | done | failed
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class EntityMatch(Base):
    __tablename__ = "entity_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fbref_id: Mapped[str] = mapped_column(String, index=True)
    tm_player_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, index=True)  # auto_accepted | pending_review | confirmed | rejected | unmatched
    candidate_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
```

- [ ] **Step 6: Register models** — replace `backend/app/models/__init__.py` contents with:

```python
"""Import all model modules so Base.metadata is fully populated (Alembic autogenerate)."""

from app.models import facts, ingest, reference  # noqa: F401
```

- [ ] **Step 7: Run tests + lint**

Run: `uv run pytest tests/test_models_metadata.py -v` → Expected: 4 passed.
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 8: Commit**

```bash
git add backend/app/models/reference.py backend/app/models/facts.py backend/app/models/ingest.py backend/app/models/__init__.py backend/tests/test_models_metadata.py
git commit -m "feat: add phase 1 ingestion models" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: Alembic migration for the schema

**Files:**
- Modify: `backend/alembic/env.py` (import models so autogenerate sees them)
- Create: `backend/alembic/versions/<rev>_phase_1_ingestion_schema.py` (generated)

**Interfaces:**
- Consumes: models from Task 4; running `flightscout-db` container.
- Produces: a migration that upgrades from the Phase 0 baseline to the full Phase 1 schema; `alembic upgrade head` applies all 10 tables. (This task's verification is manual Postgres commands — not pytest — to keep `make test` Docker-free.)

- [ ] **Step 1: Wire models into `env.py`** — in `backend/alembic/env.py`, change the model import line (currently `from app.models.base import Base  # noqa: E402`) so the model modules are imported too. Replace that single line with:

```python
from app.models.base import Base  # noqa: E402
import app.models  # noqa: E402,F401  (registers all models on Base.metadata)
```

- [ ] **Step 2: Ensure the DB is up**

Run (repo root): `make db-up` then wait for health: `docker compose ps` shows `flightscout-db ... (healthy)`. If docker isn't on PATH, refresh it (Git Bash: `export PATH="$PATH:/c/Program Files/Docker/Docker/resources/bin"`).

- [ ] **Step 3: Autogenerate the migration**

Run (from `backend/`): `uv run alembic revision --autogenerate -m "phase 1 ingestion schema"`
Expected: a new file under `backend/alembic/versions/` whose `upgrade()` contains `op.create_table(...)` for all 10 tables (`leagues, clubs, players, player_season_stats, market_valuations, transfers, injuries_availability, snapshots, ingest_progress, entity_matches`).

- [ ] **Step 4: Review the generated migration**

Open the generated file and confirm: all 10 `create_table` calls present; `player_season_stats` stat columns are `nullable=True`; unique constraints `uq_player_season_team` and `uq_player_valuation_date` present; foreign keys to `players`, `leagues`, `clubs`, `snapshots` present; `downgrade()` drops all tables. If autogenerate emitted anything spurious (e.g., it tried to drop `alembic_version` or reorder unrelated things), delete those lines. The alembic post-write ruff hook (configured in Phase 0) auto-formats the file.

- [ ] **Step 5: Apply and verify**

Run (from `backend/`):
```bash
uv run alembic upgrade head
uv run alembic current
```
Expected: `alembic current` shows the new revision as `(head)`.

Run (repo root): `docker compose exec db psql -U flightscout -d flightscout -c "\dt"`
Expected: all 10 new tables listed alongside `alembic_version`.

- [ ] **Step 6: Verify downgrade is clean (then re-upgrade)**

Run (from `backend/`):
```bash
uv run alembic downgrade -1
uv run alembic upgrade head
```
Expected: both succeed with no error (proves `downgrade()` is valid).

- [ ] **Step 7: Lint + commit**

```bash
uv run ruff check .
git add backend/alembic/env.py backend/alembic/versions/
git commit -m "feat: add alembic migration for phase 1 ingestion schema" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: As-of seed helper + early anti-leakage test

**Files:**
- Create: `backend/app/data/__init__.py` (empty)
- Create: `backend/app/data/asof.py`
- Test: `backend/tests/test_asof_leakage.py`

**Interfaces:**
- Consumes: models (Task 4), `season_end_date` (Task 3).
- Produces: `valuations_as_of(session, as_of: date) -> list[MarketValuation]`; `season_stats_as_of(session, as_of: date) -> list[PlayerSeasonStats]`. These are the **Rule #1 pattern seed** — Phase 2 replaces them with the full data-access layer; keep them minimal.

- [ ] **Step 1: Write the failing test** — `backend/tests/test_asof_leakage.py`:

```python
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.data.asof import season_stats_as_of, valuations_as_of
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.reference import League, Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _seed(s: Session) -> None:
    lg = League(
        code="POR-Primeira Liga", name="Primeira Liga", country="Portugal",
        strength_coefficient=0.85, fbref_name="Primeira Liga", tm_competition_code="PO1",
        season_start_month=8, season_end_month=5,
    )
    p = Player(full_name="Test Player", normalized_name="test player", is_goalkeeper=False)
    s.add_all([lg, p])
    s.flush()
    now = datetime.now(timezone.utc)
    # 2022-23 season (ends 2023-05) — visible at a 2023-07-01 cutoff
    s.add(PlayerSeasonStats(
        player_id=p.id, league_id=lg.id, season_start_year=2022, season_label="2022-2023",
        team="Benfica", minutes=2000, source="fbref", retrieved_at=now,
    ))
    # 2024-25 season (ends 2025-05) — must be INVISIBLE at 2023-07-01
    s.add(PlayerSeasonStats(
        player_id=p.id, league_id=lg.id, season_start_year=2024, season_label="2024-2025",
        team="Benfica", minutes=1500, source="fbref", retrieved_at=now,
    ))
    s.add(MarketValuation(
        player_id=p.id, valuation_date=date(2023, 1, 1), value_eur=10_000_000,
        source="transfermarkt", retrieved_at=now,
    ))
    s.add(MarketValuation(
        player_id=p.id, valuation_date=date(2024, 8, 1), value_eur=25_000_000,
        source="transfermarkt", retrieved_at=now,
    ))
    s.commit()


def test_future_season_stats_are_invisible_as_of_cutoff(session: Session) -> None:
    _seed(session)
    visible = season_stats_as_of(session, date(2023, 7, 1))
    years = {row.season_start_year for row in visible}
    assert years == {2022}  # the 2024-25 season must not leak


def test_future_valuations_are_invisible_as_of_cutoff(session: Session) -> None:
    _seed(session)
    visible = valuations_as_of(session, date(2023, 7, 1))
    dates = {row.valuation_date for row in visible}
    assert dates == {date(2023, 1, 1)}  # the 2024-08-01 valuation must not leak
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/test_asof_leakage.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.data.asof'`.

- [ ] **Step 3: Implement** — `backend/app/data/__init__.py` empty, and `backend/app/data/asof.py`:

```python
"""As-of visibility helpers (Rule #1 pattern seed; the full data-access layer is Phase 2).

A fact is visible at `as_of` only if the period it REFERS TO ended on/before that date.
Nothing here may return rows referring to periods after `as_of`.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.normalize import season_end_date
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.reference import League


def valuations_as_of(session: Session, as_of: date) -> list[MarketValuation]:
    stmt = select(MarketValuation).where(MarketValuation.valuation_date <= as_of)
    return list(session.execute(stmt).scalars().all())


def season_stats_as_of(session: Session, as_of: date) -> list[PlayerSeasonStats]:
    stmt = select(PlayerSeasonStats, League).join(
        League, PlayerSeasonStats.league_id == League.id
    )
    rows = session.execute(stmt).all()
    return [
        stat
        for stat, league in rows
        if season_end_date(stat.season_start_year, league.season_end_month) <= as_of
    ]
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/test_asof_leakage.py -v`
Expected: 2 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/data/__init__.py backend/app/data/asof.py backend/tests/test_asof_leakage.py
git commit -m "feat: add as-of seed helpers with anti-leakage test" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 7: Raw-response disk cache (`cache.py`)

**Files:**
- Create: `backend/app/ingest/cache.py`
- Test: `backend/tests/ingest/test_cache.py`

**Interfaces:**
- Consumes: nothing (takes a base dir + source explicitly).
- Produces: dataclass `CachedResponse(content: bytes, url: str, fetched_at: str, status: int, source: str)`; class `RawCache(base_dir: Path)` with `get(source: str, url: str) -> CachedResponse | None` and `set(source: str, url: str, content: bytes, status: int, fetched_at: str) -> None`. Task 8 (RequestsFetcher) composes this. Content is stored as a file + a sidecar `.meta.json`; the filename is the sha1 of `url` under `base_dir/<source>/`.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_cache.py`:

```python
from app.ingest.cache import RawCache


def test_miss_returns_none(tmp_path) -> None:
    cache = RawCache(tmp_path)
    assert cache.get("fbref", "https://x/y") is None


def test_set_then_get_roundtrips(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/y", b"<html>hi</html>", 200, "2026-07-06T00:00:00Z")
    got = cache.get("fbref", "https://x/y")
    assert got is not None
    assert got.content == b"<html>hi</html>"
    assert got.url == "https://x/y"
    assert got.status == 200
    assert got.source == "fbref"
    assert got.fetched_at == "2026-07-06T00:00:00Z"


def test_distinct_urls_do_not_collide(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/a", b"AAA", 200, "t")
    cache.set("fbref", "https://x/b", b"BBB", 200, "t")
    assert cache.get("fbref", "https://x/a").content == b"AAA"
    assert cache.get("fbref", "https://x/b").content == b"BBB"


def test_sources_are_isolated(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/y", b"F", 200, "t")
    assert cache.get("transfermarkt", "https://x/y") is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_cache.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.cache'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/cache.py`:

```python
"""Raw-response disk cache. Stores raw bytes + retrieval metadata so a full re-run
never re-hits the source sites (BRIEF scraping constraints)."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CachedResponse:
    content: bytes
    url: str
    fetched_at: str
    status: int
    source: str


class RawCache:
    def __init__(self, base_dir: Path) -> None:
        self._base = Path(base_dir)

    def _paths(self, source: str, url: str) -> tuple[Path, Path]:
        key = hashlib.sha1(url.encode("utf-8")).hexdigest()
        folder = self._base / source
        return folder / f"{key}.body", folder / f"{key}.meta.json"

    def get(self, source: str, url: str) -> CachedResponse | None:
        body_path, meta_path = self._paths(source, url)
        if not body_path.exists() or not meta_path.exists():
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return CachedResponse(
            content=body_path.read_bytes(),
            url=meta["url"],
            fetched_at=meta["fetched_at"],
            status=meta["status"],
            source=meta["source"],
        )

    def set(
        self, source: str, url: str, content: bytes, status: int, fetched_at: str
    ) -> None:
        body_path, meta_path = self._paths(source, url)
        body_path.parent.mkdir(parents=True, exist_ok=True)
        body_path.write_bytes(content)
        meta_path.write_text(
            json.dumps(
                {"url": url, "status": status, "fetched_at": fetched_at, "source": source}
            ),
            encoding="utf-8",
        )
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_cache.py -v`
Expected: 4 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/cache.py backend/tests/ingest/test_cache.py
git commit -m "feat: add raw-response disk cache" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 8: Polite requests transport (`fetchers.py`)

**Files:**
- Create: `backend/app/ingest/fetchers.py`
- Test: `backend/tests/ingest/test_fetchers.py`

**Interfaces:**
- Consumes: `RawCache` (Task 7), `app.config.settings` (Task 1).
- Produces: `Protocol Fetcher` with `fetch(url: str) -> CachedResponse`; class `RequestsFetcher(cache, source, user_agent, min_delay, max_delay, client=None, sleep=time.sleep, now=..., rng=random.random)` whose `fetch(url)` is **read-through** (cache hit → return, no network, no sleep; miss → HTTP GET with politeness delay + retry/backoff, store, return). Injectable `client` (an `httpx.Client`), `sleep`, `now`, and `rng` make it testable without network or real waiting. Sub-plans 2–3 build the browser transport and the adapters on top of this shape.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_fetchers.py`:

```python
import httpx
import pytest

from app.ingest.cache import RawCache
from app.ingest.fetchers import RequestsFetcher


def _fetcher(tmp_path, handler, sleeps):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return RequestsFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        user_agent="FlightScout/test",
        min_delay=3.0,
        max_delay=6.0,
        client=client,
        sleep=lambda s: sleeps.append(s),
        now=lambda: "2026-07-06T00:00:00Z",
        rng=lambda: 0.0,
    )


def test_fetch_hits_network_on_miss_and_caches(tmp_path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(200, content=b"PAYLOAD")

    sleeps: list[float] = []
    f = _fetcher(tmp_path, handler, sleeps)
    got = f.fetch("https://tm/x")
    assert got.content == b"PAYLOAD"
    assert got.status == 200
    assert len(calls) == 1
    assert sleeps == [3.0]  # min_delay + rng()*(max-min) with rng()=0


def test_second_fetch_is_cache_hit_no_network_no_sleep(tmp_path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(200, content=b"PAYLOAD")

    sleeps: list[float] = []
    f = _fetcher(tmp_path, handler, sleeps)
    f.fetch("https://tm/x")
    f.fetch("https://tm/x")
    assert len(calls) == 1  # only the first hit the network
    assert sleeps == [3.0]  # only the first slept


def test_sends_user_agent(tmp_path) -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, content=b"OK")

    f = _fetcher(tmp_path, handler, [])
    f.fetch("https://tm/x")
    assert seen["ua"] == "FlightScout/test"


def test_retries_on_transient_error_then_succeeds(tmp_path) -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(503, content=b"busy")
        return httpx.Response(200, content=b"OK")

    f = _fetcher(tmp_path, handler, [])
    got = f.fetch("https://tm/x")
    assert got.status == 200
    assert attempts["n"] == 2


def test_raises_after_exhausting_retries(tmp_path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=b"busy")

    f = _fetcher(tmp_path, handler, [])
    with pytest.raises(RuntimeError):
        f.fetch("https://tm/x")
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_fetchers.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.fetchers'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/fetchers.py`:

```python
"""Polite HTTP transport. Read-through the raw cache; delay + retry only on real hits."""

import random
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Protocol

import httpx

from app.ingest.cache import CachedResponse, RawCache

_MAX_ATTEMPTS = 3
_TRANSIENT_STATUS = {429, 500, 502, 503, 504}


def _default_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Fetcher(Protocol):
    def fetch(self, url: str) -> CachedResponse: ...


class RequestsFetcher:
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
    ) -> None:
        self._cache = cache
        self._source = source
        self._min_delay = min_delay
        self._max_delay = max_delay
        self._client = client or httpx.Client(headers={"User-Agent": user_agent})
        if client is not None:
            client.headers["User-Agent"] = user_agent
        self._sleep = sleep
        self._now = now
        self._rng = rng

    def fetch(self, url: str) -> CachedResponse:
        cached = self._cache.get(self._source, url)
        if cached is not None:
            return cached
        self._sleep(self._min_delay + self._rng() * (self._max_delay - self._min_delay))
        last_status = None
        for _ in range(_MAX_ATTEMPTS):
            response = self._client.get(url)
            last_status = response.status_code
            if last_status not in _TRANSIENT_STATUS:
                break
        if last_status in _TRANSIENT_STATUS:
            raise RuntimeError(f"{self._source} fetch failed for {url}: HTTP {last_status}")
        fetched_at = self._now()
        self._cache.set(self._source, url, response.content, last_status, fetched_at)
        return CachedResponse(
            content=response.content,
            url=url,
            fetched_at=fetched_at,
            status=last_status,
            source=self._source,
        )
```

Note: retries reuse the same injected `client`; the politeness delay is applied once per network fetch (before the attempt loop), so cache hits never sleep and retries don't multiply the base delay. The `User-Agent` is forced onto an injected client's headers so the test's `MockTransport` sees it.

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_fetchers.py -v`
Expected: 5 passed.

- [ ] **Step 5: Run the whole suite + lint**

Run: `uv run pytest -q` → Expected: all sub-plan-1 tests plus the Phase 0 tests pass (config, cli, health, models metadata, leagues, normalize, cache, fetchers, asof-leakage).
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 6: Commit**

```bash
git add backend/app/ingest/fetchers.py backend/tests/ingest/test_fetchers.py
git commit -m "feat: add polite requests transport with cache read-through" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## End-of-sub-plan verification

| Check | Command | Expected |
|---|---|---|
| Full suite, no Docker/Chrome | `cd backend && uv run pytest -q` | all pass |
| Lint | `cd backend && uv run ruff check .` | All checks passed! |
| Schema applies to Postgres | `make db-up && cd backend && uv run alembic upgrade head && uv run alembic current` | new revision `(head)` |
| 10 tables present | `docker compose exec db psql -U flightscout -d flightscout -c "\dt"` | all 10 + `alembic_version` |
| Anti-leakage pattern | `cd backend && uv run pytest tests/test_asof_leakage.py -v` | 2 passed |
| `data/` ignored | `git check-ignore data/cache/x` | prints the path |
| Conventional commits | `git log --oneline` | 8 new `feat:` commits |

**Known limitations at sub-plan-1 close (state these):** no scraping yet (FBref browser transport + adapters are sub-plans 2–3; name normalization + fuzzy matching are sub-plan 4; orchestration/coverage is sub-plan 5). `tm_competition_code`/`fbref_name` for non-Big-5 leagues are unverified placeholders in `leagues.py`, resolved when the adapters run. The as-of helpers in `app/data/asof.py` are a Rule #1 seed, not the Phase 2 data-access layer.
