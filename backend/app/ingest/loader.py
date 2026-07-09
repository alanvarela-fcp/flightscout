"""Idempotent upserts from typed ingest records into ORM rows (one snapshot at a time).

Reference upserts (leagues/clubs/players) live here alongside fact upserts and entity-match
persistence — they change together (all part of loading one league-season) and share the
one-to-one identity guards.
"""

import logging
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.entity_resolution import FbrefIdentity, PlayerMatch, TmIdentity
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.leagues import League as LeagueDC
from app.ingest.normalize import season_label
from app.ingest.tm_json import TmTransfer, TmValuation
from app.models.facts import MarketValuation, PlayerSeasonStats, Transfer
from app.models.ingest import EntityMatch
from app.models.reference import Club, League, Player

logger = logging.getLogger(__name__)

_MANUAL_STATUSES = frozenset({"confirmed", "rejected"})
_STATUS_RANK = {"unmatched": 1, "pending_review": 2, "auto_accepted": 3}


def upsert_league(session: Session, lg: LeagueDC) -> League:
    row = session.execute(select(League).where(League.code == lg.code)).scalar_one_or_none()
    if row is not None:
        return row
    row = League(
        code=lg.code,
        name=lg.name,
        country=lg.country,
        strength_coefficient=lg.strength_coefficient,
        fbref_name=lg.fbref_name,
        tm_competition_code=lg.tm_competition_code,
        season_start_month=lg.season_start_month,
        season_end_month=lg.season_end_month,
    )
    session.add(row)
    return row


def upsert_club(
    session: Session, tm_club_id: int, name: str, country: str | None, retrieved_at: datetime
) -> Club:
    row = session.execute(
        select(Club).where(Club.tm_club_id == tm_club_id)
    ).scalar_one_or_none()
    if row is not None:
        return row
    row = Club(tm_club_id=tm_club_id, name=name, country=country, retrieved_at=retrieved_at)
    session.add(row)
    return row


def upsert_player(
    session: Session,
    *,
    fbref_id: str | None,
    tm_player_id: int | None,
    full_name: str,
    normalized_name: str,
    date_of_birth: date | None,
    nationality: str | None,
    position_group: str | None,
    is_goalkeeper: bool,
    foot: str | None,
    height_cm: int | None,
) -> Player:
    row: Player | None = None
    if fbref_id is not None:
        row = session.execute(
            select(Player).where(Player.fbref_id == fbref_id)
        ).scalar_one_or_none()
    # Fall back to a tm_player_id lookup, but only bind to the tm-matched candidate when that
    # candidate is itself unclaimed by another fbref identity. This attaches a newly-discovered
    # fbref_id to a pre-existing TM-only row (legitimate merge), while refusing to merge into a
    # row that already belongs to a *different* fbref player just because they share a tm id.
    if row is None and tm_player_id is not None:
        candidate = session.execute(
            select(Player).where(Player.tm_player_id == tm_player_id)
        ).scalar_one_or_none()
        if candidate is not None and candidate.fbref_id is None:
            row = candidate

    # Load-time one-to-one guard: never steal a tm_player_id already held by another player.
    if tm_player_id is not None:
        holder = session.execute(
            select(Player).where(Player.tm_player_id == tm_player_id)
        ).scalar_one_or_none()
        if holder is not None and holder is not row:
            logger.warning(
                "tm_player_id %s already held by player %s; not attaching to fbref %s",
                tm_player_id, holder.id, fbref_id,
            )
            tm_player_id = None

    if row is None:
        row = Player(
            fbref_id=fbref_id,
            tm_player_id=tm_player_id,
            full_name=full_name,
            normalized_name=normalized_name,
            date_of_birth=date_of_birth,
            nationality=nationality,
            position_group=position_group,
            is_goalkeeper=is_goalkeeper,
            foot=foot,
            height_cm=height_cm,
        )
        session.add(row)
        return row

    # Coalesce: fill nulls / attach identity, never overwrite a non-null with null.
    row.fbref_id = row.fbref_id or fbref_id
    row.tm_player_id = row.tm_player_id or tm_player_id
    row.full_name = full_name or row.full_name
    row.normalized_name = normalized_name or row.normalized_name
    row.date_of_birth = date_of_birth or row.date_of_birth
    row.nationality = nationality or row.nationality
    row.position_group = position_group or row.position_group
    row.is_goalkeeper = is_goalkeeper or row.is_goalkeeper
    row.foot = foot or row.foot
    row.height_cm = height_cm or row.height_cm
    return row


def upsert_season_stats(
    session: Session,
    *,
    player_id: int,
    league_id: int,
    rec: FbrefPlayerSeason,
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    row = session.execute(
        select(PlayerSeasonStats).where(
            PlayerSeasonStats.player_id == player_id,
            PlayerSeasonStats.league_id == league_id,
            PlayerSeasonStats.season_start_year == rec.season_start_year,
            PlayerSeasonStats.team == rec.team,
        )
    ).scalar_one_or_none()
    if row is None:
        row = PlayerSeasonStats(
            player_id=player_id,
            league_id=league_id,
            season_start_year=rec.season_start_year,
            season_label=season_label(rec.season_start_year),
            team=rec.team,
        )
        session.add(row)
    for col in (
        "minutes", "starts", "matches", "goals", "assists", "xg", "npxg", "xa", "xag",
        "sca", "gca", "progressive_passes", "progressive_carries", "key_passes",
        "tackles", "interceptions", "aerials_won", "aerials_won_pct",
        "yellow_cards", "red_cards",
    ):
        setattr(row, col, getattr(rec, col))
    row.source = "fbref"
    row.retrieved_at = retrieved_at
    row.snapshot_id = snapshot_id


def upsert_valuation(
    session: Session,
    *,
    player_id: int,
    v: TmValuation,
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    row = session.execute(
        select(MarketValuation).where(
            MarketValuation.player_id == player_id,
            MarketValuation.valuation_date == v.valuation_date,
        )
    ).scalar_one_or_none()
    if row is None:
        row = MarketValuation(player_id=player_id, valuation_date=v.valuation_date)
        session.add(row)
    row.value_eur = v.value_eur
    row.club_at_date = v.club_name
    row.source = "transfermarkt"
    row.retrieved_at = retrieved_at
    row.snapshot_id = snapshot_id


def replace_transfers(
    session: Session,
    *,
    player_id: int,
    transfers: list[TmTransfer],
    snapshot_id: int | None,
    retrieved_at: datetime,
) -> None:
    session.query(Transfer).filter(
        Transfer.player_id == player_id, Transfer.snapshot_id == snapshot_id
    ).delete()
    for t in transfers:
        if t.transfer_date is None:
            continue
        session.add(
            Transfer(
                player_id=player_id,
                transfer_date=t.transfer_date,
                from_club=t.from_club,
                to_club=t.to_club,
                fee_eur=t.fee_eur,
                is_loan=t.is_loan,
                source="transfermarkt",
                retrieved_at=retrieved_at,
                snapshot_id=snapshot_id,
            )
        )


def persist_matches(
    session: Session,
    matches: list[PlayerMatch],
    *,
    fbref_by_id: dict[str, FbrefIdentity],
    tm_by_id: dict[int, TmIdentity],
    method: str,
    league_code: str,
    season_start_year: int,
) -> None:
    for m in matches:
        row = session.execute(
            select(EntityMatch).where(EntityMatch.fbref_id == m.fbref_id)
        ).scalar_one_or_none()
        if row is not None and row.status in _MANUAL_STATUSES:
            continue  # manual review decisions win over re-resolution
        if row is not None:
            existing_rank = _STATUS_RANK.get(row.status, 0)
            incoming_rank = _STATUS_RANK.get(m.status, 0)
            if incoming_rank < existing_rank or (
                incoming_rank == existing_rank and m.confidence < row.confidence
            ):
                continue  # keep the stronger existing decision
        f = fbref_by_id.get(m.fbref_id)
        t = tm_by_id.get(m.tm_player_id) if m.tm_player_id is not None else None
        payload = {
            "fbref_name": f.raw_name if f else None,
            "fbref_normalized": f.normalized_name if f else None,
            "fbref_birth_year": f.birth_year if f else None,
            "tm_name": t.raw_name if t else None,
            "tm_normalized": list(t.normalized_names) if t else None,
            "tm_birth_year": t.birth_year if t else None,
            "score": m.confidence,
            "league": league_code,
            "season": season_start_year,
        }
        if row is None:
            row = EntityMatch(fbref_id=m.fbref_id)
            session.add(row)
        row.tm_player_id = m.tm_player_id
        row.confidence = m.confidence
        row.method = method
        row.status = m.status
        row.candidate_payload = payload
