"""FBref adapter: fetch + parse the 9 player-season stat tables and merge into records."""

import logging
from dataclasses import dataclass

from app.ingest.fbref_parse import parse_stat_table
from app.ingest.fbref_urls import STAT_TYPES, player_season_stats_url
from app.ingest.fetchers import Fetcher
from app.ingest.leagues import League

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class FbrefPlayerSeason:
    fbref_id: str
    league_code: str
    season_start_year: int
    player_name: str | None = None
    position: str | None = None
    nationality: str | None = None
    birth_year: int | None = None
    team: str | None = None
    minutes: int | None = None
    starts: int | None = None
    matches: int | None = None
    goals: int | None = None
    assists: int | None = None
    xg: float | None = None
    npxg: float | None = None
    xa: float | None = None
    xag: float | None = None
    sca: float | None = None
    gca: float | None = None
    progressive_passes: int | None = None
    progressive_carries: int | None = None
    key_passes: int | None = None
    tackles: int | None = None
    interceptions: int | None = None
    aerials_won: int | None = None
    aerials_won_pct: float | None = None
    yellow_cards: int | None = None
    red_cards: int | None = None


def _to_int(cells: dict[str, str], key: str) -> int | None:
    raw = cells.get(key)
    if not raw:
        return None
    try:
        return int(raw.replace(",", ""))
    except ValueError:
        return None


def _to_float(cells: dict[str, str], key: str) -> float | None:
    raw = cells.get(key)
    if not raw:
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def _text(cells: dict[str, str], key: str) -> str | None:
    return cells.get(key) or None


class FbrefAdapter:
    def __init__(self, fetcher: Fetcher, base_url: str = "https://fbref.com") -> None:
        self._fetcher = fetcher
        self._base_url = base_url

    def read_player_season(
        self, league: League, season_start_year: int
    ) -> list[FbrefPlayerSeason]:
        # One record per (player, team) stint: FBref lists a row per squad for
        # mid-season transfers, and the schema keys stats on (player, league, season, team).
        merged: dict[tuple[str, str], dict[str, str]] = {}
        skipped_teamless = 0
        for stat_type in STAT_TYPES:
            url = player_season_stats_url(league, season_start_year, stat_type, self._base_url)
            response = self._fetcher.fetch(url)
            for row in parse_stat_table(response.content, stat_type):
                team = row.get("squad") or row.get("team")
                if not team:
                    skipped_teamless += 1
                    continue
                merged.setdefault((row["fbref_id"], team), {}).update(row)
        if skipped_teamless:
            logger.warning(
                "fbref %s %s: skipped %d row(s) without a team cell",
                league.code,
                season_start_year,
                skipped_teamless,
            )
        return [
            self._build(fbref_id, cells, league, season_start_year)
            for (fbref_id, _team), cells in merged.items()
        ]

    @staticmethod
    def _build(
        fbref_id: str, c: dict[str, str], league: League, season_start_year: int
    ) -> FbrefPlayerSeason:
        return FbrefPlayerSeason(
            fbref_id=fbref_id,
            league_code=league.code,
            season_start_year=season_start_year,
            player_name=_text(c, "player"),
            position=_text(c, "position"),
            nationality=_text(c, "nationality"),
            birth_year=_to_int(c, "birth_year"),
            team=_text(c, "squad") or _text(c, "team"),
            minutes=_to_int(c, "minutes"),
            starts=_to_int(c, "games_starts"),
            matches=_to_int(c, "games"),
            goals=_to_int(c, "goals"),
            assists=_to_int(c, "assists"),
            xg=_to_float(c, "xg"),
            npxg=_to_float(c, "npxg"),
            xa=_to_float(c, "xa"),
            xag=_to_float(c, "xg_assist"),
            sca=_to_float(c, "sca"),
            gca=_to_float(c, "gca"),
            progressive_passes=_to_int(c, "progressive_passes"),
            progressive_carries=_to_int(c, "progressive_carries"),
            key_passes=_to_int(c, "assisted_shots"),
            tackles=_to_int(c, "tackles"),
            interceptions=_to_int(c, "interceptions"),
            aerials_won=_to_int(c, "aerials_won"),
            aerials_won_pct=_to_float(c, "aerials_won_pct"),
            yellow_cards=_to_int(c, "cards_yellow"),
            red_cards=_to_int(c, "cards_red"),
        )
