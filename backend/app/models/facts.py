"""Fact tables. Every row carries the period it refers to + retrieval metadata (Rule #1)."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PlayerSeasonStats(Base):
    __tablename__ = "player_season_stats"
    __table_args__ = (
        UniqueConstraint(
            "player_id", "league_id", "season_start_year", "team",
            name="uq_player_season_team",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"), index=True)
    season_start_year: Mapped[int] = mapped_column(Integer, index=True)  # refers-to period
    season_label: Mapped[str] = mapped_column(String)
    team: Mapped[str] = mapped_column(String)
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"), nullable=True)

    # Raw totals + minutes; per-90 and percentiles are derived in Phase 2. All nullable.
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matches: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    xg: Mapped[float | None] = mapped_column(Float, nullable=True)
    npxg: Mapped[float | None] = mapped_column(Float, nullable=True)
    xa: Mapped[float | None] = mapped_column(Float, nullable=True)
    xag: Mapped[float | None] = mapped_column(Float, nullable=True)
    sca: Mapped[float | None] = mapped_column(Float, nullable=True)
    gca: Mapped[float | None] = mapped_column(Float, nullable=True)
    progressive_passes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progressive_carries: Mapped[int | None] = mapped_column(Integer, nullable=True)
    key_passes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tackles: Mapped[int | None] = mapped_column(Integer, nullable=True)
    interceptions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aerials_won: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aerials_won_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    yellow_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    red_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)

    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class MarketValuation(Base):
    __tablename__ = "market_valuations"
    __table_args__ = (
        UniqueConstraint("player_id", "valuation_date", name="uq_player_valuation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    valuation_date: Mapped[date] = mapped_column(Date, index=True)  # refers-to period
    value_eur: Mapped[int] = mapped_column(BigInteger)
    club_at_date: Mapped[str | None] = mapped_column(String, nullable=True)
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"), nullable=True)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class Transfer(Base):
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    transfer_date: Mapped[date] = mapped_column(Date)
    from_club: Mapped[str | None] = mapped_column(String, nullable=True)
    to_club: Mapped[str | None] = mapped_column(String, nullable=True)
    fee_eur: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_loan: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class InjuryAvailability(Base):
    __tablename__ = "injuries_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    season_start_year: Mapped[int] = mapped_column(Integer)  # refers-to period
    games_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    days_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)
