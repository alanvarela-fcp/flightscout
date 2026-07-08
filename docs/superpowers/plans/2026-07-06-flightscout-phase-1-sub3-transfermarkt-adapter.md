# FlightScout Phase 1 — Sub-plan 3: Transfermarkt Adapter — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Read Transfermarkt club rosters, player profiles, full market-value histories, and transfer histories for the 9 leagues via a polite HTTP adapter — producing the typed records entity resolution (sub-plan 4) and the loader (sub-plan 5) consume.

**Architecture:** Same winning shape as sub-plan 2: a deterministic parsing core built TDD against synthetic fixtures (no network), composed by a thin `TmAdapter` over the existing hardened `RequestsFetcher` + `RawCache` (TM has no FBref-grade Cloudflare — the sub-plan 2 final review recommends requests-first; browser fallback is a the owner decision, not ours). Parsing logic is modeled on the MIT-licensed `felipeall/transfermarkt-api` selectors (recon: `scratchpad/recon-tm-selectors.md`) but re-implemented row-wise in BeautifulSoup (the reference's parallel-list `zip()` silently misaligns on missing cells — we parse per-row) and with a from-scratch value-conversion layer (the reference returns raw strings; "€40.00m"→int and "30.06.2025"→date conversions do not exist there to borrow). A live validation task records real fixtures and resolves the two recon unknowns (raw `/ceapi/` `mw`/`y` payload shape; TM competition codes for our leagues).

**Tech Stack:** Python 3.11, httpx (via existing `RequestsFetcher`), BeautifulSoup4 + lxml, pytest. Run all backend commands with `uv run …` from `backend/`.

## Global Constraints

- Python 3.11+, full type hints; `ruff` clean (`select = ["E","F","I","UP","B"]`, line-length 100) — run `uv run ruff check .` before every commit.
- Conventional Commits; every commit body ends with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- `make test` must pass **without Docker, Chrome, or network** — Tasks 1–5 are pure Python / synthetic fixtures; Task 6's golden tests skip when real fixtures are absent.
- All scraping isolated behind adapters in `backend/app/ingest/`.
- The loader ingests everything unfiltered — the adapter returns every player found (goalkeepers included); no filtering here.
- Reuse sub-plan 1's `Fetcher` protocol + `RequestsFetcher` + `RawCache` unchanged. TM politeness: `settings.request_min_delay_seconds`/`request_max_delay_seconds` (3–6 s randomized) — already built into `RequestsFetcher`.
- **the owner's standing rule (applies to Task 6):** requests-first; if TM blocks plain httpx (403s/challenges), STOP and report BLOCKED with the saved evidence — no browser fallback, proxies, or header games without his explicit approval. Never fabricate fixtures.
- UTC import style: `from datetime import UTC, datetime` (never `datetime.UTC` on the class).
- Anti-leakage: valuation records carry the date they refer to; retrieval metadata is added by the loader (sub-plan 5), not here.

**Repo:** `<repo>`. Backend root: `backend/`. Reference selectors: the recon doc quotes `felipeall/transfermarkt-api` XPaths verbatim; this plan's BS4 equivalents were derived from them.

## TM reference facts (from recon; sources in scratchpad/recon-tm-selectors.md)

- **URLs** (slug segment `-` is accepted): profile `/-/profil/spieler/{id}`; valuation history JSON `/ceapi/marketValueDevelopment/graph/{id}`; transfer history JSON `/ceapi/transferHistory/list/{id}`; club squad (season-scoped) `/-/kader/verein/{club_id}/saison_id/{year}/plus/1`; competition clubs (season-scoped) `/-/startseite/wettbewerb/{code}/plus/?saison_id={year}`. Domain `https://www.transfermarkt.com`.
- **Competition clubs page:** club anchors in `td.hauptlink.no-border-links a[href]`; club id from href (`/verein/{id}`).
- **Squad page:** rows under `div#yw1` table; per row — player link in `td.hauptlink a[href]` (id from `/spieler/{id}`), name+position inside `td.posrela` (position = second nested row's text), DOB/age combined string in the row's 3rd direct `td` ("Jun 28, 1987 (38)"), nationalities = `img.flaggenrahmen` `title`s in the row, market value in `td.rechts.hauptlink`. Column indices ≥5 shift between current/past-season layouts — height/foot are NOT parsed from squads (they come from profiles).
- **Profile page:** name in `h1.data-header__headline-wrapper`; DOB in `span[itemprop=birthDate]` ("Jun 28, 1987 (38)"); label→value pairs as `<span>Label:</span>` followed by the value span (labels: `Full name:`, `Citizenship:`, `Height:`, `Foot:`, `Contract expires:`-style "Contract expires" header span); main/other position as `<dt>Main position:</dt><dd>…</dd>`; current club anchor in `span.data-header__club a`. Missing name ⇒ not-found page (TM often 200s on missing players).
- **/ceapi/ valuation JSON:** top-level `"list"`; per point keys `datum_mw` (date), `verein` (club name), `mw` (market value — **string-or-number unverified**, possibly a Highcharts `y` numeric sibling exists; parser must handle both), `age`, `wappen` (crest URL, forward-filled). **/ceapi/ transfers JSON:** top-level `"transfers"`, per item `date`, `from.clubName`, `to.clubName`, `fee`, `marketValue`, `season`, `upcoming`.
- **Value strings:** money "€40.00m" / "€850k" / "€1.2bn" / German "3,00 Mio. €" / "-"; dates "Jun 28, 1987" and "30.06.2025" both occur; heights "1,85 m"; non-breaking spaces (`\xa0`) everywhere — strip them.

---

### Task 1: TM value parsers (`tm_values.py`)

**Files:**
- Create: `backend/app/ingest/tm_values.py`
- Test: `backend/tests/ingest/test_tm_values.py`

**Interfaces:**
- Consumes: nothing (pure functions).
- Produces: `parse_money_eur(raw: str | int | float | None) -> int | None`; `parse_tm_date(raw: str | None) -> date | None`; `split_dob_age(raw: str | None) -> tuple[date | None, int | None]`; `parse_height_cm(raw: str | None) -> int | None`. Tasks 3–5 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_tm_values.py`:

```python
from datetime import date

import pytest

from app.ingest.tm_values import parse_height_cm, parse_money_eur, parse_tm_date, split_dob_age


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("€40.00m", 40_000_000),
        ("€40.5m", 40_500_000),
        ("€850k", 850_000),
        ("€1.2bn", 1_200_000_000),
        ("3,00 Mio. €", 3_000_000),
        ("400 Tsd. €", 400_000),
        ("€1,234,567", 1_234_567),
        ("-", None),
        ("?", None),
        ("", None),
        (None, None),
        (15_000_000, 15_000_000),
        (15_000_000.0, 15_000_000),
        ("loan", None),
        ("free transfer", None),
    ],
)
def test_parse_money_eur(raw, expected) -> None:
    assert parse_money_eur(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Jun 28, 1987", date(1987, 6, 28)),
        ("30.06.2025", date(2025, 6, 30)),
        ("2004-12-20", date(2004, 12, 20)),
        ("Jun\xa028, 1987", date(1987, 6, 28)),  # non-breaking space
        ("-", None),
        (None, None),
        ("garbage", None),
    ],
)
def test_parse_tm_date(raw, expected) -> None:
    assert parse_tm_date(raw) == expected


def test_split_dob_age() -> None:
    assert split_dob_age("Jun 28, 1987 (38)") == (date(1987, 6, 28), 38)
    assert split_dob_age("Jun 28, 1987") == (date(1987, 6, 28), None)
    assert split_dob_age("- (21)") == (None, 21)
    assert split_dob_age(None) == (None, None)


@pytest.mark.parametrize(
    "raw,expected",
    [("1,85 m", 185), ("1.85m", 185), ("1,85\xa0m", 185), ("-", None), (None, None), ("m", None)],
)
def test_parse_height_cm(raw, expected) -> None:
    assert parse_height_cm(raw) == expected
```

- [ ] **Step 2: Run to verify it fails**

Run (from `backend/`): `uv run pytest tests/ingest/test_tm_values.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.tm_values'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/tm_values.py`:

```python
"""Convert Transfermarkt display strings (money, dates, heights) into typed values.

The MIT reference wrapper returns TM strings raw; this conversion layer is FlightScout's
own. TM strings carry non-breaking spaces and several coexisting formats per field.
"""

import re
from datetime import date, datetime

_EMPTY_MARKERS = {"-", "?"}
_DATE_FORMATS = ("%b %d, %Y", "%d.%m.%Y", "%Y-%m-%d")
_DOB_AGE = re.compile(r"^(?P<dob>.+?)\s*\((?P<age>\d{1,2})\)\s*$")
_HEIGHT = re.compile(r"^(?P<meters>\d)[,.](?P<cm>\d{2})m?$")


def _clean(text: str | None) -> str | None:
    if text is None:
        return None
    cleaned = text.replace("\xa0", " ").strip()
    return cleaned or None


def parse_money_eur(raw: str | int | float | None) -> int | None:
    """'€40.00m' / '€850k' / '€1.2bn' / '3,00 Mio. €' / '-' / 40000000 -> int euros or None."""
    if raw is None:
        return None
    if isinstance(raw, int | float):
        return int(raw)
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    text = text.lower().replace("€", "").strip()
    text = text.replace("mio.", "m").replace("tsd.", "k").replace("mrd.", "bn")
    multiplier = 1
    for suffix, mult in (("bn", 1_000_000_000), ("m", 1_000_000), ("k", 1_000)):
        if text.endswith(suffix):
            multiplier = mult
            text = text[: -len(suffix)]
            break
    text = text.strip().replace(",", ".")
    if multiplier == 1 and text.count(".") > 1:
        text = text.replace(".", "")  # plain thousands separators: '1.234.567'
    try:
        return int(round(float(text) * multiplier))
    except ValueError:
        return None  # 'loan', 'free transfer', etc.


def parse_tm_date(raw: str | None) -> date | None:
    """'Jun 28, 1987' / '30.06.2025' / '2004-12-20' / '-' -> date or None."""
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def split_dob_age(raw: str | None) -> tuple[date | None, int | None]:
    """'Jun 28, 1987 (38)' -> (date, 38); tolerates missing age or missing dob."""
    text = _clean(raw)
    if not text:
        return None, None
    match = _DOB_AGE.match(text)
    if match:
        return parse_tm_date(match.group("dob")), int(match.group("age"))
    return parse_tm_date(text), None


def parse_height_cm(raw: str | None) -> int | None:
    """'1,85 m' / '1.85m' -> 185."""
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    match = _HEIGHT.match(text.replace(" ", ""))
    if match is None:
        return None
    return int(match.group("meters")) * 100 + int(match.group("cm"))
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_tm_values.py -q`
Expected: all pass (≈30 parametrized cases).

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/tm_values.py backend/tests/ingest/test_tm_values.py
git commit -m "feat: add transfermarkt value parsers" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: TM URL builders (`tm_urls.py`)

**Files:**
- Create: `backend/app/ingest/tm_urls.py`
- Test: `backend/tests/ingest/test_tm_urls.py`

**Interfaces:**
- Consumes: `League` (has `tm_competition_code: str | None`).
- Produces: `TM_BASE = "https://www.transfermarkt.com"`; `competition_clubs_url(league, season_start_year, base_url=TM_BASE) -> str` (ValueError if `tm_competition_code` is None); `club_squad_url(tm_club_id, season_start_year, base_url=TM_BASE) -> str`; `player_profile_url(tm_player_id, base_url=TM_BASE) -> str`; `market_value_history_url(tm_player_id, base_url=TM_BASE) -> str`; `transfer_history_url(tm_player_id, base_url=TM_BASE) -> str`. Tasks 5–6 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_tm_urls.py`:

```python
import pytest

from app.ingest.leagues import get_league
from app.ingest.tm_urls import (
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)


def test_competition_clubs_url_is_season_scoped_query_param() -> None:
    url = competition_clubs_url(get_league("POR-Primeira Liga"), 2022)
    assert url == "https://www.transfermarkt.com/-/startseite/wettbewerb/PO1/plus/?saison_id=2022"


def test_club_squad_url_is_season_scoped_path_segment() -> None:
    assert club_squad_url(294, 2022) == (
        "https://www.transfermarkt.com/-/kader/verein/294/saison_id/2022/plus/1"
    )


def test_player_urls() -> None:
    assert player_profile_url(28003) == "https://www.transfermarkt.com/-/profil/spieler/28003"
    assert market_value_history_url(28003) == (
        "https://www.transfermarkt.com/ceapi/marketValueDevelopment/graph/28003"
    )
    assert transfer_history_url(28003) == (
        "https://www.transfermarkt.com/ceapi/transferHistory/list/28003"
    )


def test_base_url_override() -> None:
    assert player_profile_url(1, base_url="https://x.test") == "https://x.test/-/profil/spieler/1"


def test_missing_competition_code_raises() -> None:
    import dataclasses

    league = dataclasses.replace(get_league("POR-Primeira Liga"), tm_competition_code=None)
    with pytest.raises(ValueError):
        competition_clubs_url(league, 2022)
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_tm_urls.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.tm_urls'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/tm_urls.py`:

```python
"""Build Transfermarkt URLs. The '-' path segment is TM's accepted slug placeholder."""

from app.ingest.leagues import League

TM_BASE = "https://www.transfermarkt.com"


def competition_clubs_url(
    league: League, season_start_year: int, base_url: str = TM_BASE
) -> str:
    if not league.tm_competition_code:
        raise ValueError(f"League {league.code} has no tm_competition_code")
    return (
        f"{base_url}/-/startseite/wettbewerb/{league.tm_competition_code}"
        f"/plus/?saison_id={season_start_year}"
    )


def club_squad_url(tm_club_id: int, season_start_year: int, base_url: str = TM_BASE) -> str:
    return f"{base_url}/-/kader/verein/{tm_club_id}/saison_id/{season_start_year}/plus/1"


def player_profile_url(tm_player_id: int, base_url: str = TM_BASE) -> str:
    return f"{base_url}/-/profil/spieler/{tm_player_id}"


def market_value_history_url(tm_player_id: int, base_url: str = TM_BASE) -> str:
    return f"{base_url}/ceapi/marketValueDevelopment/graph/{tm_player_id}"


def transfer_history_url(tm_player_id: int, base_url: str = TM_BASE) -> str:
    return f"{base_url}/ceapi/transferHistory/list/{tm_player_id}"
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_tm_urls.py -q`
Expected: 5 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/tm_urls.py backend/tests/ingest/test_tm_urls.py
git commit -m "feat: add transfermarkt url builders" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: TM HTML parsers (`tm_parse.py`)

**Files:**
- Create: `backend/app/ingest/tm_parse.py`
- Test: `backend/tests/ingest/test_tm_parse.py`

**Interfaces:**
- Consumes: `split_dob_age`, `parse_money_eur`, `parse_height_cm`, `parse_tm_date` (Task 1).
- Produces: `extract_tm_id(href: str | None) -> int | None`; dataclasses `TmClubRef(tm_club_id: int, name: str)`, `TmSquadPlayer(tm_player_id, name, position_raw, date_of_birth, age, nationalities, market_value_eur)`, `TmPlayerProfile(tm_player_id, name, full_name, date_of_birth, age, citizenship, height_cm, foot, position_main, position_other, current_club_tm_id, current_club_name, contract_expires)`; `parse_competition_clubs(html) -> list[TmClubRef]`; `parse_club_squad(html) -> list[TmSquadPlayer]`; `parse_player_profile(html, tm_player_id) -> TmPlayerProfile | None` (None ⇒ not-found page). Tasks 5–6 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_tm_parse.py`:

```python
from datetime import date

from app.ingest.tm_parse import (
    extract_tm_id,
    parse_club_squad,
    parse_competition_clubs,
    parse_player_profile,
)

COMPETITION = """
<html><body><table><tbody>
<tr><td class="hauptlink no-border-links">
<a href="/benfica-lissabon/startseite/verein/294/saison_id/2022">Benfica</a></td></tr>
<tr><td class="hauptlink no-border-links">
<a href="/fc-porto/startseite/verein/720/saison_id/2022">FC Porto</a></td></tr>
</tbody></table></body></html>
"""

SQUAD = """
<html><body><div id="yw1"><table class="items"><tbody>
<tr class="odd">
  <td class="zentriert">10</td>
  <td class="posrela"><table class="inline-table"><tr>
      <td class="hauptlink"><a href="/joao-doe/profil/spieler/111222">João Doe</a></td>
    </tr><tr><td>Attacking Midfield</td></tr></table></td>
  <td class="zentriert">Jun 28, 2002 (21)</td>
  <td class="zentriert"><img class="flaggenrahmen" title="Portugal"/>
      <img class="flaggenrahmen" title="Brazil"/></td>
  <td class="rechts hauptlink"><a href="#">€12.00m</a></td>
</tr>
<tr class="even">
  <td class="zentriert">7</td>
  <td class="posrela"><table class="inline-table"><tr>
      <td class="hauptlink"><a href="/luis-roe/profil/spieler/333444">Luís Roe</a></td>
    </tr><tr><td>Centre-Back</td></tr></table></td>
  <td class="zentriert">-</td>
  <td class="zentriert"><img class="flaggenrahmen" title="Portugal"/></td>
  <td class="rechts hauptlink">-</td>
</tr>
</tbody></table></div></body></html>
"""

PROFILE = """
<html><body>
<h1 class="data-header__headline-wrapper"><span>#10</span> João Doe</h1>
<span class="data-header__club"><a href="/benfica/startseite/verein/294">Benfica</a></span>
<span>Contract expires</span><span>Jun 30, 2027</span>
<span itemprop="birthDate">Jun 28, 2002 (21)</span>
<span>Full name:</span><span>João Doe da Silva</span>
<span>Citizenship:</span><span>Portugal\xa0Brazil</span>
<span>Height:</span><span>1,80\xa0m</span>
<span>Foot:</span><span>left</span>
<dl><dt>Main position:</dt><dd>Attacking Midfield</dd>
<dt>Other position:</dt><dd>Central Midfield</dd><dd>Second Striker</dd></dl>
</body></html>
"""

NOT_FOUND = "<html><body><div>Page not found</div></body></html>"


def test_extract_tm_id() -> None:
    assert extract_tm_id("/benfica/startseite/verein/294/saison_id/2022") == 294
    assert extract_tm_id("/joao-doe/profil/spieler/111222") == 111222
    assert extract_tm_id("/x/other/thing/99") is None
    assert extract_tm_id(None) is None


def test_parse_competition_clubs() -> None:
    clubs = parse_competition_clubs(COMPETITION)
    assert [(c.tm_club_id, c.name) for c in clubs] == [(294, "Benfica"), (720, "FC Porto")]


def test_parse_club_squad_full_row() -> None:
    players = parse_club_squad(SQUAD)
    assert len(players) == 2
    joao = players[0]
    assert joao.tm_player_id == 111222
    assert joao.name == "João Doe"
    assert joao.position_raw == "Attacking Midfield"
    assert joao.date_of_birth == date(2002, 6, 28)
    assert joao.age == 21
    assert joao.nationalities == ["Portugal", "Brazil"]
    assert joao.market_value_eur == 12_000_000


def test_parse_club_squad_tolerates_missing_values() -> None:
    luis = parse_club_squad(SQUAD)[1]
    assert luis.tm_player_id == 333444
    assert luis.date_of_birth is None
    assert luis.age is None
    assert luis.market_value_eur is None
    assert luis.nationalities == ["Portugal"]


def test_parse_player_profile() -> None:
    profile = parse_player_profile(PROFILE, 111222)
    assert profile is not None
    assert profile.tm_player_id == 111222
    assert profile.name == "João Doe"  # shirt-number span excluded
    assert profile.full_name == "João Doe da Silva"
    assert profile.date_of_birth == date(2002, 6, 28)
    assert profile.age == 21
    assert profile.citizenship == ["Portugal", "Brazil"]
    assert profile.height_cm == 180
    assert profile.foot == "left"
    assert profile.position_main == "Attacking Midfield"
    assert profile.position_other == ["Central Midfield", "Second Striker"]
    assert profile.current_club_tm_id == 294
    assert profile.current_club_name == "Benfica"
    assert profile.contract_expires == date(2027, 6, 30)


def test_parse_player_profile_not_found_returns_none() -> None:
    assert parse_player_profile(NOT_FOUND, 999) is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_tm_parse.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.tm_parse'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/tm_parse.py`:

```python
"""Parse Transfermarkt HTML pages (competition clubs, club squads, player profiles).

Selectors modeled on the MIT-licensed felipeall/transfermarkt-api XPaths, re-implemented
row-wise in BeautifulSoup: the reference zips parallel column lists, which silently
misaligns when a cell is missing — per-row parsing cannot misalign. Column-position
selectors are avoided except the squad DOB cell (3rd direct td), which is stable across
TM's current/past-season layouts.
"""

import re
from dataclasses import dataclass, field
from datetime import date

from bs4 import BeautifulSoup, Tag

from app.ingest.tm_values import parse_height_cm, parse_money_eur, parse_tm_date, split_dob_age

_TM_ID = re.compile(r"/(?:spieler|verein)/(?P<id>\d+)")


def extract_tm_id(href: str | None) -> int | None:
    if not href:
        return None
    match = _TM_ID.search(href)
    return int(match.group("id")) if match else None


@dataclass(frozen=True, slots=True)
class TmClubRef:
    tm_club_id: int
    name: str


@dataclass(slots=True)
class TmSquadPlayer:
    tm_player_id: int
    name: str
    position_raw: str | None = None
    date_of_birth: date | None = None
    age: int | None = None
    nationalities: list[str] = field(default_factory=list)
    market_value_eur: int | None = None


@dataclass(slots=True)
class TmPlayerProfile:
    tm_player_id: int
    name: str
    full_name: str | None = None
    date_of_birth: date | None = None
    age: int | None = None
    citizenship: list[str] = field(default_factory=list)
    height_cm: int | None = None
    foot: str | None = None
    position_main: str | None = None
    position_other: list[str] = field(default_factory=list)
    current_club_tm_id: int | None = None
    current_club_name: str | None = None
    contract_expires: date | None = None


def _soup(html: str | bytes) -> BeautifulSoup:
    if isinstance(html, bytes):
        html = html.decode("utf-8", errors="replace")
    return BeautifulSoup(html, "lxml")


def parse_competition_clubs(html: str | bytes) -> list[TmClubRef]:
    soup = _soup(html)
    clubs: list[TmClubRef] = []
    seen: set[int] = set()
    for td in soup.find_all("td", class_="no-border-links"):
        if "hauptlink" not in (td.get("class") or []):
            continue
        anchor = td.find("a", href=True)
        if anchor is None:
            continue
        club_id = extract_tm_id(anchor["href"])
        name = anchor.get_text(strip=True)
        if club_id is None or not name or club_id in seen:
            continue
        seen.add(club_id)
        clubs.append(TmClubRef(tm_club_id=club_id, name=name))
    return clubs


def _squad_row_player(row: Tag) -> TmSquadPlayer | None:
    posrela = row.find("td", class_="posrela")
    if posrela is None:
        return None
    link = posrela.find("td", class_="hauptlink")
    anchor = link.find("a", href=True) if link else None
    if anchor is None:
        return None
    tm_player_id = extract_tm_id(anchor["href"])
    if tm_player_id is None:
        return None
    name = anchor.get_text(strip=True)

    position_raw: str | None = None
    inline_rows = posrela.find_all("tr")
    if len(inline_rows) >= 2:
        position_raw = inline_rows[1].get_text(strip=True) or None

    dob: date | None = None
    age: int | None = None
    direct_tds = row.find_all("td", recursive=False)
    if len(direct_tds) >= 3:
        dob, age = split_dob_age(direct_tds[2].get_text(strip=True))

    nationalities = [
        str(img["title"]).strip()
        for img in row.find_all("img", class_="flaggenrahmen")
        if img.get("title")
    ]

    market_value_eur: int | None = None
    value_td = row.find("td", class_="rechts")
    if value_td is not None and "hauptlink" in (value_td.get("class") or []):
        market_value_eur = parse_money_eur(value_td.get_text(strip=True))

    return TmSquadPlayer(
        tm_player_id=tm_player_id,
        name=name,
        position_raw=position_raw,
        date_of_birth=dob,
        age=age,
        nationalities=nationalities,
        market_value_eur=market_value_eur,
    )


def parse_club_squad(html: str | bytes) -> list[TmSquadPlayer]:
    soup = _soup(html)
    container = soup.find("div", id="yw1")
    if container is None:
        return []
    table = container.find("table")
    body = table.find("tbody") if table else None
    if body is None:
        return []
    players: list[TmSquadPlayer] = []
    for row in body.find_all("tr", recursive=False):
        player = _squad_row_player(row)
        if player is not None:
            players.append(player)
    return players


def _label_value(soup: BeautifulSoup, label: str) -> str | None:
    node = soup.find("span", string=re.compile(rf"^\s*{re.escape(label)}\s*$"))
    if node is None:
        return None
    value = node.find_next("span")
    return value.get_text(" ", strip=True) if value else None


def parse_player_profile(html: str | bytes, tm_player_id: int) -> TmPlayerProfile | None:
    soup = _soup(html)
    headline = soup.find("h1", class_="data-header__headline-wrapper")
    if headline is None:
        return None  # TM often serves 200 for missing players; absent name == not found
    name_parts = [
        text.strip()
        for text in headline.find_all(string=True)
        if text.strip() and not (text.parent.name == "span" and text.strip().startswith("#"))
    ]
    name = " ".join(name_parts).strip()
    if not name:
        return None

    dob_node = soup.find("span", attrs={"itemprop": "birthDate"})
    dob, age = split_dob_age(dob_node.get_text(strip=True) if dob_node else None)

    citizenship_raw = _label_value(soup, "Citizenship:")
    citizenship = (
        [part.strip() for part in re.split(r"\s{2,}|\xa0", citizenship_raw) if part.strip()]
        if citizenship_raw
        else []
    )

    position_main: str | None = None
    position_other: list[str] = []
    main_dt = soup.find("dt", string=re.compile(r"Main position:"))
    if main_dt is not None:
        dd = main_dt.find_next("dd")
        position_main = dd.get_text(strip=True) if dd else None
    other_dt = soup.find("dt", string=re.compile(r"Other position:"))
    if other_dt is not None:
        for dd in other_dt.find_next_siblings("dd"):
            text = dd.get_text(strip=True)
            if text:
                position_other.append(text)

    club_span = soup.find("span", class_="data-header__club")
    club_anchor = club_span.find("a", href=True) if club_span else None
    contract_raw = _label_value(soup, "Contract expires")

    return TmPlayerProfile(
        tm_player_id=tm_player_id,
        name=name,
        full_name=_label_value(soup, "Full name:"),
        date_of_birth=dob,
        age=age,
        citizenship=citizenship,
        height_cm=parse_height_cm(_label_value(soup, "Height:")),
        foot=_label_value(soup, "Foot:"),
        position_main=position_main,
        position_other=position_other,
        current_club_tm_id=extract_tm_id(club_anchor["href"]) if club_anchor else None,
        current_club_name=club_anchor.get_text(strip=True) if club_anchor else None,
        contract_expires=parse_tm_date(contract_raw),
    )
```

Note on the citizenship split: the profile fixture joins the two countries with `\xa0`; live TM sometimes renders them as separate spans or comma-separated — the live task (Task 6) validates and adjusts the split if needed.

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_tm_parse.py -q`
Expected: 6 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/tm_parse.py backend/tests/ingest/test_tm_parse.py
git commit -m "feat: add transfermarkt html parsers" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: /ceapi/ JSON parsers (`tm_json.py`)

**Files:**
- Create: `backend/app/ingest/tm_json.py`
- Test: `backend/tests/ingest/test_tm_json.py`

**Interfaces:**
- Consumes: `parse_money_eur`, `parse_tm_date` (Task 1).
- Produces: dataclasses `TmValuation(valuation_date: date, value_eur: int, club_name: str | None)` and `TmTransfer(transfer_date: date | None, from_club: str | None, to_club: str | None, fee_raw: str | None, fee_eur: int | None, is_loan: bool, season: str | None, upcoming: bool)`; `parse_market_value_history(payload: bytes | str) -> list[TmValuation]` (defensive: value from numeric `y` if present, else parsed `mw`; points with unparseable date or value are skipped); `parse_transfer_history(payload: bytes | str) -> list[TmTransfer]`. Tasks 5–6 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_tm_json.py`:

```python
import json
from datetime import date

from app.ingest.tm_json import TmTransfer, TmValuation, parse_market_value_history, parse_transfer_history

MV_STRING_STYLE = json.dumps(
    {
        "list": [
            {"datum_mw": "Dec 20, 2004", "mw": "€3.00m", "verein": "FC Barcelona B", "age": 17},
            {"datum_mw": "Feb 6, 2026", "mw": "€15.00m", "verein": "Inter Miami CF", "age": 38},
            {"datum_mw": "-", "mw": "€1.00m", "verein": "X"},  # unparseable date -> skipped
            {"datum_mw": "Jan 1, 2010", "mw": "-", "verein": "Y"},  # unparseable value -> skipped
        ]
    }
)

MV_NUMERIC_Y_STYLE = json.dumps(
    {"list": [{"datum_mw": "2004-12-20", "y": 3000000, "mw": "€3.00m", "verein": "Barça B"}]}
)

TRANSFERS = json.dumps(
    {
        "transfers": [
            {
                "date": "Jul 1, 2023",
                "from": {"clubName": "Benfica"},
                "to": {"clubName": "FC Porto"},
                "fee": "€12.50m",
                "season": "23/24",
                "upcoming": False,
            },
            {
                "date": "Jan 15, 2022",
                "from": {"clubName": "Benfica B"},
                "to": {"clubName": "Rio Ave"},
                "fee": "End of loan",
                "season": "21/22",
                "upcoming": False,
            },
        ]
    }
)


def test_parse_market_value_history_string_style() -> None:
    points = parse_market_value_history(MV_STRING_STYLE)
    assert points == [
        TmValuation(date(2004, 12, 20), 3_000_000, "FC Barcelona B"),
        TmValuation(date(2026, 2, 6), 15_000_000, "Inter Miami CF"),
    ]


def test_parse_market_value_history_prefers_numeric_y() -> None:
    points = parse_market_value_history(MV_NUMERIC_Y_STYLE)
    assert points == [TmValuation(date(2004, 12, 20), 3_000_000, "Barça B")]


def test_parse_market_value_history_empty_or_missing_list() -> None:
    assert parse_market_value_history(json.dumps({})) == []
    assert parse_market_value_history(json.dumps({"list": []})) == []


def test_parse_transfer_history() -> None:
    transfers = parse_transfer_history(TRANSFERS)
    assert transfers[0] == TmTransfer(
        transfer_date=date(2023, 7, 1),
        from_club="Benfica",
        to_club="FC Porto",
        fee_raw="€12.50m",
        fee_eur=12_500_000,
        is_loan=False,
        season="23/24",
        upcoming=False,
    )
    assert transfers[1].is_loan is True
    assert transfers[1].fee_eur is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_tm_json.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.tm_json'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/tm_json.py`:

```python
"""Parse Transfermarkt /ceapi/ JSON payloads (market-value history, transfer history).

The raw `mw` value's type (formatted string vs number) is unverified upstream; we accept
a numeric `y` sibling when present and fall back to parsing `mw` defensively.
"""

import json
from dataclasses import dataclass
from datetime import date

from app.ingest.tm_values import parse_money_eur, parse_tm_date


@dataclass(frozen=True, slots=True)
class TmValuation:
    valuation_date: date
    value_eur: int
    club_name: str | None


@dataclass(frozen=True, slots=True)
class TmTransfer:
    transfer_date: date | None
    from_club: str | None
    to_club: str | None
    fee_raw: str | None
    fee_eur: int | None
    is_loan: bool
    season: str | None
    upcoming: bool


def _loads(payload: bytes | str) -> dict:
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="replace")
    data = json.loads(payload)
    return data if isinstance(data, dict) else {}


def parse_market_value_history(payload: bytes | str) -> list[TmValuation]:
    points: list[TmValuation] = []
    for entry in _loads(payload).get("list") or []:
        valuation_date = parse_tm_date(entry.get("datum_mw"))
        raw_value = entry.get("y")
        value_eur = (
            parse_money_eur(raw_value)
            if isinstance(raw_value, int | float)
            else parse_money_eur(entry.get("mw"))
        )
        if valuation_date is None or value_eur is None:
            continue  # skip unusable points rather than store corrupt facts
        club = entry.get("verein")
        points.append(
            TmValuation(
                valuation_date=valuation_date,
                value_eur=value_eur,
                club_name=str(club) if club else None,
            )
        )
    return points


def parse_transfer_history(payload: bytes | str) -> list[TmTransfer]:
    transfers: list[TmTransfer] = []
    for entry in _loads(payload).get("transfers") or []:
        fee_raw = entry.get("fee")
        fee_text = str(fee_raw) if fee_raw is not None else None
        from_club = (entry.get("from") or {}).get("clubName")
        to_club = (entry.get("to") or {}).get("clubName")
        transfers.append(
            TmTransfer(
                transfer_date=parse_tm_date(entry.get("date")),
                from_club=str(from_club) if from_club else None,
                to_club=str(to_club) if to_club else None,
                fee_raw=fee_text,
                fee_eur=parse_money_eur(fee_text),
                is_loan="loan" in fee_text.lower() if fee_text else False,
                season=entry.get("season"),
                upcoming=bool(entry.get("upcoming")),
            )
        )
    return transfers
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_tm_json.py -q`
Expected: 4 passed.

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/tm_json.py backend/tests/ingest/test_tm_json.py
git commit -m "feat: add transfermarkt ceapi json parsers" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: TmAdapter (`transfermarkt.py`)

**Files:**
- Create: `backend/app/ingest/transfermarkt.py`
- Test: `backend/tests/ingest/test_tm_adapter.py`

**Interfaces:**
- Consumes: `Fetcher` protocol (sub-plan 1), URL builders (Task 2), parsers (Tasks 3–4).
- Produces: `class TmAdapter(fetcher: Fetcher, base_url: str = TM_BASE)` with `clubs(league, season_start_year) -> list[TmClubRef]`, `squad(tm_club_id, season_start_year) -> list[TmSquadPlayer]`, `profile(tm_player_id) -> TmPlayerProfile | None`, `valuations(tm_player_id) -> list[TmValuation]`, `transfers(tm_player_id) -> list[TmTransfer]`. Sub-plans 4–5 consume these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_tm_adapter.py`:

```python
from app.ingest.cache import CachedResponse
from app.ingest.leagues import get_league
from app.ingest.tm_urls import (
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)
from app.ingest.transfermarkt import TmAdapter
from tests.ingest.test_tm_json import MV_STRING_STYLE, TRANSFERS
from tests.ingest.test_tm_parse import COMPETITION, NOT_FOUND, PROFILE, SQUAD

LEAGUE = get_league("POR-Primeira Liga")


class _FakeFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self._pages = {
            competition_clubs_url(LEAGUE, 2022): COMPETITION,
            club_squad_url(294, 2022): SQUAD,
            player_profile_url(111222): PROFILE,
            player_profile_url(999): NOT_FOUND,
            market_value_history_url(111222): MV_STRING_STYLE,
            transfer_history_url(111222): TRANSFERS,
        }

    def fetch(self, url: str) -> CachedResponse:
        self.calls.append(url)
        return CachedResponse(
            content=self._pages[url].encode("utf-8"),
            url=url,
            fetched_at="2026-07-06T00:00:00Z",
            status=200,
            source="transfermarkt",
        )


def test_clubs_squad_profile_roundtrip() -> None:
    adapter = TmAdapter(_FakeFetcher())
    clubs = adapter.clubs(LEAGUE, 2022)
    assert [c.tm_club_id for c in clubs] == [294, 720]
    squad = adapter.squad(294, 2022)
    assert [p.tm_player_id for p in squad] == [111222, 333444]
    profile = adapter.profile(111222)
    assert profile is not None and profile.full_name == "João Doe da Silva"


def test_profile_not_found_returns_none() -> None:
    assert TmAdapter(_FakeFetcher()).profile(999) is None


def test_valuations_and_transfers() -> None:
    adapter = TmAdapter(_FakeFetcher())
    points = adapter.valuations(111222)
    assert len(points) == 2 and points[0].value_eur == 3_000_000
    transfers = adapter.transfers(111222)
    assert len(transfers) == 2 and transfers[0].fee_eur == 12_500_000


def test_adapter_fetches_each_url_once_per_call() -> None:
    fetcher = _FakeFetcher()
    TmAdapter(fetcher).clubs(LEAGUE, 2022)
    assert fetcher.calls == [competition_clubs_url(LEAGUE, 2022)]
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_tm_adapter.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.transfermarkt'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/transfermarkt.py`:

```python
"""Transfermarkt adapter: fetch + parse rosters, profiles, valuations, transfers.

Transport-agnostic (Fetcher protocol); production wiring uses RequestsFetcher with
TM politeness (3-6s). Valuation history arrives complete in ONE call per player —
fetch it once per player, never per season.
"""

from app.ingest.fetchers import Fetcher
from app.ingest.leagues import League
from app.ingest.tm_json import (
    TmTransfer,
    TmValuation,
    parse_market_value_history,
    parse_transfer_history,
)
from app.ingest.tm_parse import (
    TmClubRef,
    TmPlayerProfile,
    TmSquadPlayer,
    parse_club_squad,
    parse_competition_clubs,
    parse_player_profile,
)
from app.ingest.tm_urls import (
    TM_BASE,
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)


class TmAdapter:
    def __init__(self, fetcher: Fetcher, base_url: str = TM_BASE) -> None:
        self._fetcher = fetcher
        self._base_url = base_url

    def clubs(self, league: League, season_start_year: int) -> list[TmClubRef]:
        url = competition_clubs_url(league, season_start_year, self._base_url)
        return parse_competition_clubs(self._fetcher.fetch(url).content)

    def squad(self, tm_club_id: int, season_start_year: int) -> list[TmSquadPlayer]:
        url = club_squad_url(tm_club_id, season_start_year, self._base_url)
        return parse_club_squad(self._fetcher.fetch(url).content)

    def profile(self, tm_player_id: int) -> TmPlayerProfile | None:
        url = player_profile_url(tm_player_id, self._base_url)
        return parse_player_profile(self._fetcher.fetch(url).content, tm_player_id)

    def valuations(self, tm_player_id: int) -> list[TmValuation]:
        url = market_value_history_url(tm_player_id, self._base_url)
        return parse_market_value_history(self._fetcher.fetch(url).content)

    def transfers(self, tm_player_id: int) -> list[TmTransfer]:
        url = transfer_history_url(tm_player_id, self._base_url)
        return parse_transfer_history(self._fetcher.fetch(url).content)
```

- [ ] **Step 4: Run to verify it passes, then the whole suite**

Run: `uv run pytest tests/ingest/test_tm_adapter.py -q` → Expected: 4 passed.
Run: `uv run pytest -q` → Expected: full suite green (~110 tests incl. golden).
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 5: Commit**

```bash
git add backend/app/ingest/transfermarkt.py backend/tests/ingest/test_tm_adapter.py
git commit -m "feat: add transfermarkt adapter" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Live TM validation — record real fixtures + golden test (needs network)

The go/no-go on plain-requests TM scraping, and the resolver for the two recon unknowns (raw `mw`/`y` types; the PO1 competition code). **the owner's rule:** `RequestsFetcher` only; if TM blocks (the fetcher raises on 403/429-exhaustion), STOP, save the evidence, report BLOCKED — no browser fallback, no header/proxy experiments, no fixture fabrication. ~8 polite requests total (≈45 s).

**Files:**
- Create: `backend/scripts/record_tm_fixtures.py`
- Create: `backend/tests/fixtures/transfermarkt/real/` (committed)
- Create: `backend/tests/ingest/test_tm_golden.py`

**Interfaces:**
- Consumes: everything above + `RequestsFetcher`/`RawCache`/`settings` (sub-plan 1).
- Produces: committed real fixtures + golden tests converting recon-grade assumptions into verified facts.

- [ ] **Step 1: Write the recorder** — `backend/scripts/record_tm_fixtures.py`:

```python
"""Record real Transfermarkt pages/JSON for Primeira Liga 2022-23 into test fixtures.

One-time/dev use; network required; ~8 polite requests. The player ids recorded are
DISCOVERED from the live squad page (first + last outfield entries), not hardcoded.
Run: uv run python -m scripts.record_tm_fixtures
"""

from pathlib import Path

from app.config import settings
from app.ingest.cache import RawCache
from app.ingest.fetchers import RequestsFetcher
from app.ingest.leagues import get_league
from app.ingest.tm_parse import parse_club_squad, parse_competition_clubs
from app.ingest.tm_urls import (
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "transfermarkt" / "real"
LEAGUE = get_league("POR-Primeira Liga")
SEASON = 2022


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    fetcher = RequestsFetcher(
        cache=RawCache(settings.cache_dir),
        source="transfermarkt",
        user_agent=settings.scraper_user_agent,
        min_delay=settings.request_min_delay_seconds,
        max_delay=settings.request_max_delay_seconds,
    )

    comp = fetcher.fetch(competition_clubs_url(LEAGUE, SEASON))
    (FIXTURE_DIR / "por_2022_competition.html").write_bytes(comp.content)
    clubs = parse_competition_clubs(comp.content)
    print(f"competition page: {len(clubs)} clubs; first={clubs[0] if clubs else None}")
    assert clubs, "no clubs parsed from live competition page - inspect before continuing"

    squad_resp = fetcher.fetch(club_squad_url(clubs[0].tm_club_id, SEASON))
    (FIXTURE_DIR / "club_2022_squad.html").write_bytes(squad_resp.content)
    squad = parse_club_squad(squad_resp.content)
    print(f"squad page ({clubs[0].name}): {len(squad)} players")
    assert squad, "no players parsed from live squad page - inspect before continuing"

    for tag, player in (("p1", squad[0]), ("p2", squad[-1])):
        print(f"recording {tag}: {player.name} ({player.tm_player_id})")
        profile = fetcher.fetch(player_profile_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_profile.html").write_bytes(profile.content)
        mv = fetcher.fetch(market_value_history_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_market_value.json").write_bytes(mv.content)
        tr = fetcher.fetch(transfer_history_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_transfers.json").write_bytes(tr.content)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run the recorder (live)**

Run (from `backend/`): `uv run python -m scripts.record_tm_fixtures`
Expected: 8 files in `backend/tests/fixtures/transfermarkt/real/` (2 HTML pages, 2 profile HTML, 4 JSON), club count ≈18, squad count ≈25-35. **If the fetcher raises `RuntimeError` (non-success/exhausted retries):** STOP — save nothing fake, write the raised error + the failing URL to the report, and mark the task BLOCKED for the owner's decision. **If pages fetch but parse to 0 clubs/players:** the PO1 code or selectors are wrong — inspect the saved HTML (is it a redirect page? a different competition?), fix `leagues.py`/`tm_parse.py` accordingly, document the correction, and re-run (cache makes re-runs cheap; delete the specific cached entry if the cached page itself is the wrong one).

- [ ] **Step 3: Resolve the `mw`/`y` unknown**

Run (from `backend/`):
```bash
uv run python -c "import json,pathlib; d=json.loads(pathlib.Path('tests/fixtures/transfermarkt/real/p1_market_value.json').read_text(encoding='utf-8')); pts=d.get('list') or []; print('points:', len(pts)); print('keys:', sorted(pts[0]) if pts else None); print('sample:', pts[0] if pts else None)"
```
Record in the report: the exact per-point keys and the TYPE of `mw` (and whether `y` exists). If the shape differs from what `parse_market_value_history` handles (e.g. value only in a differently-named key), fix `tm_json.py` + its synthetic tests to match reality, documenting the change.

- [ ] **Step 4: Write the golden test** — `backend/tests/ingest/test_tm_golden.py`:

```python
"""Golden tests against real recorded TM pages. Skip when fixtures are absent."""

import pathlib

import pytest

from app.ingest.tm_json import parse_market_value_history, parse_transfer_history
from app.ingest.tm_parse import parse_club_squad, parse_competition_clubs, parse_player_profile

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "transfermarkt" / "real"


def _read(name: str) -> bytes:
    path = FIXTURES / name
    if not path.exists():
        pytest.skip(f"real TM fixture {name} not recorded (run scripts.record_tm_fixtures)")
    return path.read_bytes()


def test_competition_page_parses_full_league() -> None:
    clubs = parse_competition_clubs(_read("por_2022_competition.html"))
    assert len(clubs) == 18  # Primeira Liga 2022-23 had 18 clubs
    assert all(c.tm_club_id > 0 and c.name for c in clubs)


def test_squad_page_parses_players_with_identities() -> None:
    squad = parse_club_squad(_read("club_2022_squad.html"))
    assert len(squad) >= 20
    with_dob = [p for p in squad if p.date_of_birth is not None]
    assert len(with_dob) >= len(squad) - 2  # DOB is the key ER field; near-universal
    assert all(p.tm_player_id > 0 and p.name for p in squad)


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_profile_parses_identity_fields(tag: str) -> None:
    profile = parse_player_profile(_read(f"{tag}_profile.html"), 0)
    assert profile is not None
    assert profile.name
    assert profile.date_of_birth is not None
    assert profile.citizenship  # at least one nationality
    assert profile.position_main


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_market_value_history_parses_points(tag: str) -> None:
    points = parse_market_value_history(_read(f"{tag}_market_value.json"))
    assert points, "a Primeira Liga first-team player should have valuation history"
    assert all(p.value_eur > 0 for p in points)
    dates = [p.valuation_date for p in points]
    assert dates == sorted(dates)  # TM serves the series chronologically


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_transfer_history_parses(tag: str) -> None:
    transfers = parse_transfer_history(_read(f"{tag}_transfers.json"))
    assert isinstance(transfers, list)  # may legitimately be short for a youth player
```

- [ ] **Step 5: Run golden + full suite + lint**

Run: `uv run pytest tests/ingest/test_tm_golden.py -v` → Expected: 8 passed (fixtures present). If an assertion fails, that is a recon-vs-reality gap: fix the parser (and synthetic tests) to match the real page, document it — never weaken the golden assertion to pass.
Run: `uv run pytest -q` → Expected: full suite green.
Run: `uv run ruff check .` → Expected: All checks passed!
Also verify skip-behavior: rename `tests/fixtures/transfermarkt/real/` away, run the golden file (expect 8 skipped), rename back.

- [ ] **Step 6: Commit**

```bash
git add backend/scripts/record_tm_fixtures.py backend/tests/fixtures/transfermarkt/real/ backend/tests/ingest/test_tm_golden.py
git commit -m "test: record real transfermarkt fixtures and add golden validation" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```
(If parser corrections were needed in Steps 2-3, commit those separately first as `fix:` commits with the covering synthetic tests updated.)

---

## End-of-sub-plan verification

| Check | Command | Expected |
|---|---|---|
| Full suite (fixtures present) | `cd backend && uv run pytest -q` | all pass |
| Suite without TM fixtures | rename `tests/fixtures/transfermarkt/real/`, run golden file | 8 skipped, 0 failed |
| Lint | `uv run ruff check .` | All checks passed! |
| Value parsers | `uv run pytest tests/ingest/test_tm_values.py -q` | pass |
| Adapter | `uv run pytest tests/ingest/test_tm_adapter.py -q` | pass |
| Live go/no-go | recorder produced real fixtures via plain requests | 8 real files committed |
| mw/y unknown resolved | report states the actual /ceapi/ payload shape | documented |
| Conventional commits | `git log --oneline` | 6+ commits |

**Known limitations to state at close:** validated against Primeira Liga only (other leagues' TM codes verified at their first ingest; Ekstraklasa at the Stage B gate). Injuries pages are NOT scraped in this sub-plan (spec marks them optional; deferred — the schema's `injuries_availability` table stays empty until a later decision). Club squad height/foot intentionally not parsed (profiles are the identity source). The citizenship split heuristic is validated only against the recorded profiles. TmAdapter fetches are per-call (no session batching) — orchestration-level politeness/resume is sub-plan 5.

## Note on scope

Entity resolution (sub-plan 4) and the loader/orchestration (sub-plan 5) follow. Loader notes accumulated so far (from sub-plans 1-3): add `xag` column migration; don't fabricate DOB from `birth_year`; `team` NOT NULL; Transfer/Injury idempotency is loader-side; TM valuations fetched once per player (not per season); fbref-squad↔tm-club name matching is NOT string equality.
