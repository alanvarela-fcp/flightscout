from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.coverage import build_coverage, render_coverage
from app.models.base import Base
from app.models.facts import PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import League, Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _seed(s: Session) -> None:
    lg = League(code="POR-Primeira Liga", name="Primeira Liga", country="Portugal",
                strength_coefficient=0.85, fbref_name="Primeira Liga",
                tm_competition_code="PO1", season_start_month=8, season_end_month=5)
    s.add(lg)
    s.flush()
    now = datetime.now(UTC)
    for i in range(2):
        p = Player(fbref_id=f"f{i}", full_name=f"P{i}", normalized_name=f"p{i}",
                   is_goalkeeper=False)
        s.add(p)
        s.flush()
        s.add(PlayerSeasonStats(
            player_id=p.id, league_id=lg.id, season_start_year=2022,
            season_label="2022-2023", team="Benfica", minutes=2000,
            xg=(4.0 if i == 0 else None), source="fbref", retrieved_at=now,
        ))
    # Third player with a stat row + a manually confirmed match.
    p2 = Player(fbref_id="f2", full_name="P2", normalized_name="p2",
                is_goalkeeper=False)
    s.add(p2)
    s.flush()
    s.add(PlayerSeasonStats(
        player_id=p2.id, league_id=lg.id, season_start_year=2022,
        season_label="2022-2023", team="Benfica", minutes=1500,
        xg=None, source="fbref", retrieved_at=now,
    ))
    s.add(EntityMatch(fbref_id="f0", tm_player_id=55, confidence=0.94,
                      method="name_birth_year_v1", status="auto_accepted"))
    s.add(EntityMatch(fbref_id="f1", tm_player_id=None, confidence=0.5,
                      method="name_birth_year_v1", status="unmatched"))
    s.add(EntityMatch(fbref_id="f2", tm_player_id=99, confidence=0.95,
                      method="name_birth_year_v1", status="confirmed"))
    s.commit()


def test_build_coverage_counts_and_rates(session: Session) -> None:
    _seed(session)
    rows = build_coverage(session)
    assert len(rows) == 1
    cov = rows[0]
    assert cov.league_code == "POR-Primeira Liga"
    assert cov.n_players == 3
    assert cov.n_stat_rows == 3
    assert cov.auto == 1 and cov.unmatched == 1
    assert cov.confirmed == 1 and cov.rejected == 0
    assert cov.null_rates["xg"] == pytest.approx(2 / 3, abs=1e-4)  # 2 of 3 rows null
    assert "POR-Primeira Liga" in render_coverage(rows)
