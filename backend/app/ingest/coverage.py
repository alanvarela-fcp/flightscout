"""Coverage report: per-league players/seasons/match-rate/feature-availability (BRIEF §11)."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models.facts import PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import League, Player

_FEATURE_COLS = (
    "minutes", "goals", "assists", "xg", "npxg", "xa", "xag", "sca", "gca",
    "progressive_passes", "progressive_carries", "key_passes", "tackles",
    "interceptions", "aerials_won_pct",
)


@dataclass(slots=True)
class LeagueCoverage:
    league_code: str
    n_players: int
    n_seasons: int
    n_stat_rows: int
    auto: int
    pending: int
    unmatched: int
    confirmed: int
    rejected: int
    auto_rate: float
    reviewable_rate: float
    missing_birth_year: int
    null_rates: dict[str, float]


def build_coverage(session: Session) -> list[LeagueCoverage]:
    rows: list[LeagueCoverage] = []
    leagues = list(session.execute(select(League).order_by(League.code)).scalars())
    for lg in leagues:
        stat_rows = list(
            session.execute(
                select(PlayerSeasonStats).where(PlayerSeasonStats.league_id == lg.id)
            ).scalars()
        )
        n_stat_rows = len(stat_rows)
        n_players = session.execute(
            select(func.count(distinct(PlayerSeasonStats.player_id))).where(
                PlayerSeasonStats.league_id == lg.id
            )
        ).scalar_one()
        n_seasons = session.execute(
            select(func.count(distinct(PlayerSeasonStats.season_start_year))).where(
                PlayerSeasonStats.league_id == lg.id
            )
        ).scalar_one()

        fbref_ids = {
            fid
            for (fid,) in session.execute(
                select(distinct(Player.fbref_id))
                .join(PlayerSeasonStats, PlayerSeasonStats.player_id == Player.id)
                .where(PlayerSeasonStats.league_id == lg.id, Player.fbref_id.is_not(None))
            )
        }
        matches = list(
            session.execute(
                select(EntityMatch).where(EntityMatch.fbref_id.in_(fbref_ids))
            ).scalars()
        ) if fbref_ids else []
        auto = sum(1 for m in matches if m.status == "auto_accepted")
        pending = sum(1 for m in matches if m.status == "pending_review")
        unmatched = sum(1 for m in matches if m.status == "unmatched")
        confirmed = sum(1 for m in matches if m.status == "confirmed")
        rejected = sum(1 for m in matches if m.status == "rejected")
        denom = len(fbref_ids) or 1
        missing_birth_year = sum(
            1 for m in matches
            if (m.candidate_payload or {}).get("fbref_birth_year") is None
        )

        null_rates: dict[str, float] = {}
        if n_stat_rows:
            for col in _FEATURE_COLS:
                nulls = sum(1 for r in stat_rows if getattr(r, col) is None)
                null_rates[col] = round(nulls / n_stat_rows, 4)

        rows.append(
            LeagueCoverage(
                league_code=lg.code,
                n_players=n_players,
                n_seasons=n_seasons,
                n_stat_rows=n_stat_rows,
                auto=auto,
                pending=pending,
                unmatched=unmatched,
                confirmed=confirmed,
                rejected=rejected,
                auto_rate=round(auto / denom, 4),
                reviewable_rate=round(pending / denom, 4),
                missing_birth_year=missing_birth_year,
                null_rates=null_rates,
            )
        )
    return rows


def render_coverage(rows: list[LeagueCoverage]) -> str:
    lines = ["Coverage report", "=" * 60]
    for c in rows:
        lines.append(
            f"{c.league_code}: {c.n_players} players / {c.n_seasons} seasons / "
            f"{c.n_stat_rows} stat rows | auto={c.auto} pending={c.pending} "
            f"unmatched={c.unmatched} confirmed={c.confirmed} "
            f"rejected={c.rejected} (auto_rate={c.auto_rate:.2%}) | "
            f"missing_birth_year={c.missing_birth_year}"
        )
    return "\n".join(lines)


def write_coverage_json(rows: list[LeagueCoverage], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(c) for c in rows], indent=2), encoding="utf-8"
    )
