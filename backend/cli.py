"""FlightScout CLI - data operations entrypoint (ingest, refresh, score, backtest)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import typer

from app.config import settings
from app.ingest.coverage import build_coverage, render_coverage, write_coverage_json
from app.ingest.leagues import all_league_codes
from app.ingest.normalize import parse_season

if TYPE_CHECKING:
    from app.ingest.browser import SeleniumBrowser
    from app.ingest.fbref import FbrefAdapter
    from app.ingest.transfermarkt import TmAdapter

app = typer.Typer(help="FlightScout data operations", no_args_is_help=True)

_SLICES = {
    "stage-a": (["POR-Primeira Liga"], [2022, 2023]),
    "stage-b": (["POL-Ekstraklasa"], [2022, 2023]),
}


def _not_implemented(phase: str) -> None:
    typer.echo(f"Not implemented yet - arrives in {phase}.")
    raise typer.Exit(code=2)


def _expand_leagues(spec: str) -> list[str]:
    if spec.strip() == "all":
        return all_league_codes()
    return [c.strip() for c in spec.split(",") if c.strip()]


def _expand_seasons(spec: str) -> list[int]:
    spec = spec.strip()
    if "-" in spec and len(spec) > 4:
        start = parse_season(int(spec[:4]))[0]
        end = parse_season(int(spec[-4:]))[0]
        return list(range(start, end + 1))
    return [parse_season(int(spec))[0]]


def _resolve_slice(name: str) -> tuple[list[str], list[int]]:
    if name not in _SLICES:
        raise typer.BadParameter(f"unknown slice {name!r}; choices: {', '.join(_SLICES)}")
    return _SLICES[name]


def _build_adapters(
    cache_max_age_seconds: float | None,
) -> tuple[FbrefAdapter, TmAdapter, SeleniumBrowser]:
    from app.ingest.browser import BrowserFetcher, SeleniumBrowser
    from app.ingest.cache import RawCache
    from app.ingest.fbref import FbrefAdapter
    from app.ingest.fetchers import CurlCffiFetcher
    from app.ingest.transfermarkt import TmAdapter

    cache = RawCache(settings.cache_dir)
    browser = SeleniumBrowser(
        headless=settings.chrome_headless, binary_location=settings.chrome_binary_path
    )
    fbref_fetcher = BrowserFetcher(
        cache, "fbref", settings.fbref_request_delay_seconds, page_fetch=browser.get_html,
        cache_max_age_seconds=cache_max_age_seconds,
    )
    tm_fetcher = CurlCffiFetcher(
        cache, "transfermarkt",
        settings.request_min_delay_seconds, settings.request_max_delay_seconds,
        impersonate=settings.tm_impersonate, cache_max_age_seconds=cache_max_age_seconds,
    )
    return FbrefAdapter(fbref_fetcher), TmAdapter(tm_fetcher), browser


def _run(
    league_codes: list[str],
    seasons: list[int],
    kind: str,
    with_transfers: bool,
    cache_max_age: float | None,
    resume: int | None,
) -> None:
    from app.db import SessionLocal
    from app.ingest.pipeline import run_ingest

    fbref, tm, browser = _build_adapters(cache_max_age)
    try:
        with SessionLocal() as session:
            snapshot = run_ingest(
                session, league_codes=league_codes, seasons=seasons, kind=kind,
                fbref=fbref, tm=tm, settings=settings, with_transfers=with_transfers,
                resume_snapshot_id=resume,
            )
            rows = build_coverage(session)
            typer.echo(render_coverage(rows))
            write_coverage_json(rows, settings.reports_dir / f"coverage-{snapshot.id}.json")
            typer.echo(f"snapshot {snapshot.id}: {snapshot.status}")
    finally:
        browser.close()


@app.command()
def ingest(
    leagues: str = typer.Option("all", help="Comma-separated league codes, or 'all'"),
    seasons: str = typer.Option("2017-2025", help="Season range, e.g. 2017-2025"),
    slice: str = typer.Option(
        "", help="Preset slice: stage-a | stage-b (overrides leagues/seasons)"
    ),
    with_transfers: bool = typer.Option(False, help="Also fetch TM transfer history (~+1/3 cost)"),
    resume: int = typer.Option(0, help="Resume an existing snapshot id (0 = new snapshot)"),
) -> None:
    """Scrape FBref + Transfermarkt into the DB (Phase 1)."""
    if slice:
        league_codes, season_list = _resolve_slice(slice)
    else:
        league_codes, season_list = _expand_leagues(leagues), _expand_seasons(seasons)
    _run(league_codes, season_list, "full", with_transfers, None, resume or None)


@app.command()
def refresh(
    with_transfers: bool = typer.Option(False, help="Also fetch TM transfer history"),
) -> None:
    """Re-scrape the current season and create a new dated snapshot (Phase 1)."""
    current = settings.default_season_end
    _run(
        _expand_leagues("all"), [current], "refresh", with_transfers,
        settings.refresh_cache_max_age_seconds, None,
    )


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
