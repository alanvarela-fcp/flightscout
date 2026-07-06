from datetime import date

import pytest

from app.ingest.normalize import map_position, parse_season, season_end_date, season_label


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2223", (2022, "2022-2023")),
        ("2022-2023", (2022, "2022-2023")),
        ("2022-23", (2022, "2022-2023")),
        (2022, (2022, "2022-2023")),
        ("1718", (2017, "2017-2018")),
        ("9899", (1998, "1998-1999")),
    ],
)
def test_parse_season(value, expected) -> None:
    assert parse_season(value) == expected


def test_parse_season_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        parse_season("not-a-season")


def test_season_label() -> None:
    assert season_label(2022) == "2022-2023"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("GK", ("GK", True)),
        ("DF", ("DF", False)),
        ("MF,FW", ("MF", False)),
        ("FW,MF", ("FW", False)),
        ("DF,MF", ("DF", False)),
        (None, (None, False)),
        ("", (None, False)),
    ],
)
def test_map_position(raw, expected) -> None:
    assert map_position(raw) == expected


def test_season_end_date() -> None:
    assert season_end_date(2022, 5) == date(2023, 5, 28)
