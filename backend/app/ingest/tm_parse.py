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


def _label_value_span(soup: BeautifulSoup, label: str) -> Tag | None:
    node = soup.find("span", string=re.compile(rf"^\s*{re.escape(label)}\s*$"))
    if node is None:
        return None
    return node.find_next("span")


def _label_value(soup: BeautifulSoup, label: str) -> str | None:
    value = _label_value_span(soup, label)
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

    # Live pages render each nationality as its own text node around a flag <img>,
    # separated only by <br/>; get_text() then discards the whitespace-only fragments
    # between them, losing the separator. Flag `title` attributes are the robust source
    # (mirrors squad-row nationality extraction); fall back to text-splitting only for
    # pages/fixtures that render citizenship as plain text with no flag images.
    citizenship_span = _label_value_span(soup, "Citizenship:")
    citizenship: list[str] = []
    if citizenship_span is not None:
        flags = [
            str(img["title"]).strip()
            for img in citizenship_span.find_all("img", class_="flaggenrahmen")
            if img.get("title")
        ]
        if flags:
            citizenship = flags
        else:
            citizenship_raw = citizenship_span.get_text(" ", strip=True)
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
    contract_raw = _label_value(soup, "Contract expires:")

    return TmPlayerProfile(
        tm_player_id=tm_player_id,
        name=name,
        full_name=_label_value(soup, "Full name:") or _label_value(soup, "Name in home country:"),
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
