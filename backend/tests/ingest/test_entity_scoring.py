from datetime import date

from app.ingest.entity_resolution import (
    FbrefIdentity,
    TmIdentity,
    fbref_identity,
    score_pair,
    tm_identity,
)
from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.tm_parse import TmSquadPlayer


def test_fbref_identity_from_record() -> None:
    rec = FbrefPlayerSeason(
        fbref_id="abc123", league_code="POR-Primeira Liga", season_start_year=2022,
        player_name="Rúben Dias", birth_year=1997, nationality="pt POR",
    )
    ident = fbref_identity(rec)
    assert ident == FbrefIdentity("abc123", "ruben dias", 1997, "Rúben Dias")


def test_tm_identity_from_squad_player() -> None:
    player = TmSquadPlayer(
        tm_player_id=222, name="Rúben Dias", date_of_birth=date(1997, 5, 14),
        nationalities=["Portugal"],
    )
    ident = tm_identity(player, extra_names=("Rúben Santos Gato Alves Dias",))
    assert ident.tm_player_id == 222
    assert ident.birth_year == 1997
    assert "ruben dias" in ident.normalized_names
    assert "ruben santos gato alves dias" in ident.normalized_names


def test_perfect_name_and_birth_year_scores_1() -> None:
    f = FbrefIdentity("f", "bernardo silva", 1994, "Bernardo Silva")
    t = TmIdentity(1, ("bernardo silva",), 1994, "Bernardo Silva")
    assert score_pair(f, t) == 1.0


def test_same_name_different_birth_year_scores_low() -> None:
    f = FbrefIdentity("f", "danilo", 1991, "Danilo")
    t = TmIdentity(1, ("danilo",), 2001, "Danilo")
    # perfect name (0.6) + year mismatch (0.0) = 0.6 -> below review threshold
    assert score_pair(f, t) == 0.6


def test_missing_birth_year_caps_at_name_only() -> None:
    f = FbrefIdentity("f", "bernardo silva", None, "Bernardo Silva")
    t = TmIdentity(1, ("bernardo silva",), 1994, "Bernardo Silva")
    assert score_pair(f, t) == 0.75  # year unknown -> review band, reviewable, never auto-accepts


def test_year_unknown_scores_higher_than_year_contradiction() -> None:
    # "year unknown" (reviewable) must outrank "year contradicts" (unmatched).
    unknown = score_pair(
        FbrefIdentity("f", "bernardo silva", None, "Bernardo Silva"),
        TmIdentity(1, ("bernardo silva",), 1994, "Bernardo Silva"),
    )
    contradiction = score_pair(
        FbrefIdentity("f", "bernardo silva", 1990, "Bernardo Silva"),
        TmIdentity(1, ("bernardo silva",), 1994, "Bernardo Silva"),
    )
    assert unknown == 0.75 and contradiction == 0.6 and unknown > contradiction


def test_close_name_plus_year_lands_in_auto_band() -> None:
    f = FbrefIdentity("f", "gabriel martinelli", 2001, "Gabriel Martinelli")
    t = TmIdentity(1, ("gabriel martinelli silva",), 2001, "Gabriel Martinelli Silva")
    score = score_pair(f, t)
    assert 0.90 <= score <= 1.0  # strong token overlap + exact year


def test_best_name_wins_across_multiple_tm_names() -> None:
    f = FbrefIdentity("f", "vinicius junior", 2000, "Vinicius Junior")
    # one TM alias is a weak match, the other is exact; the scorer must take the best.
    t = TmIdentity(1, ("vinicius jose paixao de oliveira junior", "vinicius junior"), 2000, "Vini")
    assert score_pair(f, t) == 1.0  # exact-name alias + exact year
