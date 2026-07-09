"""Entity resolution: match FBref players to Transfermarkt players by name + birth year.

v1 signals: normalized-name similarity (rapidfuzz token_sort_ratio) + birth-year agreement.
FBref exposes only birth_year, so matching is year-level. Nationality/club-season overlap
are deferred (documented). Scoring is deliberately conservative: without a confirmed birth
year, even a perfect name cannot reach the auto-accept band.
"""

from dataclasses import dataclass

from rapidfuzz import fuzz

from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.names import normalize_name
from app.ingest.tm_parse import TmSquadPlayer

_NAME_WEIGHT = 0.6
_YEAR_WEIGHT = 0.4


@dataclass(frozen=True, slots=True)
class FbrefIdentity:
    fbref_id: str
    normalized_name: str
    birth_year: int | None
    raw_name: str | None


@dataclass(frozen=True, slots=True)
class TmIdentity:
    tm_player_id: int
    normalized_names: tuple[str, ...]
    birth_year: int | None
    raw_name: str | None


def fbref_identity(rec: FbrefPlayerSeason) -> FbrefIdentity:
    return FbrefIdentity(
        fbref_id=rec.fbref_id,
        normalized_name=normalize_name(rec.player_name),
        birth_year=rec.birth_year,
        raw_name=rec.player_name,
    )


def tm_identity(player: TmSquadPlayer, extra_names: tuple[str, ...] = ()) -> TmIdentity:
    names = [normalize_name(player.name), *(normalize_name(n) for n in extra_names)]
    unique_names = tuple(dict.fromkeys(n for n in names if n))  # dedup, drop empties, keep order
    return TmIdentity(
        tm_player_id=player.tm_player_id,
        normalized_names=unique_names,
        birth_year=player.date_of_birth.year if player.date_of_birth else None,
        raw_name=player.name,
    )


def _name_similarity(fbref_name: str, tm_names: tuple[str, ...]) -> float:
    if not fbref_name or not tm_names:
        return 0.0
    return max(fuzz.token_sort_ratio(fbref_name, tm_name) for tm_name in tm_names) / 100.0


def score_pair(f: FbrefIdentity, t: TmIdentity) -> float:
    """Confidence in [0,1] that f and t are the same player."""
    name_sim = _name_similarity(f.normalized_name, t.normalized_names)
    if f.birth_year is None or t.birth_year is None:
        # Can't confirm birth year -> name-only, capped so it never auto-accepts.
        return round(_NAME_WEIGHT * name_sim, 4)
    year_match = 1.0 if f.birth_year == t.birth_year else 0.0
    return round(_NAME_WEIGHT * name_sim + _YEAR_WEIGHT * year_match, 4)
