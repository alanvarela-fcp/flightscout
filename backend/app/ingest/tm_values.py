"""Convert Transfermarkt display strings (money, dates, heights) into typed values.

The MIT reference wrapper returns TM strings raw; this conversion layer is FlightScout's
own. TM strings carry non-breaking spaces and several coexisting formats per field.
"""

import math
import re
from datetime import date, datetime

_EMPTY_MARKERS = {"-", "?"}
_DATE_FORMATS = ("%b %d, %Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y")
_DOB_AGE = re.compile(r"^(?P<dob>.+?)\s*\((?P<age>\d{1,2})\)\s*$")
_HEIGHT = re.compile(r"^(?P<meters>\d)[,.](?P<cm>\d{2})m?$")


def _clean(text: str | None) -> str | None:
    if text is None:
        return None
    cleaned = text.replace("\xa0", " ").strip()
    return cleaned or None


def parse_money_eur(raw: str | int | float | None) -> int | None:
    """'€40.00m' / '€850k' / '€1.2bn' / '3,00 Mio. €' / '-' / 40000000 -> int euros or None."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        if isinstance(raw, float) and (math.isnan(raw) or math.isinf(raw)):
            return None
        return int(round(raw))
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    text = text.lower().replace("€", "").strip()
    text = text.replace("mio.", "m").replace("tsd.", "k").replace("mrd.", "bn")
    multiplier = 1
    for suffix, mult in (("bn", 1_000_000_000), ("m", 1_000_000), ("k", 1_000)):
        if text.endswith(suffix):
            multiplier = mult
            text = text[: -len(suffix)]
            break
    text = text.strip().replace(",", ".")
    if multiplier == 1 and text.count(".") > 1:
        text = text.replace(".", "")  # plain thousands separators: '1.234.567'
    try:
        return int(round(float(text) * multiplier))
    except ValueError:
        return None  # 'loan', 'free transfer', etc.


def parse_tm_date(raw: str | None) -> date | None:
    """'Jun 28, 1987' / '30.06.2025' / '2004-12-20' / '26/04/1994' / '-' -> date or None.

    The slash format (day/month/year) is what the live /ceapi/ payloads and squad/profile
    pages actually use (verified Task 6 live validation) - recon's assumption of a
    comma-space or dot format for these fields was wrong.
    """
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def split_dob_age(raw: str | None) -> tuple[date | None, int | None]:
    """'Jun 28, 1987 (38)' -> (date, 38); tolerates missing age or missing dob."""
    text = _clean(raw)
    if not text:
        return None, None
    match = _DOB_AGE.match(text)
    if match:
        return parse_tm_date(match.group("dob")), int(match.group("age"))
    return parse_tm_date(text), None


def parse_height_cm(raw: str | None) -> int | None:
    """'1,85 m' / '1.85m' -> 185."""
    text = _clean(raw)
    if not text or text in _EMPTY_MARKERS:
        return None
    match = _HEIGHT.match(text.replace(" ", ""))
    if match is None:
        return None
    return int(match.group("meters")) * 100 + int(match.group("cm"))
