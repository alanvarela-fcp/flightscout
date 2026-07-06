"""Record real FBref stat-page HTML for Primeira Liga 2022-23 into test fixtures.

One-time/dev use. Needs Chrome. Politely fetches the 6 pages carrying our flagged metrics.
Run: uv run python scripts/record_fbref_fixtures.py
"""

from pathlib import Path

from app.config import settings
from app.ingest.browser import BrowserFetcher, SeleniumBrowser
from app.ingest.cache import RawCache
from app.ingest.fbref_urls import player_season_stats_url
from app.ingest.leagues import get_league

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "fbref" / "real"
LEAGUE = get_league("POR-Primeira Liga")
SEASON = 2022
PAGES = ["standard", "passing", "gca", "possession", "defense", "misc"]


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    browser = SeleniumBrowser(
        headless=settings.chrome_headless, binary_location=settings.chrome_binary_path
    )
    fetcher = BrowserFetcher(
        cache=RawCache(settings.cache_dir),
        source="fbref",
        delay=settings.fbref_request_delay_seconds,
        page_fetch=browser.get_html,
    )
    try:
        for stat_type in PAGES:
            url = player_season_stats_url(LEAGUE, SEASON, stat_type, settings.fbref_base_url)
            print(f"fetching {stat_type}: {url}")
            resp = fetcher.fetch(url)
            out = FIXTURE_DIR / f"por_2022_{stat_type}.html"
            out.write_bytes(resp.content)
            print(f"  saved {out} ({len(resp.content)} bytes)")
    finally:
        browser.close()


if __name__ == "__main__":
    main()
