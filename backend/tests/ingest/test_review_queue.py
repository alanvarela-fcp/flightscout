import csv

from app.ingest.entity_resolution import (
    AUTO_ACCEPTED,
    PENDING_REVIEW,
    UNMATCHED,
    PlayerMatch,
)
from app.ingest.review_queue import export_review_queue


def _matches():
    return [
        PlayerMatch("f1", 10, 0.98, AUTO_ACCEPTED, "Bernardo Silva", "Bernardo Silva"),
        PlayerMatch("f2", 20, 0.82, PENDING_REVIEW, "Kevin De Bruyne", "Kevin Bruyne"),
        PlayerMatch("f3", None, 0.40, UNMATCHED, "Obscure Player", None),
    ]


def test_export_writes_only_review_and_unmatched(tmp_path) -> None:
    out = tmp_path / "review.csv"
    count = export_review_queue(_matches(), out)
    assert count == 2  # the auto-accepted row is excluded
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["fbref_id"] for r in rows] == ["f2", "f3"]
    assert rows[0]["status"] == "pending_review"
    assert rows[0]["tm_player_id"] == "20"
    assert rows[1]["status"] == "unmatched"
    assert rows[1]["tm_player_id"] == ""  # None -> empty cell


def test_header_columns(tmp_path) -> None:
    out = tmp_path / "review.csv"
    export_review_queue(_matches(), out)
    header = out.open(encoding="utf-8").readline().strip()
    assert header == "fbref_id,fbref_name,status,confidence,tm_player_id,tm_name"


def test_empty_when_all_auto_accepted(tmp_path) -> None:
    out = tmp_path / "review.csv"
    only_auto = [PlayerMatch("f1", 10, 0.99, AUTO_ACCEPTED, "A", "A")]
    count = export_review_queue(only_auto, out)
    assert count == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert rows == []  # header only, no data rows
