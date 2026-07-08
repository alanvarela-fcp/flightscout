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
