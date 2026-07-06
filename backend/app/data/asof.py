"""As-of visibility helpers (Rule #1 pattern seed; the full data-access layer is Phase 2).

A fact is visible at `as_of` only if the period it REFERS TO ended on/before that date.
Nothing here may return rows referring to periods after `as_of`.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.normalize import season_end_date
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.reference import League


def valuations_as_of(session: Session, as_of: date) -> list[MarketValuation]:
    stmt = select(MarketValuation).where(MarketValuation.valuation_date <= as_of)
    return list(session.execute(stmt).scalars().all())


def season_stats_as_of(session: Session, as_of: date) -> list[PlayerSeasonStats]:
    stmt = select(PlayerSeasonStats, League).join(
        League, PlayerSeasonStats.league_id == League.id
    )
    rows = session.execute(stmt).all()
    return [
        stat
        for stat, league in rows
        if season_end_date(stat.season_start_year, league.season_end_month) <= as_of
    ]
