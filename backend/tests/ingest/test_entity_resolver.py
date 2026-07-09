from app.ingest.entity_resolution import (
    AUTO_ACCEPTED,
    PENDING_REVIEW,
    UNMATCHED,
    FbrefIdentity,
    TmIdentity,
    resolve,
)


def _f(fid, name, year):
    return FbrefIdentity(fid, name, year, name)


def _t(tid, name, year):
    return TmIdentity(tid, (name,), year, name)


def test_clean_one_to_one_auto_accepts() -> None:
    fbref = [_f("f1", "bernardo silva", 1994), _f("f2", "ruben dias", 1997)]
    tm = [_t(10, "bernardo silva", 1994), _t(20, "ruben dias", 1997)]
    matches = {m.fbref_id: m for m in resolve(fbref, tm)}
    assert matches["f1"].status == AUTO_ACCEPTED and matches["f1"].tm_player_id == 10
    assert matches["f2"].status == AUTO_ACCEPTED and matches["f2"].tm_player_id == 20


def test_unmatched_when_no_tm_candidate_clears_review() -> None:
    fbref = [_f("f1", "unknown player", 1990)]
    tm = [_t(10, "completely different", 1990)]  # name mismatch -> low score
    match = resolve(fbref, tm)[0]
    assert match.status == UNMATCHED
    assert match.tm_player_id is None
    assert match.fbref_id == "f1"  # still present, not dropped


def test_ambiguous_two_equal_candidates_go_to_review() -> None:
    # Two TM "Danilo 1991" both match one FBref "Danilo 1991" equally -> ambiguous, review.
    fbref = [_f("f1", "danilo", 1991)]
    tm = [_t(10, "danilo", 1991), _t(20, "danilo", 1991)]
    match = resolve(fbref, tm)[0]
    assert match.status == PENDING_REVIEW
    assert match.tm_player_id in {10, 20}  # best candidate attached for the reviewer


def test_greedy_one_to_one_prevents_double_assignment() -> None:
    # Both FBref players score in the auto band for the SAME TM #10 (f_strong 1.0,
    # f_weak "joao silva jr" ~0.92). Greedy gives #10 to the stronger; the other,
    # which would otherwise auto-accept, is demoted to review — never double-assigned.
    fbref = [_f("f_strong", "joao silva", 2000), _f("f_weak", "joao silva jr", 2000)]
    tm = [_t(10, "joao silva", 2000)]
    matches = {m.fbref_id: m for m in resolve(fbref, tm)}
    assert matches["f_strong"].status == AUTO_ACCEPTED and matches["f_strong"].tm_player_id == 10
    assert matches["f_weak"].status == PENDING_REVIEW  # TM #10 already taken by f_strong
    assert matches["f_weak"].tm_player_id == 10  # still surfaced as the candidate to review


def test_review_band_between_thresholds() -> None:
    # Partial-name overlap ("danilo pereira" vs "danilo") + exact year:
    # name_sim ~0.6 -> 0.6*0.6 + 0.4 = 0.76, squarely in the [0.70, 0.90) review band.
    fbref = [_f("f1", "danilo pereira", 1991)]
    tm = [_t(10, "danilo", 1991)]
    match = resolve(fbref, tm)[0]
    assert match.status == PENDING_REVIEW  # not auto (name too partial), not unmatched
    assert match.tm_player_id == 10


def test_every_fbref_player_appears_exactly_once() -> None:
    fbref = [_f("f1", "a a", 2000), _f("f2", "b b", 2001), _f("f3", "c c", 2002)]
    tm = [_t(10, "a a", 2000)]
    result = resolve(fbref, tm)
    assert sorted(m.fbref_id for m in result) == ["f1", "f2", "f3"]


def test_resolve_with_no_tm_candidates_marks_all_unmatched() -> None:
    fbref = [_f("f1", "bernardo silva", 1994), _f("f2", "ruben dias", 1997)]
    result = resolve(fbref, [])
    assert all(m.status == UNMATCHED and m.tm_player_id is None for m in result)
    assert sorted(m.fbref_id for m in result) == ["f1", "f2"]


def test_resolution_is_deterministic_under_input_reordering() -> None:
    fa = _f("fa", "joao silva", 2000)
    fb = _f("fb", "joao silva", 2000)  # identical -> contest the same TM #10
    tm = [_t(10, "joao silva", 2000)]
    a = {m.fbref_id: (m.status, m.tm_player_id) for m in resolve([fa, fb], tm)}
    b = {m.fbref_id: (m.status, m.tm_player_id) for m in resolve([fb, fa], tm)}
    assert a == b  # outcome must not depend on input order
