from typer.testing import CliRunner

from cli import app

runner = CliRunner()


def test_score_accepts_as_of_and_reports_phase_2() -> None:
    result = runner.invoke(app, ["score", "--as-of", "2023-07-01"])
    assert result.exit_code == 2
    assert "Phase 2" in result.output


def test_backtest_has_cutoff_default() -> None:
    result = runner.invoke(app, ["backtest"])
    assert result.exit_code == 2
    assert "Phase 3" in result.output


def test_expand_leagues_all() -> None:
    from app.ingest.leagues import all_league_codes
    from cli import _expand_leagues
    assert _expand_leagues("all") == all_league_codes()
    assert _expand_leagues("POR-Primeira Liga,POL-Ekstraklasa") == [
        "POR-Primeira Liga", "POL-Ekstraklasa"
    ]


def test_expand_seasons_range() -> None:
    from cli import _expand_seasons
    assert _expand_seasons("2022-2024") == [2022, 2023, 2024]
    assert _expand_seasons("2022") == [2022]


def test_slice_preset_stage_a() -> None:
    from cli import _resolve_slice
    assert _resolve_slice("stage-a") == (["POR-Primeira Liga"], [2022, 2023])
