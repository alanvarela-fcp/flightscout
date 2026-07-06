"""The nine target leagues. Single source of truth for league identifiers.

fbref_name is the FBref Competition Name (for name-matching); fbref_comp_id and
fbref_url_name build FBref URLs (the 4 non-Big-5 comp ids are verified live in sub-plan
2 Task 6). tm_competition_code is the Transfermarkt `/wettbewerb/<code>` segment. Codes
marked None are unconfirmed and resolved by the TM adapter against the live site
(sub-plan 3). strength_coefficient seeds the editable league-strength table (default
1.0, tuned later).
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
    fbref_comp_id: int
    fbref_url_name: str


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

_BY_CODE = {lg.code: lg for lg in LEAGUES}


def get_league(code: str) -> League:
    return _BY_CODE[code]


def all_league_codes() -> list[str]:
    return [lg.code for lg in LEAGUES]
