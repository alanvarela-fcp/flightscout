"""Golden tests against real recorded TM pages. Skip when fixtures are absent."""

import pathlib

import pytest

from app.ingest.tm_json import parse_market_value_history, parse_transfer_history
from app.ingest.tm_parse import parse_club_squad, parse_competition_clubs, parse_player_profile

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "transfermarkt" / "real"


def _read(name: str) -> bytes:
    path = FIXTURES / name
    if not path.exists():
        pytest.skip(f"real TM fixture {name} not recorded (run scripts.record_tm_fixtures)")
    return path.read_bytes()


def test_competition_page_parses_full_league() -> None:
    clubs = parse_competition_clubs(_read("por_2022_competition.html"))
    assert len(clubs) == 18  # Primeira Liga 2022-23 had 18 clubs
    assert all(c.tm_club_id > 0 and c.name for c in clubs)


def test_squad_page_parses_players_with_identities() -> None:
    squad = parse_club_squad(_read("club_2022_squad.html"))
    assert len(squad) >= 20
    with_dob = [p for p in squad if p.date_of_birth is not None]
    assert len(with_dob) >= len(squad) - 2  # DOB is the key ER field; near-universal
    assert all(p.tm_player_id > 0 and p.name for p in squad)


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_profile_parses_identity_fields(tag: str) -> None:
    profile = parse_player_profile(_read(f"{tag}_profile.html"), 0)
    assert profile is not None
    assert profile.name
    assert profile.full_name is not None  # captured via "Name in home country:" fallback
    assert profile.date_of_birth is not None
    assert profile.citizenship  # at least one nationality
    assert profile.position_main


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_market_value_history_parses_points(tag: str) -> None:
    points = parse_market_value_history(_read(f"{tag}_market_value.json"))
    assert points, "a Primeira Liga first-team player should have valuation history"
    assert all(p.value_eur > 0 for p in points)
    dates = [p.valuation_date for p in points]
    assert dates == sorted(dates)  # TM serves the series chronologically


@pytest.mark.parametrize("tag", ["p1", "p2"])
def test_transfer_history_parses(tag: str) -> None:
    transfers = parse_transfer_history(_read(f"{tag}_transfers.json"))
    assert isinstance(transfers, list)  # may legitimately be short for a youth player
