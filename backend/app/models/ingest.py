"""Ingestion bookkeeping: snapshots, resume progress, entity-resolution matches."""

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Snapshot(Base):
    __tablename__ = "snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    kind: Mapped[str] = mapped_column(String)  # full | refresh | slice
    status: Mapped[str] = mapped_column(String)  # running | completed | failed | partial
    leagues: Mapped[list] = mapped_column(JSON, default=list)
    seasons: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)


class IngestProgress(Base):
    __tablename__ = "ingest_progress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_id: Mapped[int] = mapped_column(ForeignKey("snapshots.id"), index=True)
    league_code: Mapped[str] = mapped_column(String)
    season_start_year: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String)  # fbref | tm | resolved | loaded
    status: Mapped[str] = mapped_column(String)  # pending | done | failed
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class EntityMatch(Base):
    __tablename__ = "entity_matches"
    __table_args__ = (UniqueConstraint("fbref_id", name="uq_entity_match_fbref"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fbref_id: Mapped[str] = mapped_column(String, index=True)
    tm_player_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String)
    # auto_accepted | pending_review | confirmed | rejected | unmatched
    status: Mapped[str] = mapped_column(String, index=True)
    candidate_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
