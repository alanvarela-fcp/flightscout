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
