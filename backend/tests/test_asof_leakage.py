from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.data.asof import season_stats_as_of, valuations_as_of
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.reference import League, Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _seed(s: Session) -> None:
    lg = League(
        code="POR-Primeira Liga", name="Primeira Liga", country="Portugal",
        strength_coefficient=0.85, fbref_name="Primeira Liga", tm_competition_code="PO1",
        season_start_month=8, season_end_month=5,
    )
    p = Player(full_name="Test Player", normalized_name="test player", is_goalkeeper=False)
    s.add_all([lg, p])
    s.flush()
    now = datetime.now(UTC)
    # 2022-23 season (ends 2023-05) — visible at a 2023-07-01 cutoff
    s.add(PlayerSeasonStats(
        player_id=p.id, league_id=lg.id, season_start_year=2022, season_label="2022-2023",
        team="Benfica", minutes=2000, source="fbref", retrieved_at=now,
    ))
    # 2024-25 season (ends 2025-05) — must be INVISIBLE at 2023-07-01
    s.add(PlayerSeasonStats(
        player_id=p.id, league_id=lg.id, season_start_year=2024, season_label="2024-2025",
        team="Benfica", minutes=1500, source="fbref", retrieved_at=now,
    ))
    s.add(MarketValuation(
        player_id=p.id, valuation_date=date(2023, 1, 1), value_eur=10_000_000,
        source="transfermarkt", retrieved_at=now,
    ))
    s.add(MarketValuation(
        player_id=p.id, valuation_date=date(2024, 8, 1), value_eur=25_000_000,
        source="transfermarkt", retrieved_at=now,
    ))
    s.commit()


def test_future_season_stats_are_invisible_as_of_cutoff(session: Session) -> None:
    _seed(session)
    visible = season_stats_as_of(session, date(2023, 7, 1))
    years = {row.season_start_year for row in visible}
    assert years == {2022}  # the 2024-25 season must not leak


def test_future_valuations_are_invisible_as_of_cutoff(session: Session) -> None:
    _seed(session)
    visible = valuations_as_of(session, date(2023, 7, 1))
    dates = {row.valuation_date for row in visible}
    assert dates == {date(2023, 1, 1)}  # the 2024-08-01 valuation must not leak
