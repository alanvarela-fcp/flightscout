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
