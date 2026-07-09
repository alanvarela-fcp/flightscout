import app.models  # noqa: F401  (registers all models on Base.metadata)
from app.models.base import Base


def test_all_expected_tables_registered() -> None:
    assert set(Base.metadata.tables) == {
        "leagues",
        "clubs",
        "players",
        "player_season_stats",
        "market_valuations",
        "transfers",
        "injuries_availability",
        "snapshots",
        "ingest_progress",
        "entity_matches",
    }


def test_stat_columns_are_nullable() -> None:
    cols = Base.metadata.tables["player_season_stats"].columns
    for name in ["minutes", "xg", "npxg", "progressive_passes", "tackles", "aerials_won_pct"]:
        assert cols[name].nullable is True


def test_valuation_has_reference_and_retrieval_metadata() -> None:
    cols = Base.metadata.tables["market_valuations"].columns
    assert "valuation_date" in cols  # the period it refers to
    assert "retrieved_at" in cols and "snapshot_id" in cols and "source" in cols


def test_player_has_goalkeeper_flag() -> None:
    assert "is_goalkeeper" in Base.metadata.tables["players"].columns


def test_player_season_stats_has_xag() -> None:
    cols = Base.metadata.tables["player_season_stats"].columns
    assert "xag" in cols
    assert cols["xag"].nullable is True
