"""Normalize player names for cross-source matching (FBref <-> Transfermarkt)."""

import re

from unidecode import unidecode

_PUNCT = re.compile(r"[^\w\s]")  # drop apostrophes, dots, etc. (keeps letters, digits, _, space)
_UNDERSCORE = re.compile(r"_")
_WS = re.compile(r"\s+")


def normalize_name(raw: str | None) -> str:
    """'Silva, Bernardo' / 'Rúben Dias' -> 'bernardo silva' / 'ruben dias'.

    Transliterate to ASCII, reorder a single 'Last, First' comma form, strip
    punctuation, casefold, and collapse whitespace. Empty/None -> ''.
    """
    if not raw:
        return ""
    text = unidecode(raw).strip()
    if text.count(",") == 1:
        last, first = text.split(",")
        text = f"{first.strip()} {last.strip()}"
    text = _PUNCT.sub("", text)
    text = _UNDERSCORE.sub("", text)
    text = _WS.sub(" ", text).strip().lower()
    return text
