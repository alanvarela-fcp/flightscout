from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.config import settings
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.leagues import get_league
from app.ingest.pipeline import process_unit
from app.ingest.tm_json import TmValuation
from app.ingest.tm_parse import TmClubRef, TmPlayerProfile, TmSquadPlayer
from app.models.base import Base
from app.models.facts import MarketValuation, PlayerSeasonStats
from app.models.ingest import EntityMatch
from app.models.reference import Player


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


class FakeFbref:
    def read_player_season(self, league, season):
        return [
            FbrefPlayerSeason(fbref_id="f_match", league_code=league.code,
                              season_start_year=season, player_name="Joao Neves",
                              position="MF", birth_year=2004, team="Benfica",
                              minutes=2000, goals=3, xg=2.1, xag=1.8),
            FbrefPlayerSeason(fbref_id="f_solo", league_code=league.code,
                              season_start_year=season, player_name="Ghost Player",
                              position="FW", birth_year=1990, team="Porto", minutes=900),
        ]


class FakeTm:
    def clubs(self, league, season):
        return [TmClubRef(tm_club_id=294, name="Benfica")]

    def squad(self, tm_club_id, season):
        return [TmSquadPlayer(tm_player_id=55, name="João Neves",
                              date_of_birth=date(2004, 9, 27), nationalities=["Portugal"])]

    def profile(self, tm_player_id):
        return TmPlayerProfile(tm_player_id=55, name="João Neves", full_name="João Maria Neves",
                               date_of_birth=date(2004, 9, 27), foot="right", height_cm=174)

    def valuations(self, tm_player_id):
        return [TmValuation(valuation_date=date(2023, 1, 1), value_eur=20_000_000,
                            club_name="Benfica")]

    def transfers(self, tm_player_id):
        return []


class FakeTmClubFails:
    """clubs() returns two clubs; squad() raises for one but succeeds for the other.
    process_unit must isolate the failing club, not abort the whole unit."""

    def clubs(self, league, season):
        return [
            TmClubRef(tm_club_id=294, name="Benfica"),
            TmClubRef(tm_club_id=999, name="Broken FC"),
        ]

    def squad(self, tm_club_id, season):
        if tm_club_id == 999:
            raise RuntimeError("TM squad fetch boom (simulated transient failure)")
        return [TmSquadPlayer(tm_player_id=55, name="João Neves",
                              date_of_birth=date(2004, 9, 27), nationalities=["Portugal"])]

    def profile(self, tm_player_id):
        return TmPlayerProfile(tm_player_id=55, name="João Neves", full_name="João Maria Neves",
                               date_of_birth=date(2004, 9, 27), foot="right", height_cm=174)

    def valuations(self, tm_player_id):
        return [TmValuation(valuation_date=date(2023, 1, 1), value_eur=20_000_000,
                            club_name="Benfica")]

    def transfers(self, tm_player_id):
        return []


def test_process_unit_isolates_a_single_club_squad_failure(
    session: Session, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "reports_dir", tmp_path)
    now = datetime.now(UTC)

    # Must not raise: the broken club is skipped, not fatal to the whole league-season unit.
    result = process_unit(
        session, get_league("POR-Primeira Liga"), 2022,
        fbref=FakeFbref(), tm=FakeTmClubFails(), snapshot_id=1, settings=settings,
        with_transfers=False, now=now,
    )
    session.commit()

    # The good club's squad still fed entity resolution -> f_match still auto-matched + loaded.
    assert result.auto == 1
    players = {p.fbref_id: p for p in session.execute(select(Player)).scalars()}
    assert players["f_match"].tm_player_id == 55


def test_process_unit_loads_matched_and_unmatched(
    session: Session, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "reports_dir", tmp_path)
    now = datetime.now(UTC)
    result = process_unit(
        session, get_league("POR-Primeira Liga"), 2022,
        fbref=FakeFbref(), tm=FakeTm(), snapshot_id=1, settings=settings,
        with_transfers=False, now=now,
    )
    session.commit()

    assert result.n_fbref == 2
    assert result.auto == 1 and result.unmatched == 1

    # Both players loaded; the unmatched one has NO tm id and NO valuation.
    players = {p.fbref_id: p for p in session.execute(select(Player)).scalars()}
    assert players["f_match"].tm_player_id == 55
    assert players["f_match"].foot == "right"          # TM profile merged (auto-accepted)
    assert players["f_match"].date_of_birth == date(2004, 9, 27)
    assert players["f_solo"].tm_player_id is None
    assert players["f_solo"].date_of_birth is None      # FBref-only -> DOB stays null

    stats = list(session.execute(select(PlayerSeasonStats)).scalars())
    assert len(stats) == 2 and any(s.xag == 1.8 for s in stats)

    vals = list(session.execute(select(MarketValuation)).scalars())
    assert len(vals) == 1  # only the auto-accepted player got valuations fetched

    match_statuses = {m.fbref_id: m.status for m in session.execute(select(EntityMatch)).scalars()}
    assert match_statuses["f_match"] == "auto_accepted"
    assert match_statuses["f_solo"] == "unmatched"
    assert result.review_csv.exists()
    assert tmp_path in result.review_csv.parents  # writes isolated under tmp_path
