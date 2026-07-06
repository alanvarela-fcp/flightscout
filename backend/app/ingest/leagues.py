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
    League(
        "ENG-Premier League", "Premier League", "England", 1.00, "Premier League", "GB1", 8, 5
    ),
    League("ESP-La Liga", "La Liga", "Spain", 1.00, "La Liga", "ES1", 8, 5),
    League(
        "GER-Bundesliga", "Bundesliga", "Germany", 1.00, "Fußball-Bundesliga", "L1", 8, 5
    ),
    League("ITA-Serie A", "Serie A", "Italy", 1.00, "Serie A", "IT1", 8, 5),
    League("FRA-Ligue 1", "Ligue 1", "France", 0.95, "Ligue 1", "FR1", 8, 5),
    League("POR-Primeira Liga", "Primeira Liga", "Portugal", 0.85, "Primeira Liga", "PO1", 8, 5),
    League("NED-Eredivisie", "Eredivisie", "Netherlands", 0.85, "Eredivisie", "NL1", 8, 5),
    League(
        "BEL-Pro League", "Belgian Pro League", "Belgium", 0.80, "Belgian Pro League", "BE1",
        8, 5
    ),
    League("POL-Ekstraklasa", "Ekstraklasa", "Poland", 0.75, "Ekstraklasa", "PL1", 7, 5),
)

_BY_CODE = {lg.code: lg for lg in LEAGUES}


def get_league(code: str) -> League:
    return _BY_CODE[code]


def all_league_codes() -> list[str]:
    return [lg.code for lg in LEAGUES]
