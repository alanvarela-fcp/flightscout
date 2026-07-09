"""Entity resolution: match FBref players to Transfermarkt players by name + birth year.

v1 signals: normalized-name similarity (rapidfuzz token_sort_ratio) + birth-year agreement.
FBref exposes only birth_year, so matching is year-level. Nationality/club-season overlap
are deferred (documented). Scoring is deliberately conservative: name-only (year unknown)
maxes at 0.75 — reviewable, but below the 0.90 auto-accept band; a contradicted birth year
stays capped at 0.6 (unmatched). Perfect name-only (0.75) is now distinguishable from a
year mismatch (0.6).
"""

from dataclasses import dataclass

from rapidfuzz import fuzz

from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.names import normalize_name
from app.ingest.tm_parse import TmSquadPlayer

_NAME_WEIGHT = 0.6
_YEAR_WEIGHT = 0.4
_NAME_ONLY_WEIGHT = 0.75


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
        return round(_NAME_ONLY_WEIGHT * name_sim, 4)
    year_match = 1.0 if f.birth_year == t.birth_year else 0.0
    return round(_NAME_WEIGHT * name_sim + _YEAR_WEIGHT * year_match, 4)


AUTO_ACCEPTED = "auto_accepted"
PENDING_REVIEW = "pending_review"
UNMATCHED = "unmatched"


@dataclass(frozen=True, slots=True)
class PlayerMatch:
    fbref_id: str
    tm_player_id: int | None
    confidence: float
    status: str
    fbref_name: str | None
    tm_name: str | None


@dataclass(frozen=True, slots=True)
class _Candidate:
    fbref: FbrefIdentity
    tm: TmIdentity
    score: float
    runner_up: float  # best OTHER score for this fbref player (ambiguity guard)


def _rank_candidates(
    fbref_identities: list[FbrefIdentity], tm_identities: list[TmIdentity]
) -> dict[str, _Candidate]:
    best: dict[str, _Candidate] = {}
    for f in fbref_identities:
        scored = sorted(
            ((score_pair(f, t), t) for t in tm_identities),
            key=lambda x: (-x[0], x[1].tm_player_id),
        )
        if not scored:
            continue
        top_score, top_tm = scored[0]
        runner_up = scored[1][0] if len(scored) > 1 else 0.0
        best[f.fbref_id] = _Candidate(f, top_tm, top_score, runner_up)
    return best


def resolve(
    fbref_identities: list[FbrefIdentity],
    tm_identities: list[TmIdentity],
    auto_threshold: float = 0.90,
    review_threshold: float = 0.70,
    margin: float = 0.05,
) -> list[PlayerMatch]:
    """One PlayerMatch per FBref identity. Greedy one-to-one auto-accept with an
    ambiguity margin; everything else falls to review or unmatched. Nothing is dropped."""
    candidates = _rank_candidates(fbref_identities, tm_identities)
    # Greedy: assign auto-accepts in descending confidence so the strongest claim wins a TM id.
    taken_tm: set[int] = set()
    auto: dict[str, int] = {}
    for fbref_id, cand in sorted(candidates.items(), key=lambda kv: (-kv[1].score, kv[0])):
        unambiguous = (cand.score - cand.runner_up) >= margin
        if (
            cand.score >= auto_threshold
            and unambiguous
            and cand.tm.tm_player_id not in taken_tm
        ):
            auto[fbref_id] = cand.tm.tm_player_id
            taken_tm.add(cand.tm.tm_player_id)

    matches: list[PlayerMatch] = []
    for f in fbref_identities:
        cand = candidates.get(f.fbref_id)
        if cand is None:  # no TM identities at all
            matches.append(PlayerMatch(f.fbref_id, None, 0.0, UNMATCHED, f.raw_name, None))
            continue
        if f.fbref_id in auto:
            status = AUTO_ACCEPTED
            tm_id: int | None = cand.tm.tm_player_id
            tm_name: str | None = cand.tm.raw_name
        elif cand.score >= review_threshold:
            status = PENDING_REVIEW
            tm_id = cand.tm.tm_player_id  # surface the best candidate for the reviewer
            tm_name = cand.tm.raw_name
        else:
            status = UNMATCHED
            tm_id = None
            tm_name = None
        matches.append(
            PlayerMatch(f.fbref_id, tm_id, cand.score, status, f.raw_name, tm_name)
        )
    return matches
