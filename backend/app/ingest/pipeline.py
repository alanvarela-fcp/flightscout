"""Resumable ingestion orchestrator. process_unit does ONE league-season; run_ingest sweeps."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.ingest.entity_resolution import (
    AUTO_ACCEPTED,
    PENDING_REVIEW,
    UNMATCHED,
    FbrefIdentity,
    TmIdentity,
    fbref_identity,
    resolve,
    tm_identity,
)
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.leagues import League as LeagueDC
from app.ingest.leagues import get_league
from app.ingest.loader import (
    persist_matches,
    replace_transfers,
    upsert_club,
    upsert_league,
    upsert_player,
    upsert_season_stats,
    upsert_valuation,
)
from app.ingest.names import normalize_name
from app.ingest.normalize import map_position
from app.ingest.review_queue import export_review_queue
from app.ingest.tm_json import TmTransfer, TmValuation
from app.ingest.tm_parse import TmClubRef, TmPlayerProfile, TmSquadPlayer
from app.models.ingest import IngestProgress, Snapshot

logger = logging.getLogger(__name__)


class FbrefLike(Protocol):
    def read_player_season(
        self, league: LeagueDC, season_start_year: int
    ) -> list[FbrefPlayerSeason]: ...


class TmLike(Protocol):
    def clubs(self, league: LeagueDC, season_start_year: int) -> list[TmClubRef]: ...
    def squad(self, tm_club_id: int, season_start_year: int) -> list[TmSquadPlayer]: ...
    def profile(self, tm_player_id: int) -> TmPlayerProfile | None: ...
    def valuations(self, tm_player_id: int) -> list[TmValuation]: ...
    def transfers(self, tm_player_id: int) -> list[TmTransfer]: ...


@dataclass(slots=True)
class UnitResult:
    league_code: str
    season_start_year: int
    n_fbref: int
    n_tm: int
    auto: int
    pending: int
    unmatched: int
    review_csv: Path


def _slug(code: str) -> str:
    return code.replace(" ", "-")


def process_unit(
    session: Session,
    league: LeagueDC,
    season_start_year: int,
    *,
    fbref: FbrefLike,
    tm: TmLike,
    snapshot_id: int,
    settings: Settings,
    with_transfers: bool,
    now: datetime,
) -> UnitResult:
    league_row = upsert_league(session, league)
    session.flush()  # need league_row.id

    # --- FBref: one record per (player, team) stint; drop teamless rows defensively. ---
    fbref_records = [r for r in fbref.read_player_season(league, season_start_year) if r.team]

    fbref_idents: dict[str, FbrefIdentity] = {}
    for r in fbref_records:
        fbref_idents.setdefault(r.fbref_id, fbref_identity(r))
    fbref_ident_list = [fbref_idents[k] for k in sorted(fbref_idents)]

    # --- TM: enumerate squads (name + DOB suffice for ER; no per-player profile here). ---
    squad_by_id: dict[int, TmSquadPlayer] = {}
    for club in tm.clubs(league, season_start_year):
        upsert_club(session, club.tm_club_id, club.name, league.country, now)
        try:
            squad = tm.squad(club.tm_club_id, season_start_year)
        except Exception:  # per-club isolation: one club's failure must not abort the unit
            logger.exception("TM squad fetch failed for tm_club_id=%s", club.tm_club_id)
            continue
        for sp in squad:
            squad_by_id.setdefault(sp.tm_player_id, sp)
    tm_idents: dict[int, TmIdentity] = {
        tid: tm_identity(sp) for tid, sp in squad_by_id.items()
    }
    tm_ident_list = [tm_idents[k] for k in sorted(tm_idents)]

    # --- Entity resolution (thresholds from settings). ---
    matches = resolve(
        fbref_ident_list,
        tm_ident_list,
        auto_threshold=settings.entity_auto_threshold,
        review_threshold=settings.entity_review_threshold,
        margin=settings.entity_ambiguity_margin,
    )
    auto_tm_by_fbref = {
        m.fbref_id: m.tm_player_id
        for m in matches
        if m.status == AUTO_ACCEPTED and m.tm_player_id is not None
    }

    # --- Load players + season stats (one player row per fbref_id; stats per stint). ---
    player_id_by_fbref: dict[str, int] = {}
    for r in fbref_records:
        pos_group, is_gk = map_position(r.position)
        attach_tm = auto_tm_by_fbref.get(r.fbref_id)
        player = upsert_player(
            session,
            fbref_id=r.fbref_id,
            tm_player_id=attach_tm,
            full_name=r.player_name or r.fbref_id,
            normalized_name=normalize_name(r.player_name),
            date_of_birth=None,  # FBref exposes only birth_year -> never fabricate a DOB
            nationality=r.nationality,
            position_group=pos_group,
            is_goalkeeper=is_gk,
            foot=None,
            height_cm=None,
        )
        session.flush()
        player_id_by_fbref[r.fbref_id] = player.id
        upsert_season_stats(
            session, player_id=player.id, league_id=league_row.id, rec=r,
            snapshot_id=snapshot_id, retrieved_at=now,
        )

    # --- TM enrichment: profile + valuations ONLY for auto-accepted matches. ---
    for fbref_id, tm_id in auto_tm_by_fbref.items():
        player_id = player_id_by_fbref.get(fbref_id)
        if player_id is None:
            continue
        try:
            profile = tm.profile(tm_id)
            squad = squad_by_id.get(tm_id)
            dob = (profile.date_of_birth if profile else None) or (
                squad.date_of_birth if squad else None
            )
            nat = None
            if profile and profile.citizenship:
                nat = profile.citizenship[0]
            elif squad and squad.nationalities:
                nat = squad.nationalities[0]
            upsert_player(
                session,
                fbref_id=fbref_id,
                tm_player_id=tm_id,
                full_name=(profile.full_name or profile.name) if profile else "",
                normalized_name="",  # coalesced away; fbref set it already
                date_of_birth=dob,
                nationality=nat,
                position_group=None,
                is_goalkeeper=False,
                foot=profile.foot if profile else None,
                height_cm=profile.height_cm if profile else None,
            )
            for v in tm.valuations(tm_id):
                upsert_valuation(
                    session, player_id=player_id, v=v, snapshot_id=snapshot_id, retrieved_at=now
                )
            if with_transfers:
                replace_transfers(
                    session, player_id=player_id, transfers=tm.transfers(tm_id),
                    snapshot_id=snapshot_id, retrieved_at=now,
                )
        except Exception:  # per-player isolation: never abort the unit
            logger.exception("TM enrichment failed for tm_player_id=%s (fbref=%s)", tm_id, fbref_id)

    # --- Persist matches + export this league-season's review queue. ---
    persist_matches(
        session, matches, fbref_by_id=fbref_idents, tm_by_id=tm_idents,
        method=settings.entity_method, league_code=league.code,
        season_start_year=season_start_year,
    )
    review_csv = settings.reports_dir / f"review-queue-{_slug(league.code)}-{season_start_year}.csv"
    export_review_queue(matches, review_csv)

    return UnitResult(
        league_code=league.code,
        season_start_year=season_start_year,
        n_fbref=len(fbref_idents),
        n_tm=len(tm_idents),
        auto=sum(1 for m in matches if m.status == AUTO_ACCEPTED),
        pending=sum(1 for m in matches if m.status == PENDING_REVIEW),
        unmatched=sum(1 for m in matches if m.status == UNMATCHED),
        review_csv=review_csv,
    )


def run_ingest(
    session: Session,
    *,
    league_codes: list[str],
    seasons: list[int],
    kind: str,
    fbref: FbrefLike,
    tm: TmLike,
    settings: Settings,
    with_transfers: bool,
    resume_snapshot_id: int | None = None,
    process: Callable[..., UnitResult] = process_unit,
) -> Snapshot:
    if resume_snapshot_id is not None:
        snapshot = session.get(Snapshot, resume_snapshot_id)
        if snapshot is None:
            raise ValueError(f"snapshot {resume_snapshot_id} not found")
        league_codes = list(snapshot.leagues)
        seasons = list(snapshot.seasons)
    else:
        snapshot = Snapshot(
            kind=kind, status="running", leagues=list(league_codes), seasons=list(seasons)
        )
        session.add(snapshot)
        session.commit()

    done = {
        (p.league_code, p.season_start_year)
        for p in session.execute(
            select(IngestProgress).where(
                IngestProgress.snapshot_id == snapshot.id,
                IngestProgress.status == "done",
            )
        ).scalars()
    }

    all_done = True
    for code in league_codes:
        league = get_league(code)
        for season in seasons:
            if (code, season) in done:
                continue
            try:
                process(
                    session, league, season,
                    fbref=fbref, tm=tm, snapshot_id=snapshot.id, settings=settings,
                    with_transfers=with_transfers, now=datetime.now(UTC),
                )
                session.add(IngestProgress(
                    snapshot_id=snapshot.id, league_code=code, season_start_year=season,
                    stage="loaded", status="done",
                ))
                session.commit()
            except Exception as exc:  # unit-level isolation: never abort the sweep
                session.rollback()
                logger.exception("unit failed: %s %s", code, season)
                session.add(IngestProgress(
                    snapshot_id=snapshot.id, league_code=code, season_start_year=season,
                    stage="loaded", status="failed", error=str(exc)[:500],
                ))
                session.commit()
                all_done = False

    snapshot.status = "completed" if all_done else "partial"
    session.commit()
    return snapshot
