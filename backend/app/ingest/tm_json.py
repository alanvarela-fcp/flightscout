"""Parse Transfermarkt /ceapi/ JSON payloads (market-value history, transfer history).

The raw `mw` value's type (formatted string vs number) is unverified upstream; we accept
a numeric `y` sibling when present and fall back to parsing `mw` defensively.
"""

import json
from dataclasses import dataclass
from datetime import date

from app.ingest.tm_values import parse_money_eur, parse_tm_date


@dataclass(frozen=True, slots=True)
class TmValuation:
    valuation_date: date
    value_eur: int
    club_name: str | None


@dataclass(frozen=True, slots=True)
class TmTransfer:
    transfer_date: date | None
    from_club: str | None
    to_club: str | None
    fee_raw: str | None
    fee_eur: int | None
    is_loan: bool
    season: str | None
    upcoming: bool


def _loads(payload: bytes | str) -> dict:
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="replace")
    data = json.loads(payload)
    return data if isinstance(data, dict) else {}


def parse_market_value_history(payload: bytes | str) -> list[TmValuation]:
    points: list[TmValuation] = []
    for entry in _loads(payload).get("list") or []:
        valuation_date = parse_tm_date(entry.get("datum_mw"))
        raw_value = entry.get("y")
        value_eur = (
            parse_money_eur(raw_value)
            if isinstance(raw_value, int | float)
            else parse_money_eur(entry.get("mw"))
        )
        if valuation_date is None or value_eur is None:
            continue  # skip unusable points rather than store corrupt facts
        club = entry.get("verein")
        points.append(
            TmValuation(
                valuation_date=valuation_date,
                value_eur=value_eur,
                club_name=str(club) if club else None,
            )
        )
    return points


def parse_transfer_history(payload: bytes | str) -> list[TmTransfer]:
    transfers: list[TmTransfer] = []
    for entry in _loads(payload).get("transfers") or []:
        fee_raw = entry.get("fee")
        fee_text = str(fee_raw) if fee_raw is not None else None
        from_club = (entry.get("from") or {}).get("clubName")
        to_club = (entry.get("to") or {}).get("clubName")
        transfers.append(
            TmTransfer(
                transfer_date=parse_tm_date(entry.get("date")),
                from_club=str(from_club) if from_club else None,
                to_club=str(to_club) if to_club else None,
                fee_raw=fee_text,
                fee_eur=parse_money_eur(fee_text),
                is_loan="loan" in fee_text.lower() if fee_text else False,
                season=entry.get("season"),
                upcoming=bool(entry.get("upcoming")),
            )
        )
    return transfers
