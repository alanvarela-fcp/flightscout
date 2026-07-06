"""FlightScout CLI - data operations entrypoint (ingest, refresh, score, backtest)."""

import typer

app = typer.Typer(help="FlightScout data operations", no_args_is_help=True)


def _not_implemented(phase: str) -> None:
    typer.echo(f"Not implemented yet - arrives in {phase}.")
    raise typer.Exit(code=2)


@app.command()
def ingest(
    leagues: str = typer.Option("all", help="Comma-separated league codes, or 'all'"),
    seasons: str = typer.Option("2017-2026", help="Season range, e.g. 2017-2026"),
) -> None:
    """Scrape FBref + Transfermarkt into the DB (Phase 1)."""
    _not_implemented("Phase 1")


@app.command()
def refresh() -> None:
    """Re-scrape the current season and create a new dated snapshot (Phase 1)."""
    _not_implemented("Phase 1")


@app.command()
def score(
    as_of: str = typer.Option(..., "--as-of", help="Cutoff date YYYY-MM-DD"),
    profile: str = typer.Option("equilibrado", help="Scoring profile name"),
) -> None:
    """Compute player scores as of a cutoff date (Phase 2)."""
    _not_implemented("Phase 2")


@app.command()
def backtest(
    cutoff: str = typer.Option("2023-07-01", help="Cutoff date YYYY-MM-DD"),
    profile: str = typer.Option("equilibrado", help="Scoring profile name"),
) -> None:
    """Run a point-in-time backtest (Phase 3)."""
    _not_implemented("Phase 3")


if __name__ == "__main__":
    app()
