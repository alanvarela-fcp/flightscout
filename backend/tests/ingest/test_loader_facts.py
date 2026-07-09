from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.loader import replace_transfers, upsert_season_stats, upsert_valuation
from app.ingest.tm_json import TmTransfer, TmValuation
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats, Transfer


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _rec(**kw) -> FbrefPlayerSeason:
    base = dict(fbref_id="p1", league_code="POR-Primeira Liga", season_start_year=2022,
                team="Benfica", minutes=2000, goals=5, xg=4.2, xag=3.1)
    base.update(kw)
    return FbrefPlayerSeason(**base)


def test_season_stats_upsert_is_idempotent(session: Session) -> None:
    now = datetime.now(UTC)
    upsert_season_stats(
        session, player_id=1, league_id=1, rec=_rec(), snapshot_id=1, retrieved_at=now
    )
    upsert_season_stats(
        session, player_id=1, league_id=1, rec=_rec(goals=7), snapshot_id=1, retrieved_at=now
    )
    rows = list(session.execute(select(PlayerSeasonStats)).scalars())
    assert len(rows) == 1  # same unique key -> updated, not duplicated
    assert rows[0].goals == 7
    assert rows[0].xag == 3.1
    assert rows[0].season_label == "2022-2023"


def test_valuation_upsert_dedups_by_date(session: Session) -> None:
    now = datetime.now(UTC)
    v = TmValuation(valuation_date=date(2023, 1, 1), value_eur=10_000_000, club_name="Benfica")
    upsert_valuation(session, player_id=1, v=v, snapshot_id=1, retrieved_at=now)
    upsert_valuation(session, player_id=1, v=v, snapshot_id=1, retrieved_at=now)
    rows = list(session.execute(select(MarketValuation)).scalars())
    assert len(rows) == 1
    assert rows[0].club_at_date == "Benfica"


def test_replace_transfers_is_delete_and_replace(session: Session) -> None:
    now = datetime.now(UTC)
    t1 = TmTransfer(transfer_date=date(2022, 7, 1), from_club="A", to_club="B", fee_raw=None,
                    fee_eur=None, is_loan=False, season="22/23", upcoming=False)
    t_none = TmTransfer(transfer_date=None, from_club="X", to_club="Y", fee_raw=None,
                        fee_eur=None, is_loan=False, season=None, upcoming=True)
    replace_transfers(session, player_id=1, transfers=[t1, t_none], snapshot_id=1, retrieved_at=now)
    replace_transfers(session, player_id=1, transfers=[t1], snapshot_id=1, retrieved_at=now)
    rows = list(session.execute(select(Transfer)).scalars())
    assert len(rows) == 1  # dateless transfer skipped; second call replaced, no dup
    assert rows[0].from_club == "A"
