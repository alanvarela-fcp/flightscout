import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.ingest.entity_resolution import (
    AUTO_ACCEPTED,
    PENDING_REVIEW,
    UNMATCHED,
    FbrefIdentity,
    PlayerMatch,
    TmIdentity,
)
from app.ingest.loader import persist_matches
from app.models.base import Base
from app.models.ingest import EntityMatch


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _ids():
    fb = {"f1": FbrefIdentity("f1", "joao neves", 2004, "Joao Neves")}
    tm = {55: TmIdentity(55, ("joao neves",), 2004, "João Neves")}
    return fb, tm


def test_persist_writes_payload(session: Session) -> None:
    fb, tm = _ids()
    m = PlayerMatch("f1", 55, 0.94, AUTO_ACCEPTED, "Joao Neves", "João Neves")
    persist_matches(session, [m], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == AUTO_ACCEPTED
    assert row.method == "name_birth_year_v1"
    assert row.candidate_payload["fbref_birth_year"] == 2004
    assert row.candidate_payload["tm_birth_year"] == 2004
    assert row.candidate_payload["league"] == "POR-Primeira Liga"


def test_manual_decision_survives_reresolution(session: Session) -> None:
    fb, tm = _ids()
    session.add(EntityMatch(fbref_id="f1", tm_player_id=55, confidence=0.94,
                            method="name_birth_year_v1", status="confirmed"))
    session.flush()
    m = PlayerMatch("f1", 55, 0.80, PENDING_REVIEW, "Joao Neves", "João Neves")
    persist_matches(session, [m], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == "confirmed"  # not overwritten by re-resolution


def test_auto_then_unmatched_keeps_stronger_auto(session: Session) -> None:
    fb, tm = _ids()
    auto = PlayerMatch("f1", 55, 0.94, AUTO_ACCEPTED, "Joao Neves", "João Neves")
    persist_matches(session, [auto], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    unmatched = PlayerMatch("f1", None, 0.0, UNMATCHED, "Joao Neves", None)
    persist_matches(session, [unmatched], fbref_by_id=fb, tm_by_id={},
                    method="name_birth_year_v1", league_code="POL-Ekstraklasa",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == AUTO_ACCEPTED  # stronger existing decision kept
    assert row.tm_player_id == 55


def test_unmatched_then_auto_upgrades_to_auto(session: Session) -> None:
    fb, tm = _ids()
    unmatched = PlayerMatch("f1", None, 0.0, UNMATCHED, "Joao Neves", None)
    persist_matches(session, [unmatched], fbref_by_id=fb, tm_by_id={},
                    method="name_birth_year_v1", league_code="POL-Ekstraklasa",
                    season_start_year=2022)
    auto = PlayerMatch("f1", 55, 0.94, AUTO_ACCEPTED, "Joao Neves", "João Neves")
    persist_matches(session, [auto], fbref_by_id=fb, tm_by_id=tm,
                    method="name_birth_year_v1", league_code="POR-Primeira Liga",
                    season_start_year=2022)
    row = session.execute(select(EntityMatch)).scalar_one()
    assert row.status == AUTO_ACCEPTED
    assert row.tm_player_id == 55
