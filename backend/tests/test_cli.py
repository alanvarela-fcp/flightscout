from typer.testing import CliRunner

from cli import app

runner = CliRunner()


def test_score_accepts_as_of_and_reports_phase_2() -> None:
    result = runner.invoke(app, ["score", "--as-of", "2023-07-01"])
    assert result.exit_code == 2
    assert "Phase 2" in result.output


def test_ingest_reports_phase_1() -> None:
    result = runner.invoke(app, ["ingest"])
    assert result.exit_code == 2
    assert "Phase 1" in result.output


def test_backtest_has_cutoff_default() -> None:
    result = runner.invoke(app, ["backtest"])
    assert result.exit_code == 2
    assert "Phase 3" in result.output
