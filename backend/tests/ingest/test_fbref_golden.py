"""Golden tests against real recorded FBref pages (Primeira Liga 2022-23).

These convert the recon's MEDIUM-confidence assumptions into verified facts. The fixtures
are recorded by scripts/record_fbref_fixtures.py (needs Chrome + network) and kept local
(git-ignored: third-party data); when absent, these tests skip so the suite stays green.

Verified live findings (2026-07-06):
- The player cell is a <td data-stat="player" data-append-csv=...>; the row <th> is "ranker".
- The team column's data-stat is "team" (recon said "squad"; the adapter's squad-or-team
  fallback covers both).
- Primeira Liga pages do NOT carry xg/npxg/xa/xg_assist, progressive_passes,
  progressive_carries, or aerials_won(_pct) — those columns are Big-5-only on FBref
  (xg_assist_net exists in passing but every cell is empty). The adapter's mappings for
  them stay; the fields are simply None for leagues without the columns.
"""

import pathlib

import pytest

from app.ingest.fbref_parse import parse_stat_table

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "fbref" / "real"

# Which data-stat keys must be present on each recorded page (verified against real HTML).
REQUIRED_KEYS = {
    "standard": {"minutes", "goals", "assists", "position", "team"},
    "passing": {"assisted_shots", "passes_completed", "passes_pct", "team"},
    "gca": {"sca", "gca", "team"},
    "possession": {"carries", "touches", "take_ons", "team"},
    "defense": {"tackles", "interceptions", "team"},
    "misc": {"fouls", "cards_yellow", "cards_red", "team"},
}


def _fixture(stat_type: str) -> pathlib.Path:
    return FIXTURES / f"por_2022_{stat_type}.html"


@pytest.mark.parametrize("stat_type,keys", REQUIRED_KEYS.items())
def test_recorded_page_parses_and_has_flagged_keys(stat_type: str, keys: set[str]) -> None:
    path = _fixture(stat_type)
    if not path.exists():
        pytest.skip(f"real fixture {path.name} not recorded (run scripts/record_fbref_fixtures.py)")
    rows = parse_stat_table(path.read_bytes(), stat_type)
    assert rows, f"{stat_type}: parsed zero players from a real page"
    # At least one player must expose each required key (they're sparse per-row, so union).
    seen = set().union(*(set(row) for row in rows))
    missing = keys - seen
    assert not missing, f"{stat_type}: recon-flagged data-stats missing on real page: {missing}"


def test_standard_page_has_full_league_of_players() -> None:
    path = _fixture("standard")
    if not path.exists():
        pytest.skip("real fixture not recorded (run scripts/record_fbref_fixtures.py)")
    rows = parse_stat_table(path.read_bytes(), "standard")
    # 18-team league season: hundreds of player-team stints, every row identified.
    assert len(rows) > 400
    assert all(row["fbref_id"] for row in rows)
    assert any(row.get("minutes", "").replace(",", "").isdigit() for row in rows)
