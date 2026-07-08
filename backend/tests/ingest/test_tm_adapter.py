from app.ingest.cache import CachedResponse
from app.ingest.leagues import get_league
from app.ingest.tm_urls import (
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)
from app.ingest.transfermarkt import TmAdapter
from tests.ingest.test_tm_json import MV_STRING_STYLE, TRANSFERS
from tests.ingest.test_tm_parse import COMPETITION, NOT_FOUND, PROFILE, SQUAD

LEAGUE = get_league("POR-Primeira Liga")


class _FakeFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self._pages = {
            competition_clubs_url(LEAGUE, 2022): COMPETITION,
            club_squad_url(294, 2022): SQUAD,
            player_profile_url(111222): PROFILE,
            player_profile_url(999): NOT_FOUND,
            market_value_history_url(111222): MV_STRING_STYLE,
            transfer_history_url(111222): TRANSFERS,
        }

    def fetch(self, url: str) -> CachedResponse:
        self.calls.append(url)
        return CachedResponse(
            content=self._pages[url].encode("utf-8"),
            url=url,
            fetched_at="2026-07-06T00:00:00Z",
            status=200,
            source="transfermarkt",
        )


def test_clubs_squad_profile_roundtrip() -> None:
    adapter = TmAdapter(_FakeFetcher())
    clubs = adapter.clubs(LEAGUE, 2022)
    assert [c.tm_club_id for c in clubs] == [294, 720]
    squad = adapter.squad(294, 2022)
    assert [p.tm_player_id for p in squad] == [111222, 333444]
    profile = adapter.profile(111222)
    assert profile is not None and profile.full_name == "João Doe da Silva"


def test_profile_not_found_returns_none() -> None:
    assert TmAdapter(_FakeFetcher()).profile(999) is None


def test_valuations_and_transfers() -> None:
    adapter = TmAdapter(_FakeFetcher())
    points = adapter.valuations(111222)
    assert len(points) == 2 and points[0].value_eur == 3_000_000
    transfers = adapter.transfers(111222)
    assert len(transfers) == 2 and transfers[0].fee_eur == 12_500_000


def test_adapter_fetches_each_url_once_per_call() -> None:
    fetcher = _FakeFetcher()
    TmAdapter(fetcher).clubs(LEAGUE, 2022)
    assert fetcher.calls == [competition_clubs_url(LEAGUE, 2022)]
