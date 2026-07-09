from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.leagues import get_league
from app.ingest.loader import upsert_club, upsert_league, upsert_player
from app.models.base import Base
from app.models.reference import Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_upsert_league_is_idempotent(session: Session) -> None:
    lg = get_league("POR-Primeira Liga")
    a = upsert_league(session, lg)
    session.flush()
    b = upsert_league(session, lg)
    assert a.id == b.id
    assert a.fbref_name == "Primeira Liga"


def test_upsert_club_by_tm_id(session: Session) -> None:
    now = datetime.now(UTC)
    a = upsert_club(session, 294, "Benfica", "Portugal", now)
    session.flush()
    b = upsert_club(session, 294, "SL Benfica", "Portugal", now)
    assert a.id == b.id  # same tm_club_id -> same row


def test_upsert_player_creates_then_coalesces(session: Session) -> None:
    p = upsert_player(
        session, fbref_id="abc123", tm_player_id=None, full_name="Joao Neves",
        normalized_name="joao neves", date_of_birth=None, nationality="POR",
        position_group="MF", is_goalkeeper=False, foot=None, height_cm=None,
    )
    session.flush()
    # Re-upsert with richer TM data attaches tm id + fills nulls, never nulls existing.
    p2 = upsert_player(
        session, fbref_id="abc123", tm_player_id=555, full_name="Joao Neves",
        normalized_name="joao neves", date_of_birth=date(2004, 9, 27), nationality="POR",
        position_group="MF", is_goalkeeper=False, foot="right", height_cm=174,
    )
    assert p.id == p2.id
    assert p2.tm_player_id == 555
    assert p2.date_of_birth == date(2004, 9, 27)
    assert p2.foot == "right"


def test_upsert_player_merges_into_tm_only_row(session: Session) -> None:
    session.add(Player(fbref_id=None, tm_player_id=777, full_name="TM Only",
                       normalized_name="tm only", is_goalkeeper=False))
    session.flush()
    merged = upsert_player(
        session, fbref_id="new123", tm_player_id=777, full_name="TM Only",
        normalized_name="tm only", date_of_birth=None, nationality=None,
        position_group="MF", is_goalkeeper=False, foot=None, height_cm=None,
    )
    session.flush()
    assert session.query(Player).count() == 1  # merged, not duplicated
    assert merged.fbref_id == "new123" and merged.tm_player_id == 777


def test_upsert_player_does_not_steal_taken_tm_id(session: Session) -> None:
    upsert_player(
        session, fbref_id="first", tm_player_id=999, full_name="A", normalized_name="a",
        date_of_birth=None, nationality=None, position_group="FW", is_goalkeeper=False,
        foot=None, height_cm=None,
    )
    session.flush()
    # A different fbref player must NOT grab tm id 999 (load-time one-to-one guard).
    other = upsert_player(
        session, fbref_id="second", tm_player_id=999, full_name="B", normalized_name="b",
        date_of_birth=None, nationality=None, position_group="FW", is_goalkeeper=False,
        foot=None, height_cm=None,
    )
    session.flush()
    assert other.tm_player_id is None
    assert session.query(Player).filter_by(tm_player_id=999).count() == 1
