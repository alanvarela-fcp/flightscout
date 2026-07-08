import json
from datetime import date

from app.ingest.tm_json import (
    TmTransfer,
    TmValuation,
    parse_market_value_history,
    parse_transfer_history,
)

MV_STRING_STYLE = json.dumps(
    {
        "list": [
            {"datum_mw": "Dec 20, 2004", "mw": "€3.00m", "verein": "FC Barcelona B", "age": 17},
            {"datum_mw": "Feb 6, 2026", "mw": "€15.00m", "verein": "Inter Miami CF", "age": 38},
            {"datum_mw": "-", "mw": "€1.00m", "verein": "X"},  # unparseable date -> skipped
            {"datum_mw": "Jan 1, 2010", "mw": "-", "verein": "Y"},  # unparseable value -> skipped
        ]
    }
)

MV_NUMERIC_Y_STYLE = json.dumps(
    {"list": [{"datum_mw": "2004-12-20", "y": 3000000, "mw": "€3.00m", "verein": "Barça B"}]}
)

TRANSFERS = json.dumps(
    {
        "transfers": [
            {
                "date": "Jul 1, 2023",
                "from": {"clubName": "Benfica"},
                "to": {"clubName": "FC Porto"},
                "fee": "€12.50m",
                "season": "23/24",
                "upcoming": False,
            },
            {
                "date": "Jan 15, 2022",
                "from": {"clubName": "Benfica B"},
                "to": {"clubName": "Rio Ave"},
                "fee": "End of loan",
                "season": "21/22",
                "upcoming": False,
            },
        ]
    }
)


def test_parse_market_value_history_string_style() -> None:
    points = parse_market_value_history(MV_STRING_STYLE)
    assert points == [
        TmValuation(date(2004, 12, 20), 3_000_000, "FC Barcelona B"),
        TmValuation(date(2026, 2, 6), 15_000_000, "Inter Miami CF"),
    ]


def test_parse_market_value_history_prefers_numeric_y() -> None:
    points = parse_market_value_history(MV_NUMERIC_Y_STYLE)
    assert points == [TmValuation(date(2004, 12, 20), 3_000_000, "Barça B")]


def test_parse_market_value_history_empty_or_missing_list() -> None:
    assert parse_market_value_history(json.dumps({})) == []
    assert parse_market_value_history(json.dumps({"list": []})) == []


def test_parse_transfer_history() -> None:
    transfers = parse_transfer_history(TRANSFERS)
    assert transfers[0] == TmTransfer(
        transfer_date=date(2023, 7, 1),
        from_club="Benfica",
        to_club="FC Porto",
        fee_raw="€12.50m",
        fee_eur=12_500_000,
        is_loan=False,
        season="23/24",
        upcoming=False,
    )
    assert transfers[1].is_loan is True
    assert transfers[1].fee_eur is None
