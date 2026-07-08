from datetime import date

import pytest

from app.ingest.tm_values import parse_height_cm, parse_money_eur, parse_tm_date, split_dob_age


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("€40.00m", 40_000_000),
        ("€40.5m", 40_500_000),
        ("€850k", 850_000),
        ("€1.2bn", 1_200_000_000),
        ("3,00 Mio. €", 3_000_000),
        ("400 Tsd. €", 400_000),
        ("€1,234,567", 1_234_567),
        ("-", None),
        ("?", None),
        ("", None),
        (None, None),
        (15_000_000, 15_000_000),
        (15_000_000.0, 15_000_000),
        ("loan", None),
        ("free transfer", None),
        (True, None),
        (False, None),
        (2.7, 3),
        (float("nan"), None),
        (float("inf"), None),
    ],
)
def test_parse_money_eur(raw, expected) -> None:
    assert parse_money_eur(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Jun 28, 1987", date(1987, 6, 28)),
        ("30.06.2025", date(2025, 6, 30)),
        ("2004-12-20", date(2004, 12, 20)),
        ("26/04/1994", date(1994, 4, 26)),  # real /ceapi/ + squad/profile date format
        ("09/06/2012", date(2012, 6, 9)),
        ("Jun\xa028, 1987", date(1987, 6, 28)),  # non-breaking space
        ("-", None),
        (None, None),
        ("garbage", None),
    ],
)
def test_parse_tm_date(raw, expected) -> None:
    assert parse_tm_date(raw) == expected


def test_split_dob_age() -> None:
    assert split_dob_age("Jun 28, 1987 (38)") == (date(1987, 6, 28), 38)
    assert split_dob_age("Jun 28, 1987") == (date(1987, 6, 28), None)
    assert split_dob_age("- (21)") == (None, 21)
    assert split_dob_age(None) == (None, None)


@pytest.mark.parametrize(
    "raw,expected",
    [("1,85 m", 185), ("1.85m", 185), ("1,85\xa0m", 185), ("-", None), (None, None), ("m", None)],
)
def test_parse_height_cm(raw, expected) -> None:
    assert parse_height_cm(raw) == expected
