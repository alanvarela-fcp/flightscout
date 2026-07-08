"""Record real Transfermarkt pages/JSON for Primeira Liga 2022-23 into test fixtures.

One-time/dev use; network required; ~8 polite requests. The player ids recorded are
DISCOVERED from the live squad page (first + last outfield entries), not hardcoded.
Run: uv run python -m scripts.record_tm_fixtures
"""

from pathlib import Path

from app.config import settings
from app.ingest.cache import RawCache
from app.ingest.fetchers import RequestsFetcher
from app.ingest.leagues import get_league
from app.ingest.tm_parse import parse_club_squad, parse_competition_clubs
from app.ingest.tm_urls import (
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "transfermarkt" / "real"
LEAGUE = get_league("POR-Primeira Liga")
SEASON = 2022


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    fetcher = RequestsFetcher(
        cache=RawCache(settings.cache_dir),
        source="transfermarkt",
        user_agent=settings.scraper_user_agent,
        min_delay=settings.request_min_delay_seconds,
        max_delay=settings.request_max_delay_seconds,
    )

    comp = fetcher.fetch(competition_clubs_url(LEAGUE, SEASON))
    (FIXTURE_DIR / "por_2022_competition.html").write_bytes(comp.content)
    clubs = parse_competition_clubs(comp.content)
    print(f"competition page: {len(clubs)} clubs; first={clubs[0] if clubs else None}")
    assert clubs, "no clubs parsed from live competition page - inspect before continuing"

    squad_resp = fetcher.fetch(club_squad_url(clubs[0].tm_club_id, SEASON))
    (FIXTURE_DIR / "club_2022_squad.html").write_bytes(squad_resp.content)
    squad = parse_club_squad(squad_resp.content)
    print(f"squad page ({clubs[0].name}): {len(squad)} players")
    assert squad, "no players parsed from live squad page - inspect before continuing"

    for tag, player in (("p1", squad[0]), ("p2", squad[-1])):
        print(f"recording {tag}: {player.name} ({player.tm_player_id})")
        profile = fetcher.fetch(player_profile_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_profile.html").write_bytes(profile.content)
        mv = fetcher.fetch(market_value_history_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_market_value.json").write_bytes(mv.content)
        tr = fetcher.fetch(transfer_history_url(player.tm_player_id))
        (FIXTURE_DIR / f"{tag}_transfers.json").write_bytes(tr.content)


if __name__ == "__main__":
    main()
