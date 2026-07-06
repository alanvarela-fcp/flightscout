# FlightScout Phase 1 — Sub-plan 2: FBref Browser Adapter — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Read FBref player-season stats for all 9 leagues by parsing FBref's HTML tables, fetched through an undetected-Chrome browser transport that gets past Cloudflare — producing typed per-player-season records the loader (a later sub-plan) will persist.

**Architecture:** A deterministic parsing core built and tested first against synthetic HTML fixtures (no browser, no network): a URL builder, a table parser that un-comments FBref's comment-wrapped tables and reads cells by `data-stat`, and an adapter that merges the 9 stat tables into one record per player. Then the `BrowserFetcher` (same `Fetcher` protocol as sub-plan 1's `RequestsFetcher`, reusing the same `RawCache`) wrapping seleniumbase's undetected-Chrome, unit-tested with an injected fake page-fetch. Finally a **live validation task** that records real FBref fixtures and runs the parser against them — the go/no-go on the €0 local-scraping approach for FBref.

**Tech Stack:** Python 3.11, BeautifulSoup4 + lxml (parsing), seleniumbase undetected-Chrome (transport), pytest. Run all backend commands with `uv run …` from `backend/`.

## Global Constraints

- Python 3.11+, full type hints; `ruff` clean (`select = ["E","F","I","UP","B"]`, line-length 100) — run `uv run ruff check .` before every commit.
- Conventional Commits; every commit body ends with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- `make test` must pass **without Docker, Chrome, or network** — Tasks 1–5 are pure Python / synthetic fixtures. The live task (Task 6) is manual and its golden test skips when the real fixtures are absent, so CI stays green; but the task's deliverable is that the golden test PASSES with the recorded fixtures committed.
- All scraping isolated behind adapters in `backend/app/ingest/`; import-clean of any FastAPI/UI code.
- The loader ingests everything unfiltered — the adapter returns records for **every** player found (all positions, all minutes, goalkeepers included). No eligibility/minutes filtering here (Phase 2/3).
- Reuse sub-plan 1's `Fetcher` protocol (`fetch(url: str) -> CachedResponse`) and `RawCache`. The browser transport must be cache read-through exactly like `RequestsFetcher`.
- Politeness: FBref browser fetches sleep `settings.fbref_request_delay_seconds` (7.0) before each network fetch; a Cloudflare challenge triggers escalating backoff + retry, never a tight loop.
- `datetime` timezone: import `UTC` directly (`from datetime import UTC, datetime`; `datetime.now(UTC)`) — do NOT write `datetime.UTC` where `datetime` is the class (that was a real bug in sub-plan 1).

**Repo:** `<repo>`. Backend root: `backend/`. A healthy Postgres container exists (`make db-up`) but is not needed for this sub-plan.

## AMENDMENT 2026-07-06 (controller, during execution — spec-alignment fix)

Mid-season transfers: FBref lists one row per (player, squad) stint on single-league pages, and the approved spec's schema keys `player_season_stats` on `(player, league, season, team)`. The original Task 3/4 contracts collapsed multi-team rows into one (last-write-wins) — a plan bug vs the spec. **Amended contracts:** `parse_stat_table(html, stat_type) -> list[dict[str, str]]` (each row dict carries `"fbref_id"` + `"player"` + its data-stat cells; rows with an empty/missing id are skipped); `FbrefAdapter.read_player_season` groups rows across tables by `(fbref_id, squad-or-team)` and returns one `FbrefPlayerSeason` per player-team stint. Exact code lives in the execution dispatches for the Task 3 fix and Task 4; tests extended with a mid-season-transfer case.

## FBref reference facts (from recon; sources in scratchpad/recon-fbref-html.md)

- Tables: `id="stats_{stat_type}"` inside `div id="div_stats_{stat_type}"`. The 9 outfield stat_types: `standard, shooting, passing, passing_types, gca, defense, possession, playing_time, misc`.
- **Comment quirk:** most secondary tables ship inside `<!-- … -->`. Un-comment by globally stripping `<!--` and `-->` before parsing, then select tables by id.
- **Cell access:** every value cell is `<td data-stat="KEY">`; the player-name cell is `<th scope="row" data-stat="player" data-append-csv="{fbref_id}">`. Iterate by `data-stat`, never by column order.
- **Player id:** `th.get("data-append-csv")`, fallback `th.find("a")["href"].split("/")[3]`.
- **Metric → `data-stat`:** minutes=`minutes`, starts=`games_starts`, matches=`games`, goals=`goals`, assists=`assists`, xg=`xg`, npxg=`npxg`, xa=`xa`, xAG=`xg_assist`, sca=`sca`, gca=`gca`, progressive_passes=`progressive_passes`, progressive_carries=`progressive_carries`, key_passes=`assisted_shots`, tackles=`tackles`, interceptions=`interceptions`, aerials_won=`aerials_won`, aerials_won_pct=`aerials_won_pct`, yellow=`cards_yellow`, red=`cards_red`; identity: player=`player`, position=`position`, nationality=`nationality`, age=`age`, birth_year=`birth_year`, team=`squad`.
- **URL:** `https://fbref.com/en/comps/{comp_id}/{season}/{page}/{season}-{url_name}-Stats` (single-league form, no `/players/`). Page slug: `standard→stats`, `playing_time→playingtime`, all others = the token. Season slug `YYYY-YYYY`.
- **comp ids / url names:** ENG 9 `Premier-League`, ESP 12 `La-Liga`, GER 20 `Bundesliga`, ITA 11 `Serie-A`, FRA 13 `Ligue-1`, POR 32 `Primeira-Liga`, NED 23 `Eredivisie`, BEL 37 `Belgian-Pro-League`, POL 36 `Ekstraklasa`. The 5 Big-5 ids are confirmed; POR/NED/BEL/POL ids are standard-but-unverified and are checked live in Task 6.

---

### Task 1: Dependencies, config, and league registry extension

**Files:**
- Modify: `backend/pyproject.toml` (add beautifulsoup4, lxml, seleniumbase)
- Modify: `backend/app/config.py` (FBref settings)
- Modify: `backend/app/ingest/leagues.py` (add `fbref_comp_id`, `fbref_url_name`)
- Test: `backend/tests/ingest/test_leagues.py` (extend), `backend/tests/test_config.py` (extend)

**Interfaces:**
- Produces: `League.fbref_comp_id: int`, `League.fbref_url_name: str` on the existing dataclass; `settings.fbref_base_url: str`, `settings.chrome_headless: bool`, `settings.chrome_binary_path: str | None`. Tasks 2–6 consume these.

- [ ] **Step 1: Add failing tests** — append to `backend/tests/ingest/test_leagues.py`:

```python
def test_fbref_comp_ids_and_url_names() -> None:
    assert get_league("ENG-Premier League").fbref_comp_id == 9
    assert get_league("ENG-Premier League").fbref_url_name == "Premier-League"
    assert get_league("GER-Bundesliga").fbref_comp_id == 20
    assert get_league("GER-Bundesliga").fbref_url_name == "Bundesliga"  # not "Fußball-Bundesliga"
    assert get_league("POR-Primeira Liga").fbref_comp_id == 32
    assert get_league("POL-Ekstraklasa").fbref_url_name == "Ekstraklasa"


def test_every_league_has_positive_comp_id_and_hyphenated_url_name() -> None:
    for lg in LEAGUES:
        assert lg.fbref_comp_id > 0
        assert " " not in lg.fbref_url_name
```

Append to `backend/tests/test_config.py`:

```python
def test_fbref_settings_defaults() -> None:
    s = Settings(_env_file=None)
    assert s.fbref_base_url == "https://fbref.com"
    assert s.chrome_headless is True
    assert s.chrome_binary_path is None
```

- [ ] **Step 2: Run to verify they fail**

Run (from `backend/`): `uv run pytest tests/ingest/test_leagues.py tests/test_config.py -q`
Expected: FAIL — `AttributeError: 'League' object has no attribute 'fbref_comp_id'` and missing `fbref_base_url`.

- [ ] **Step 3: Add the settings** — in `backend/app/config.py`, add to `Settings` (after `fbref_request_delay_seconds`):

```python
    fbref_base_url: str = "https://fbref.com"
    chrome_headless: bool = True
    chrome_binary_path: str | None = None
```

- [ ] **Step 4: Extend the `League` dataclass** — in `backend/app/ingest/leagues.py`, add two fields at the END of the dataclass (after `season_end_month`):

```python
    fbref_comp_id: int
    fbref_url_name: str
```

Then append the two values to the END of every `League(...)` construction, in this order (comp_id, url_name):

```python
LEAGUES: tuple[League, ...] = (
    League(
        "ENG-Premier League", "Premier League", "England", 1.00, "Premier League", "GB1", 8, 5,
        9, "Premier-League",
    ),
    League("ESP-La Liga", "La Liga", "Spain", 1.00, "La Liga", "ES1", 8, 5, 12, "La-Liga"),
    League(
        "GER-Bundesliga", "Bundesliga", "Germany", 1.00, "Fußball-Bundesliga", "L1", 8, 5,
        20, "Bundesliga",
    ),
    League("ITA-Serie A", "Serie A", "Italy", 1.00, "Serie A", "IT1", 8, 5, 11, "Serie-A"),
    League("FRA-Ligue 1", "Ligue 1", "France", 0.95, "Ligue 1", "FR1", 8, 5, 13, "Ligue-1"),
    League(
        "POR-Primeira Liga", "Primeira Liga", "Portugal", 0.85, "Primeira Liga", "PO1", 8, 5,
        32, "Primeira-Liga",
    ),
    League(
        "NED-Eredivisie", "Eredivisie", "Netherlands", 0.85, "Eredivisie", "NL1", 8, 5,
        23, "Eredivisie",
    ),
    League(
        "BEL-Pro League", "Belgian Pro League", "Belgium", 0.80, "Belgian Pro League", "BE1",
        8, 5, 37, "Belgian-Pro-League",
    ),
    League(
        "POL-Ekstraklasa", "Ekstraklasa", "Poland", 0.75, "Ekstraklasa", "PL1", 7, 5,
        36, "Ekstraklasa",
    ),
)
```

Also update the module docstring's second sentence to mention the FBref fields: `fbref_name is the FBref Competition Name (for name-matching); fbref_comp_id and fbref_url_name build FBref URLs (the 4 non-Big-5 comp ids are verified live in sub-plan 2 Task 6).`

- [ ] **Step 5: Add the dependencies** — in `backend/pyproject.toml` `[project].dependencies`, add:

```toml
    "beautifulsoup4>=4.12",
    "lxml>=5.0",
    "seleniumbase>=4.38",
```
Then run `uv sync` from `backend/`.

- [ ] **Step 6: Run tests + lint**

Run: `uv run pytest tests/ingest/test_leagues.py tests/test_config.py -q` → Expected: all pass.
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 7: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/app/config.py backend/app/ingest/leagues.py backend/tests/ingest/test_leagues.py backend/tests/test_config.py
git commit -m "feat: add fbref comp ids/url names, browser deps and settings" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: FBref URL builder

**Files:**
- Create: `backend/app/ingest/fbref_urls.py`
- Test: `backend/tests/ingest/test_fbref_urls.py`

**Interfaces:**
- Consumes: `League` (Task 1), `app.ingest.normalize.season_label` (sub-plan 1).
- Produces: `STAT_TYPES: tuple[str, ...]` (the 9); `player_season_stats_url(league: League, season_start_year: int, stat_type: str, base_url: str = "https://fbref.com") -> str`. Tasks 4 and 6 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_fbref_urls.py`:

```python
import pytest

from app.ingest.fbref_urls import STAT_TYPES, player_season_stats_url
from app.ingest.leagues import get_league


def test_nine_stat_types() -> None:
    assert STAT_TYPES == (
        "standard", "shooting", "passing", "passing_types", "gca",
        "defense", "possession", "playing_time", "misc",
    )


def test_standard_url_uses_stats_slug() -> None:
    url = player_season_stats_url(get_league("ENG-Premier League"), 2023, "standard")
    assert url == "https://fbref.com/en/comps/9/2023-2024/stats/2023-2024-Premier-League-Stats"


def test_playing_time_url_uses_playingtime_slug() -> None:
    url = player_season_stats_url(get_league("ENG-Premier League"), 2023, "playing_time")
    assert url == (
        "https://fbref.com/en/comps/9/2023-2024/playingtime/2023-2024-Premier-League-Stats"
    )


def test_advanced_slug_equals_token() -> None:
    url = player_season_stats_url(get_league("POR-Primeira Liga"), 2022, "gca")
    assert url == "https://fbref.com/en/comps/32/2022-2023/gca/2022-2023-Primeira-Liga-Stats"


def test_base_url_override() -> None:
    url = player_season_stats_url(
        get_league("ESP-La Liga"), 2022, "passing", base_url="https://x.test"
    )
    assert url == "https://x.test/en/comps/12/2022-2023/passing/2022-2023-La-Liga-Stats"


def test_unknown_stat_type_raises() -> None:
    with pytest.raises(ValueError):
        player_season_stats_url(get_league("ESP-La Liga"), 2022, "nope")
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_fbref_urls.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.fbref_urls'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/fbref_urls.py`:

```python
"""Build FBref single-league player-season stat-page URLs."""

from app.ingest.leagues import League
from app.ingest.normalize import season_label

STAT_TYPES: tuple[str, ...] = (
    "standard",
    "shooting",
    "passing",
    "passing_types",
    "gca",
    "defense",
    "possession",
    "playing_time",
    "misc",
)

# URL page slug differs from the stat_type token for a few pages.
_PAGE_SLUGS: dict[str, str] = {
    "standard": "stats",
    "playing_time": "playingtime",
}


def _page_slug(stat_type: str) -> str:
    if stat_type not in STAT_TYPES:
        raise ValueError(f"Unknown FBref stat_type: {stat_type!r}")
    return _PAGE_SLUGS.get(stat_type, stat_type)


def player_season_stats_url(
    league: League,
    season_start_year: int,
    stat_type: str,
    base_url: str = "https://fbref.com",
) -> str:
    page = _page_slug(stat_type)
    season = season_label(season_start_year)  # e.g. "2023-2024"
    return (
        f"{base_url}/en/comps/{league.fbref_comp_id}/{season}/{page}/"
        f"{season}-{league.fbref_url_name}-Stats"
    )
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_fbref_urls.py -v`
Expected: 6 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/fbref_urls.py backend/tests/ingest/test_fbref_urls.py
git commit -m "feat: add fbref url builder" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: FBref table parser (comment-unwrap + data-stat extraction)

**Files:**
- Create: `backend/app/ingest/fbref_parse.py`
- Test: `backend/tests/ingest/test_fbref_parse.py`

**Interfaces:**
- Consumes: nothing (pure parsing over HTML bytes/str). Requires `beautifulsoup4` + `lxml` (Task 1).
- Produces: `parse_stat_table(html: str | bytes, stat_type: str) -> dict[str, dict[str, str]]` — maps `fbref_id -> {data_stat_key: text_value}` (the player-name cell is included under key `"player"`). Returns `{}` if the `stats_{stat_type}` table is absent. Task 4 (adapter) consumes this.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_fbref_parse.py`:

```python
from app.ingest.fbref_parse import parse_stat_table

# Synthetic FBref-shaped HTML: an UN-commented standard table (John Doe with data-append-csv)
# and a COMMENT-WRAPPED gca table (Jane Roe, id only via href — no data-append-csv).
SAMPLE = """
<html><body>
<div id="div_stats_standard">
<table id="stats_standard"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="position">MF</td><td data-stat="nationality">por POR</td>
<td data-stat="age">21-100</td><td data-stat="squad">Benfica</td>
<td data-stat="birth_year">2002</td>
<td data-stat="minutes">1,710</td><td data-stat="goals">5</td>
<td data-stat="progressive_passes">120</td></tr>
<tr class="thead"><th>spacer</th></tr>
</tbody></table>
</div>
<!--
<div id="div_stats_gca">
<table id="stats_gca"><tbody>
<tr><th scope="row" data-stat="player">
<a href="/en/players/bbbb2222/Jane-Roe">Jane Roe</a></th>
<td data-stat="sca">40</td><td data-stat="gca">6</td></tr>
</tbody></table>
</div>
-->
</body></html>
"""


def test_parses_uncommented_standard_table() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    assert set(rows) == {"aaaa1111"}
    john = rows["aaaa1111"]
    assert john["player"] == "John Doe"
    assert john["position"] == "MF"
    assert john["minutes"] == "1,710"
    assert john["goals"] == "5"
    assert john["progressive_passes"] == "120"
    assert john["birth_year"] == "2002"


def test_parses_comment_wrapped_gca_table_and_href_id_fallback() -> None:
    rows = parse_stat_table(SAMPLE, "gca")
    assert set(rows) == {"bbbb2222"}  # id recovered from href, no data-append-csv
    assert rows["bbbb2222"]["sca"] == "40"
    assert rows["bbbb2222"]["gca"] == "6"


def test_missing_table_returns_empty() -> None:
    assert parse_stat_table(SAMPLE, "defense") == {}


def test_accepts_bytes() -> None:
    rows = parse_stat_table(SAMPLE.encode("utf-8"), "standard")
    assert "aaaa1111" in rows


def test_skips_spacer_rows_without_player_cell() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    assert len(rows) == 1  # the class="thead" spacer row is ignored
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_fbref_parse.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.fbref_parse'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/fbref_parse.py`:

```python
"""Parse a single FBref player-season stat table into {fbref_id: {data_stat: value}}.

FBref hides most secondary tables inside HTML comments; we strip the comment markers
globally, then select the target table by id and read every cell by its data-stat.
"""

from bs4 import BeautifulSoup, Tag


def _fbref_id(player_th: Tag) -> str | None:
    csv_id = player_th.get("data-append-csv")
    if csv_id:
        return str(csv_id)
    a = player_th.find("a")
    if a is not None and a.get("href"):
        href = str(a["href"])
        parts = href.split("/")
        # "/en/players/<id>/Name" -> ["", "en", "players", "<id>", "Name"]
        if len(parts) >= 4 and parts[1] == "en" and parts[2] == "players":
            return parts[3]
    return None


def parse_stat_table(html: str | bytes, stat_type: str) -> dict[str, dict[str, str]]:
    if isinstance(html, bytes):
        html = html.decode("utf-8", errors="replace")
    # Un-comment: FBref ships secondary tables inside <!-- ... -->.
    uncommented = html.replace("<!--", "").replace("-->", "")
    soup = BeautifulSoup(uncommented, "lxml")
    table = soup.find("table", id=f"stats_{stat_type}")
    if table is None:
        return {}
    result: dict[str, dict[str, str]] = {}
    for tr in table.find_all("tr"):
        player_th = tr.find("th", attrs={"data-stat": "player"})
        if player_th is None:
            continue  # header/spacer row
        fbref_id = _fbref_id(player_th)
        if fbref_id is None:
            continue
        row: dict[str, str] = {"player": player_th.get_text(strip=True)}
        for td in tr.find_all("td"):
            key = td.get("data-stat")
            if key:
                row[str(key)] = td.get_text(strip=True)
        result[fbref_id] = row
    return result
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_fbref_parse.py -v`
Expected: 5 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/fbref_parse.py backend/tests/ingest/test_fbref_parse.py
git commit -m "feat: add fbref table parser with comment-unwrapping" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: FBref adapter (assemble the 9 tables into player-season records)

**Files:**
- Create: `backend/app/ingest/fbref.py`
- Test: `backend/tests/ingest/test_fbref_adapter.py`

**Interfaces:**
- Consumes: `Fetcher` protocol + `CachedResponse` (sub-plan 1 `app.ingest.fetchers`/`cache`), `player_season_stats_url` + `STAT_TYPES` (Task 2), `parse_stat_table` (Task 3), `League` (Task 1).
- Produces: dataclass `FbrefPlayerSeason` (fields below) and `class FbrefAdapter` with `read_player_season(league: League, season_start_year: int) -> list[FbrefPlayerSeason]`. The loader sub-plan consumes `FbrefPlayerSeason`.

**Note for the loader sub-plan (not this task):** `FbrefPlayerSeason` carries BOTH `xa` (FBref "xA") and `xag` (FBref "xAG" / `xg_assist`). The sub-plan 1 `player_season_stats` model has only an `xa` column — the loader must decide the mapping (recommended: add an `xag` column via migration and store both; xAG is the metric FBref now surfaces most widely). Also `birth_year` is captured but the `players` model has only `date_of_birth`; do NOT fabricate a DOB from `birth_year` (leave DOB null for FBref-only players).

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_fbref_adapter.py`:

```python
from app.ingest.cache import CachedResponse
from app.ingest.fbref import FbrefAdapter, FbrefPlayerSeason
from app.ingest.fbref_urls import player_season_stats_url
from app.ingest.leagues import get_league

LEAGUE = get_league("POR-Primeira Liga")

# Minimal per-stat-type HTML: John Doe appears in standard + passing + gca; Jane Roe only in
# standard (so her advanced fields stay None). Keyed by the stat_type each table belongs to.
_STANDARD = """
<table id="stats_standard"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="position">MF</td><td data-stat="nationality">por POR</td>
<td data-stat="squad">Benfica</td><td data-stat="birth_year">2002</td>
<td data-stat="minutes">1,710</td><td data-stat="games_starts">18</td>
<td data-stat="goals">5</td><td data-stat="assists">3</td>
<td data-stat="xg">4.2</td><td data-stat="npxg">3.1</td>
<td data-stat="cards_yellow">4</td><td data-stat="cards_red">0</td></tr>
<tr><th scope="row" data-stat="player" data-append-csv="bbbb2222">
<a href="/en/players/bbbb2222/Jane-Roe">Jane Roe</a></th>
<td data-stat="position">FW</td><td data-stat="squad">Porto</td>
<td data-stat="minutes">900</td><td data-stat="goals">9</td></tr>
</tbody></table>
"""
_PASSING = """
<table id="stats_passing"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="xa">2.8</td><td data-stat="xg_assist">3.0</td>
<td data-stat="assisted_shots">30</td><td data-stat="progressive_passes">120</td></tr>
</tbody></table>
"""
_GCA = """
<table id="stats_gca"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="sca">40</td><td data-stat="gca">6</td></tr>
</tbody></table>
"""


class _FakeFetcher:
    """Serves per-stat-type HTML keyed by the stat_type embedded in the requested URL."""

    def __init__(self, league, season_start_year):
        self._by_url = {}
        empty = "<html><body></body></html>"
        bodies = {"standard": _STANDARD, "passing": _PASSING, "gca": _GCA}
        from app.ingest.fbref_urls import STAT_TYPES

        for st in STAT_TYPES:
            url = player_season_stats_url(league, season_start_year, st)
            self._by_url[url] = f"<html><body>{bodies.get(st, empty)}</body></html>"

    def fetch(self, url: str) -> CachedResponse:
        return CachedResponse(
            content=self._by_url[url].encode("utf-8"),
            url=url,
            fetched_at="2026-07-06T00:00:00Z",
            status=200,
            source="fbref",
        )


def test_merges_tables_into_one_record_per_player() -> None:
    adapter = FbrefAdapter(_FakeFetcher(LEAGUE, 2022))
    records = adapter.read_player_season(LEAGUE, 2022)
    by_id = {r.fbref_id: r for r in records}
    assert set(by_id) == {"aaaa1111", "bbbb2222"}

    john = by_id["aaaa1111"]
    assert isinstance(john, FbrefPlayerSeason)
    assert john.player_name == "John Doe"
    assert john.position == "MF"
    assert john.team == "Benfica"
    assert john.birth_year == 2002
    assert john.minutes == 1710  # comma stripped, int
    assert john.starts == 18
    assert john.goals == 5
    assert john.xg == 4.2
    assert john.xa == 2.8  # from passing table
    assert john.xag == 3.0  # xg_assist, from passing table
    assert john.key_passes == 30  # assisted_shots
    assert john.progressive_passes == 120
    assert john.sca == 40.0  # from gca table
    assert john.gca == 6.0
    assert john.league_code == "POR-Primeira Liga"
    assert john.season_start_year == 2022


def test_player_absent_from_advanced_tables_has_null_advanced_fields() -> None:
    adapter = FbrefAdapter(_FakeFetcher(LEAGUE, 2022))
    by_id = {r.fbref_id: r for r in adapter.read_player_season(LEAGUE, 2022)}
    jane = by_id["bbbb2222"]
    assert jane.minutes == 900
    assert jane.goals == 9
    assert jane.sca is None  # never appeared in gca table
    assert jane.progressive_passes is None
    assert jane.xag is None


def test_ingests_all_players_unfiltered() -> None:
    # No minutes/position filtering here: both players present (Jane has 900 min, still included).
    adapter = FbrefAdapter(_FakeFetcher(LEAGUE, 2022))
    assert len(adapter.read_player_season(LEAGUE, 2022)) == 2
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_fbref_adapter.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.fbref'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/fbref.py`:

```python
"""FBref adapter: fetch + parse the 9 player-season stat tables and merge into records."""

from dataclasses import dataclass

from app.ingest.fbref_parse import parse_stat_table
from app.ingest.fbref_urls import STAT_TYPES, player_season_stats_url
from app.ingest.fetchers import Fetcher
from app.ingest.leagues import League


@dataclass(slots=True)
class FbrefPlayerSeason:
    fbref_id: str
    league_code: str
    season_start_year: int
    player_name: str | None = None
    position: str | None = None
    nationality: str | None = None
    birth_year: int | None = None
    team: str | None = None
    minutes: int | None = None
    starts: int | None = None
    matches: int | None = None
    goals: int | None = None
    assists: int | None = None
    xg: float | None = None
    npxg: float | None = None
    xa: float | None = None
    xag: float | None = None
    sca: float | None = None
    gca: float | None = None
    progressive_passes: int | None = None
    progressive_carries: int | None = None
    key_passes: int | None = None
    tackles: int | None = None
    interceptions: int | None = None
    aerials_won: int | None = None
    aerials_won_pct: float | None = None
    yellow_cards: int | None = None
    red_cards: int | None = None


def _to_int(cells: dict[str, str], key: str) -> int | None:
    raw = cells.get(key)
    if not raw:
        return None
    try:
        return int(raw.replace(",", ""))
    except ValueError:
        return None


def _to_float(cells: dict[str, str], key: str) -> float | None:
    raw = cells.get(key)
    if not raw:
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def _text(cells: dict[str, str], key: str) -> str | None:
    return cells.get(key) or None


class FbrefAdapter:
    def __init__(self, fetcher: Fetcher, base_url: str = "https://fbref.com") -> None:
        self._fetcher = fetcher
        self._base_url = base_url

    def read_player_season(
        self, league: League, season_start_year: int
    ) -> list[FbrefPlayerSeason]:
        # Merge every stat table's cells into one dict per fbref_id.
        merged: dict[str, dict[str, str]] = {}
        for stat_type in STAT_TYPES:
            url = player_season_stats_url(league, season_start_year, stat_type, self._base_url)
            response = self._fetcher.fetch(url)
            for fbref_id, cells in parse_stat_table(response.content, stat_type).items():
                merged.setdefault(fbref_id, {}).update(cells)
        return [
            self._build(fbref_id, cells, league, season_start_year)
            for fbref_id, cells in merged.items()
        ]

    @staticmethod
    def _build(
        fbref_id: str, c: dict[str, str], league: League, season_start_year: int
    ) -> FbrefPlayerSeason:
        return FbrefPlayerSeason(
            fbref_id=fbref_id,
            league_code=league.code,
            season_start_year=season_start_year,
            player_name=_text(c, "player"),
            position=_text(c, "position"),
            nationality=_text(c, "nationality"),
            birth_year=_to_int(c, "birth_year"),
            team=_text(c, "squad") or _text(c, "team"),
            minutes=_to_int(c, "minutes"),
            starts=_to_int(c, "games_starts"),
            matches=_to_int(c, "games"),
            goals=_to_int(c, "goals"),
            assists=_to_int(c, "assists"),
            xg=_to_float(c, "xg"),
            npxg=_to_float(c, "npxg"),
            xa=_to_float(c, "xa"),
            xag=_to_float(c, "xg_assist"),
            sca=_to_float(c, "sca"),
            gca=_to_float(c, "gca"),
            progressive_passes=_to_int(c, "progressive_passes"),
            progressive_carries=_to_int(c, "progressive_carries"),
            key_passes=_to_int(c, "assisted_shots"),
            tackles=_to_int(c, "tackles"),
            interceptions=_to_int(c, "interceptions"),
            aerials_won=_to_int(c, "aerials_won"),
            aerials_won_pct=_to_float(c, "aerials_won_pct"),
            yellow_cards=_to_int(c, "cards_yellow"),
            red_cards=_to_int(c, "cards_red"),
        )
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_fbref_adapter.py -v`
Expected: 3 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/fbref.py backend/tests/ingest/test_fbref_adapter.py
git commit -m "feat: add fbref adapter assembling player-season records" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: BrowserFetcher (undetected-Chrome transport)

**Files:**
- Create: `backend/app/ingest/browser.py`
- Test: `backend/tests/ingest/test_browser.py`

**Interfaces:**
- Consumes: `RawCache` + `CachedResponse` (sub-plan 1), `settings` (Task 1).
- Produces: `_looks_like_challenge(html: str) -> bool`; `class SeleniumBrowser` (`get_html(url) -> str`, `close() -> None`); `class BrowserFetcher` implementing the `Fetcher` protocol (`fetch(url) -> CachedResponse`), constructed with an injectable `page_fetch: Callable[[str], str]`. Task 6 wires `SeleniumBrowser.get_html` into `BrowserFetcher`.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_browser.py`:

```python
import pytest

from app.ingest.browser import BrowserFetcher, _looks_like_challenge
from app.ingest.cache import RawCache

GOOD = "<html><body><table id='stats_standard'></table></body></html>"
CHALLENGE = "<html><head><title>Just a moment...</title></head><body>Checking your browser</body></html>"


def _fetcher(tmp_path, pages, sleeps):
    """pages: a callable url->html (a fake driver). sleeps records sleep durations."""
    return BrowserFetcher(
        cache=RawCache(tmp_path),
        source="fbref",
        delay=7.0,
        page_fetch=pages,
        sleep=lambda s: sleeps.append(s),
        now=lambda: "2026-07-06T00:00:00Z",
        max_attempts=3,
    )


def test_detects_cloudflare_challenge() -> None:
    assert _looks_like_challenge(CHALLENGE) is True
    assert _looks_like_challenge(GOOD) is False


def test_fetch_returns_and_caches_good_page(tmp_path) -> None:
    calls = []

    def pages(url):
        calls.append(url)
        return GOOD

    sleeps: list[float] = []
    f = _fetcher(tmp_path, pages, sleeps)
    got = f.fetch("https://fbref/x")
    assert got.content == GOOD.encode("utf-8")
    assert got.status == 200
    assert got.source == "fbref"
    assert len(calls) == 1
    assert sleeps[0] == 7.0  # politeness delay before the fetch


def test_second_fetch_is_cache_hit(tmp_path) -> None:
    calls = []

    def pages(url):
        calls.append(url)
        return GOOD

    f = _fetcher(tmp_path, pages, [])
    f.fetch("https://fbref/x")
    f.fetch("https://fbref/x")
    assert len(calls) == 1  # second served from cache, browser not called


def test_retries_past_challenge_then_succeeds(tmp_path) -> None:
    seq = [CHALLENGE, GOOD]

    def pages(url):
        return seq.pop(0)

    got = _fetcher(tmp_path, pages, []).fetch("https://fbref/x")
    assert got.content == GOOD.encode("utf-8")


def test_raises_when_challenge_never_clears(tmp_path) -> None:
    def pages(url):
        return CHALLENGE

    with pytest.raises(RuntimeError):
        _fetcher(tmp_path, pages, []).fetch("https://fbref/x")
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_browser.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.browser'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/browser.py`:

```python
"""Undetected-Chrome transport for Cloudflare-protected pages (FBref).

Implements the same Fetcher protocol as RequestsFetcher and reuses RawCache, so the
FBref adapter is transport-agnostic. The real browser (SeleniumBrowser) is injected as a
`page_fetch` callable, keeping BrowserFetcher unit-testable without Chrome.
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime

from app.ingest.cache import CachedResponse, RawCache

# Substrings that mark a Cloudflare interstitial rather than the real page.
_CHALLENGE_MARKERS = (
    "just a moment",
    "checking your browser",
    "cf-challenge",
    "cf-browser-verification",
    "attention required",
    "enable javascript and cookies",
)


def _default_now() -> str:
    return datetime.now(UTC).isoformat()


def _looks_like_challenge(html: str) -> bool:
    lowered = html.lower()
    return any(marker in lowered for marker in _CHALLENGE_MARKERS)


class SeleniumBrowser:
    """Lazily-created undetected-Chrome driver. Not unit-tested (needs real Chrome)."""

    def __init__(self, headless: bool = True, binary_location: str | None = None) -> None:
        self._headless = headless
        self._binary_location = binary_location
        self._driver = None

    def _ensure_driver(self):
        if self._driver is None:
            from seleniumbase import Driver

            kwargs: dict = {"uc": True, "headless": self._headless}
            if self._binary_location:
                kwargs["binary_location"] = self._binary_location
            self._driver = Driver(**kwargs)
        return self._driver

    def get_html(self, url: str) -> str:
        driver = self._ensure_driver()
        driver.get(url)
        return driver.page_source

    def close(self) -> None:
        if self._driver is not None:
            self._driver.quit()
            self._driver = None


class BrowserFetcher:
    def __init__(
        self,
        cache: RawCache,
        source: str,
        delay: float,
        page_fetch: Callable[[str], str],
        is_challenge: Callable[[str], bool] = _looks_like_challenge,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _default_now,
        max_attempts: int = 3,
    ) -> None:
        self._cache = cache
        self._source = source
        self._delay = delay
        self._page_fetch = page_fetch
        self._is_challenge = is_challenge
        self._sleep = sleep
        self._now = now
        self._max_attempts = max_attempts

    def fetch(self, url: str) -> CachedResponse:
        cached = self._cache.get(self._source, url)
        if cached is not None:
            return cached
        for attempt in range(self._max_attempts):
            self._sleep(self._delay)
            html = self._page_fetch(url)
            if not self._is_challenge(html):
                content = html.encode("utf-8")
                fetched_at = self._now()
                self._cache.set(self._source, url, content, 200, fetched_at)
                return CachedResponse(
                    content=content,
                    url=url,
                    fetched_at=fetched_at,
                    status=200,
                    source=self._source,
                )
            self._sleep(self._delay * (attempt + 1))  # escalating backoff before retry
        raise RuntimeError(
            f"{self._source}: Cloudflare challenge did not clear for {url} "
            f"after {self._max_attempts} attempts"
        )
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_browser.py -v`
Expected: 5 passed.

- [ ] **Step 5: Run the whole suite + lint**

Run: `uv run pytest -q` → Expected: all prior + new tests pass.
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 6: Commit**

```bash
git add backend/app/ingest/browser.py backend/tests/ingest/test_browser.py
git commit -m "feat: add undetected-chrome browser fetcher with cloudflare detection" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Live FBref validation — record real fixtures + golden test (needs Chrome)

This is the **go/no-go on €0 local FBref scraping**. It is the first real browser fetch against Cloudflare. It needs Chrome on the host and network. If Chrome cannot get past Cloudflare after honest attempts, STOP and report BLOCKED with the saved challenge page — do not fake fixtures; that outcome is a genuine project signal to surface, not a task failure to hide.

**Files:**
- Create: `backend/scripts/record_fbref_fixtures.py`
- Create: `backend/tests/fixtures/fbref/real/` (recorded HTML, committed)
- Create: `backend/tests/ingest/test_fbref_golden.py`

**Interfaces:**
- Consumes: `SeleniumBrowser` + `BrowserFetcher` (Task 5), `player_season_stats_url` (Task 2), `parse_stat_table` (Task 3), `settings` (Task 1).
- Produces: committed real fixtures + a golden test that converts the recon's MEDIUM-confidence data-stat/table-id/comp-id flags into verified facts.

- [ ] **Step 1: Write the recorder script** — `backend/scripts/record_fbref_fixtures.py`:

```python
"""Record real FBref stat-page HTML for Primeira Liga 2022-23 into test fixtures.

One-time/dev use. Needs Chrome. Politely fetches the 6 pages carrying our flagged metrics.
Run: uv run python scripts/record_fbref_fixtures.py
"""

from pathlib import Path

from app.config import settings
from app.ingest.browser import BrowserFetcher, SeleniumBrowser
from app.ingest.cache import RawCache
from app.ingest.fbref_urls import player_season_stats_url
from app.ingest.leagues import get_league

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "fbref" / "real"
LEAGUE = get_league("POR-Primeira Liga")
SEASON = 2022
PAGES = ["standard", "passing", "gca", "possession", "defense", "misc"]


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    browser = SeleniumBrowser(
        headless=settings.chrome_headless, binary_location=settings.chrome_binary_path
    )
    fetcher = BrowserFetcher(
        cache=RawCache(settings.cache_dir),
        source="fbref",
        delay=settings.fbref_request_delay_seconds,
        page_fetch=browser.get_html,
    )
    try:
        for stat_type in PAGES:
            url = player_season_stats_url(LEAGUE, SEASON, stat_type, settings.fbref_base_url)
            print(f"fetching {stat_type}: {url}")
            resp = fetcher.fetch(url)
            out = FIXTURE_DIR / f"por_2022_{stat_type}.html"
            out.write_bytes(resp.content)
            print(f"  saved {out} ({len(resp.content)} bytes)")
    finally:
        browser.close()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run the recorder (live, needs Chrome)**

Run (from `backend/`): `uv run python scripts/record_fbref_fixtures.py`
Expected: 6 files under `backend/tests/fixtures/fbref/real/`, each a substantial (>100 KB) HTML file whose content is a real stats page (not a Cloudflare challenge).

**If it fails:** if `BrowserFetcher` raises the Cloudflare RuntimeError, first retry with `chrome_headless=False` (set `CHROME_HEADLESS=false` in `.env` — undetected mode often needs a real headful window). If it still cannot clear Cloudflare after a few honest attempts, STOP: report BLOCKED, attach one saved challenge page (write `browser.get_html(url)` output to a file for diagnosis), and surface that the local browser approach for FBref needs rethinking (e.g. `cloudscraper`, or accepting a headful run). Do NOT proceed to Step 3 with fake fixtures.

- [ ] **Step 3: Sanity-check the recorded fixtures against the recon assumptions**

Run (from `backend/`):
```bash
uv run python -c "from app.ingest.fbref_parse import parse_stat_table; import pathlib; d=pathlib.Path('tests/fixtures/fbref/real'); rows=parse_stat_table(d.joinpath('por_2022_standard.html').read_bytes(),'standard'); print('standard players:', len(rows)); print('sample keys:', sorted(list(rows.values())[0])[:12] if rows else 'NONE')"
```
Expected: a non-zero player count and a key list containing `minutes`, `goals`, `player`. If the standard table parses zero players, the table id or comment handling differs from the recon — fix `fbref_parse.py` (Task 3) and re-verify before writing the golden test. Repeat the spot check for `gca` (expect `sca`,`gca`), `possession` (`progressive_carries`), `misc` (`aerials_won`,`aerials_won_pct`), `passing` (`xa`,`xg_assist`,`assisted_shots`), `defense` (`tackles`,`interceptions`). Any data-stat that is missing on the real page is a recon miss — correct the metric→data-stat mapping in `fbref.py` (Task 4) and note it.

- [ ] **Step 4: Write the golden test** — `backend/tests/ingest/test_fbref_golden.py`:

```python
import pathlib

import pytest

from app.ingest.fbref_parse import parse_stat_table

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "fbref" / "real"

# Which flagged data-stat keys must be present on each recorded page (recon verification).
REQUIRED_KEYS = {
    "standard": {"minutes", "goals", "assists", "position", "squad"},
    "passing": {"xa", "xg_assist", "assisted_shots", "progressive_passes"},
    "gca": {"sca", "gca"},
    "possession": {"progressive_carries"},
    "defense": {"tackles", "interceptions"},
    "misc": {"aerials_won", "aerials_won_pct"},
}


def _fixture(stat_type: str) -> pathlib.Path:
    return FIXTURES / f"por_2022_{stat_type}.html"


@pytest.mark.parametrize("stat_type,keys", REQUIRED_KEYS.items())
def test_recorded_page_parses_and_has_flagged_keys(stat_type, keys) -> None:
    path = _fixture(stat_type)
    if not path.exists():
        pytest.skip(f"real fixture {path.name} not recorded (run scripts/record_fbref_fixtures.py)")
    rows = parse_stat_table(path.read_bytes(), stat_type)
    assert rows, f"{stat_type}: parsed zero players from a real page"
    # At least one player must expose each required key (they're sparse per-row, so union).
    seen = set().union(*(set(cells) for cells in rows.values()))
    missing = keys - seen
    assert not missing, f"{stat_type}: recon-flagged data-stats missing on real page: {missing}"
```

- [ ] **Step 5: Run the golden test**

Run (from `backend/`): `uv run pytest tests/ingest/test_fbref_golden.py -v`
Expected: 6 passed (one per recorded page). If any `missing` assertion fires, the recon's data-stat name for that metric was wrong — fix the mapping in `fbref.py` and, if needed, `test_fbref_adapter.py`, then re-run.

- [ ] **Step 6: Confirm the full suite is green with the fixtures present**

Run: `uv run pytest -q` → Expected: all pass (golden tests now run, not skip).
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 7: Commit**

```bash
git add backend/scripts/record_fbref_fixtures.py backend/tests/fixtures/fbref/real/ backend/tests/ingest/test_fbref_golden.py
git commit -m "test: record real fbref fixtures and add golden parser validation" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## End-of-sub-plan verification

| Check | Command | Expected |
|---|---|---|
| Full suite (fixtures present) | `cd backend && uv run pytest -q` | all pass (incl. 6 golden tests) |
| Suite without fixtures | (delete/rename `tests/fixtures/fbref/real/`, run `uv run pytest -q`) | still green (golden tests skip) |
| Lint | `cd backend && uv run ruff check .` | All checks passed! |
| URL correctness | `uv run pytest tests/ingest/test_fbref_urls.py -q` | pass |
| Adapter merge | `uv run pytest tests/ingest/test_fbref_adapter.py -q` | pass |
| Cloudflare handling | `uv run pytest tests/ingest/test_browser.py -q` | pass |
| Live go/no-go | recorder script produced real fixtures | 6 real HTML pages committed |
| Conventional commits | `git log --oneline` | 6 `feat:`/`test:` commits |

**Known limitations to state at sub-plan-2 close:** parser validated against Primeira Liga 2022-23 only — the 4 non-Big-5 comp ids and per-league table availability for the other 3 small leagues are confirmed at the Stage B gate (Ekstraklasa) later. `FbrefPlayerSeason` carries `xag` + `birth_year` that the sub-plan 1 schema has no column for yet — the loader sub-plan must add an `xag` column (migration) and decide DOB handling. No player filtering (Phase 2/3). The `SeleniumBrowser` wrapper is exercised only by the live task, not unit tests. If Task 6 revealed Cloudflare cannot be bypassed headlessly, that outcome and the chosen mitigation are recorded here.

## Note on scope

This sub-plan delivers FBref reading only. Transfermarkt (sub-plan 3), entity resolution (sub-plan 4), and the orchestration/snapshot/coverage loader that persists `FbrefPlayerSeason` to the DB (sub-plan 5) follow, each with its own spec-aligned plan and review cycle. The loader-facing notes above (xag column, birth_year/DOB, Transfer/Injury idempotency from sub-plan 1) must be folded into the sub-plan 5 plan text.
