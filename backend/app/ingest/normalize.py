"""Pure normalization helpers shared across ingestion (season codes, positions)."""

import re
from datetime import date

_FOUR_DIGIT = re.compile(r"^\d{4}$")
_FULL_RANGE = re.compile(r"^(\d{4})-(\d{4})$")
_SHORT_RANGE = re.compile(r"^(\d{4})-(\d{2})$")


def parse_season(value: str | int) -> tuple[int, str]:
    """Normalize any accepted season form to (season_start_year, 'YYYY-YYYY')."""
    if isinstance(value, int):
        return value, season_label(value)
    v = value.strip()
    if _FULL_RANGE.match(v):
        start = int(v[:4])
        return start, season_label(start)
    if _SHORT_RANGE.match(v):
        start = int(v[:4])
        return start, season_label(start)
    if _FOUR_DIGIT.match(v):
        # FBref compact form, e.g. "2223" -> 2022-23; "9899" -> 1998-99.
        first = int(v[:2])
        century = 1900 if first >= 90 else 2000
        start = century + first
        return start, season_label(start)
    raise ValueError(f"Unrecognized season value: {value!r}")


def season_label(start_year: int) -> str:
    return f"{start_year}-{start_year + 1}"


def season_end_date(start_year: int, end_month: int) -> date:
    """The reference end date of a season, used for as-of visibility (Rule #1)."""
    return date(start_year + 1, end_month, 28)


def map_position(raw: str | None) -> tuple[str | None, bool]:
    """Map an FBref position string to (position_group, is_goalkeeper).

    FBref lists positions like 'GK', 'DF', 'MF,FW'. The first token is the primary
    group; presence of 'GK' flags a goalkeeper.
    """
    if not raw:
        return None, False
    tokens = [t.strip().upper() for t in raw.split(",") if t.strip()]
    if not tokens:
        return None, False
    is_gk = "GK" in tokens
    primary = tokens[0]
    return primary, is_gk
