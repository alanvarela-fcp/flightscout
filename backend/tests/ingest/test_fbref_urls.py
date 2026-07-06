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
