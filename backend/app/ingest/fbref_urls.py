"""Build FBref single-league player-season stat-page URLs."""

from app.ingest.leagues import League
from app.ingest.normalize import season_label

STAT_TYPES: tuple[str, ...] = (
    "standard",
    "shooting",
    "passing",
    "passing_types",
    "gca",
    "defense",
    "possession",
    "playing_time",
    "misc",
)

# URL page slug differs from the stat_type token for a few pages.
_PAGE_SLUGS: dict[str, str] = {
    "standard": "stats",
    "playing_time": "playingtime",
}


def _page_slug(stat_type: str) -> str:
    if stat_type not in STAT_TYPES:
        raise ValueError(f"Unknown FBref stat_type: {stat_type!r}")
    return _PAGE_SLUGS.get(stat_type, stat_type)


def player_season_stats_url(
    league: League,
    season_start_year: int,
    stat_type: str,
    base_url: str = "https://fbref.com",
) -> str:
    page = _page_slug(stat_type)
    season = season_label(season_start_year)  # e.g. "2023-2024"
    return (
        f"{base_url}/en/comps/{league.fbref_comp_id}/{season}/{page}/"
        f"{season}-{league.fbref_url_name}-Stats"
    )
