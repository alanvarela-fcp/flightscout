"""Transfermarkt adapter: fetch + parse rosters, profiles, valuations, transfers.

Transport-agnostic (Fetcher protocol); production wiring uses RequestsFetcher with
TM politeness (3-6s). Valuation history arrives complete in ONE call per player —
fetch it once per player, never per season.
"""

from app.ingest.fetchers import Fetcher
from app.ingest.leagues import League
from app.ingest.tm_json import (
    TmTransfer,
    TmValuation,
    parse_market_value_history,
    parse_transfer_history,
)
from app.ingest.tm_parse import (
    TmClubRef,
    TmPlayerProfile,
    TmSquadPlayer,
    parse_club_squad,
    parse_competition_clubs,
    parse_player_profile,
)
from app.ingest.tm_urls import (
    TM_BASE,
    club_squad_url,
    competition_clubs_url,
    market_value_history_url,
    player_profile_url,
    transfer_history_url,
)


class TmAdapter:
    def __init__(self, fetcher: Fetcher, base_url: str = TM_BASE) -> None:
        self._fetcher = fetcher
        self._base_url = base_url

    def clubs(self, league: League, season_start_year: int) -> list[TmClubRef]:
        url = competition_clubs_url(league, season_start_year, self._base_url)
        return parse_competition_clubs(self._fetcher.fetch(url).content)

    def squad(self, tm_club_id: int, season_start_year: int) -> list[TmSquadPlayer]:
        url = club_squad_url(tm_club_id, season_start_year, self._base_url)
        return parse_club_squad(self._fetcher.fetch(url).content)

    def profile(self, tm_player_id: int) -> TmPlayerProfile | None:
        url = player_profile_url(tm_player_id, self._base_url)
        return parse_player_profile(self._fetcher.fetch(url).content, tm_player_id)

    def valuations(self, tm_player_id: int) -> list[TmValuation]:
        url = market_value_history_url(tm_player_id, self._base_url)
        return parse_market_value_history(self._fetcher.fetch(url).content)

    def transfers(self, tm_player_id: int) -> list[TmTransfer]:
        url = transfer_history_url(tm_player_id, self._base_url)
        return parse_transfer_history(self._fetcher.fetch(url).content)
