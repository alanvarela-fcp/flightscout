import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.config import settings
from app.ingest.pipeline import UnitResult, run_ingest
from app.models.base import Base
from app.models.ingest import IngestProgress, Snapshot


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_sweep_isolates_failures_and_marks_partial(session: Session) -> None:
    calls: list[tuple[str, int]] = []

    def fake_process(sess, league, season, **kw):
        calls.append((league.code, season))
        if season == 2023:
            raise RuntimeError("boom")
        return UnitResult(league.code, season, 1, 1, 1, 0, 0, review_csv=None)

    snap = run_ingest(
        session, league_codes=["POR-Primeira Liga"], seasons=[2022, 2023],
        kind="slice", fbref=None, tm=None, settings=settings, with_transfers=False,
        process=fake_process,
    )
    assert snap.status == "partial"  # one unit failed
    prog = {
        (p.season_start_year, p.status)
        for p in session.execute(select(IngestProgress)).scalars()
    }
    assert (2022, "done") in prog and (2023, "failed") in prog


def test_resume_skips_completed_units(session: Session) -> None:
    snap = Snapshot(kind="slice", status="running", leagues=["POR-Primeira Liga"], seasons=[2022])
    session.add(snap)
    session.flush()
    session.add(IngestProgress(snapshot_id=snap.id, league_code="POR-Primeira Liga",
                               season_start_year=2022, stage="loaded", status="done"))
    session.commit()

    calls: list = []

    def fake_process(sess, league, season, **kw):
        calls.append((league.code, season))
        return UnitResult(league.code, season, 1, 1, 1, 0, 0, review_csv=None)

    run_ingest(
        session, league_codes=["POR-Primeira Liga"], seasons=[2022], kind="slice",
        fbref=None, tm=None, settings=settings, with_transfers=False,
        resume_snapshot_id=snap.id, process=fake_process,
    )
    assert calls == []  # already done -> not reprocessed


def test_resume_uses_snapshots_stored_scope_not_passed_args(session: Session) -> None:
    snap = Snapshot(kind="slice", status="running", leagues=["POR-Primeira Liga"], seasons=[2022])
    session.add(snap)
    session.commit()

    calls: list[tuple[str, int]] = []

    def fake_process(sess, league, season, **kw):
        calls.append((league.code, season))
        return UnitResult(league.code, season, 1, 1, 1, 0, 0, review_csv=None)

    run_ingest(
        session, league_codes=["POL-Ekstraklasa"], seasons=[2099], kind="slice",
        fbref=None, tm=None, settings=settings, with_transfers=False,
        resume_snapshot_id=snap.id, process=fake_process,
    )
    assert calls == [("POR-Primeira Liga", 2022)]  # snapshot scope wins, not the passed args
