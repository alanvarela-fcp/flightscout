# FlightScout Phase 1 — Sub-plan 4: Entity Resolution (FBref ↔ Transfermarkt) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Match FBref players to Transfermarkt players with a confidence score, auto-accepting high-confidence pairs, queueing the uncertain ones for human review, and leaving the rest unmatched (FBref-only) — never silently dropping a player.

**Architecture:** Pure deterministic logic over the typed records the adapters already produce (`FbrefPlayerSeason`, `TmSquadPlayer`) — no network, no DB, no fixtures. Small identity value-objects (normalized name + birth year) are built from each source; a scorer combines normalized-name similarity (rapidfuzz) with birth-year agreement; a resolver scores every FBref×TM pair (trivial at league-season scale), assigns matches greedily one-to-one with deterministic tie-breaks, and bands each FBref player into auto-accepted / pending-review / unmatched by the spec thresholds. A CSV exporter writes the review queue. Persistence into the `entity_matches` table is the loader's job (sub-plan 5); this sub-plan produces the in-memory result + the CSV.

**Tech Stack:** Python 3.11, unidecode (name transliteration), rapidfuzz (fuzzy string similarity), pytest. Run all backend commands with `uv run …` from `backend/`.

## Global Constraints

- Python 3.11+, full type hints; `ruff` clean (`select = ["E","F","I","UP","B"]`, line-length 100) — run `uv run ruff check .` before every commit.
- Conventional Commits; every commit body ends with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- `make test` must pass **without Docker, Chrome, or network** — every task here is pure Python over synthetic records.
- Entity-resolution thresholds (spec, verbatim): auto-accept ≥ **0.90**; **0.70**–0.90 → review queue; < 0.70 → unmatched (FBref-only).
- Never silently drop unmatched players — they must appear in the resolution result (status `unmatched`) and in the CSV review queue.
- Matching is **birth-year-level**, not exact-DOB: FBref stat pages expose only `birth_year`; TM exposes full `date_of_birth` (we compare its `.year`). This is a documented v1 fidelity reduction.
- Nationality and club-season overlap are **deferred soft signals** in v1 (FBref encodes nationality as a 3-letter code, TM as a country name — a reliable comparison needs a country dataset out of scope here). The v1 scorer uses normalized name + birth year, with a greedy one-to-one assignment and an ambiguity margin to suppress unsafe auto-accepts. Documented as a known limitation; sub-plan 5 may feed club-season alignment as a future tiebreaker.

**Repo:** `<repo>`. Backend root: `backend/`.

## Input record shapes (already built, for reference)

- `app.ingest.fbref.FbrefPlayerSeason`: `fbref_id: str`, `player_name: str | None`, `birth_year: int | None`, `nationality: str | None`, `team: str | None`, … (per player-team stint).
- `app.ingest.tm_parse.TmSquadPlayer`: `tm_player_id: int`, `name: str`, `date_of_birth: date | None`, `nationalities: list[str]`, … (per club-season roster entry).

---

### Task 1: Dependencies + name normalization (`names.py`)

**Files:**
- Modify: `backend/pyproject.toml` (add unidecode, rapidfuzz)
- Create: `backend/app/ingest/names.py`
- Test: `backend/tests/ingest/test_names.py`

**Interfaces:**
- Produces: `normalize_name(raw: str | None) -> str` — transliterated, casefolded, punctuation-stripped, "Last, First" reordered, whitespace-collapsed; `""` for empty/None. Tasks 2–3 consume it.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_names.py`:

```python
import pytest

from app.ingest.names import normalize_name


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Bernardo Silva", "bernardo silva"),
        ("Bernardo  Silva", "bernardo silva"),  # collapse whitespace
        ("Rúben Dias", "ruben dias"),  # diacritics transliterated
        ("Odysseas Vlachodimos", "odysseas vlachodimos"),
        ("Silva, Bernardo", "bernardo silva"),  # "Last, First" reorder
        ("O'Brien", "obrien"),  # apostrophe stripped, no split
        ("Kevin De Bruyne", "kevin de bruyne"),
        ("Cristiano Ronaldo dos Santos", "cristiano ronaldo dos santos"),
        ("N'Golo Kanté", "ngolo kante"),
        ("  João   ", "joao"),
        ("", ""),
        (None, ""),
        ("Jr., Vinícius", "vinicius jr"),  # comma reorder + diacritics + dot strip
    ],
)
def test_normalize_name(raw, expected) -> None:
    assert normalize_name(raw) == expected
```

- [ ] **Step 2: Run to verify it fails**

Run (from `backend/`): `uv run pytest tests/ingest/test_names.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.names'`.

- [ ] **Step 3: Add the dependencies** — in `backend/pyproject.toml` `[project].dependencies`, add:

```toml
    "unidecode>=1.3",
    "rapidfuzz>=3.0",
```
Then run `uv sync` from `backend/`.

- [ ] **Step 4: Implement** — `backend/app/ingest/names.py`:

```python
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
```

- [ ] **Step 5: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_names.py -q`
Expected: all pass. (Trace the tricky ones: `"Jr., Vinícius"` → unidecode `"Jr., Vinicius"` → comma-split → `"Vinicius Jr."` → strip dot → `"Vinicius Jr"` → `"vinicius jr"`.)

- [ ] **Step 6: Lint + commit**

```bash
uv run ruff check .
git add backend/pyproject.toml backend/uv.lock backend/app/ingest/names.py backend/tests/ingest/test_names.py
git commit -m "feat: add name normalization and matching deps" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: Identities + pair scorer (`entity_resolution.py`, part 1)

**Files:**
- Create: `backend/app/ingest/entity_resolution.py`
- Test: `backend/tests/ingest/test_entity_scoring.py`

**Interfaces:**
- Consumes: `normalize_name` (Task 1); `FbrefPlayerSeason` (`app.ingest.fbref`); `TmSquadPlayer` (`app.ingest.tm_parse`).
- Produces: frozen dataclasses `FbrefIdentity(fbref_id: str, normalized_name: str, birth_year: int | None, raw_name: str | None)` and `TmIdentity(tm_player_id: int, normalized_names: tuple[str, ...], birth_year: int | None, raw_name: str | None)`; constructors `fbref_identity(rec: FbrefPlayerSeason) -> FbrefIdentity` and `tm_identity(player: TmSquadPlayer, extra_names: tuple[str, ...] = ()) -> TmIdentity`; `score_pair(f: FbrefIdentity, t: TmIdentity) -> float` (0–1). Task 3 consumes all of these.

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_entity_scoring.py`:

```python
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
    assert score_pair(f, t) == 0.6  # can't confirm year -> name-only, never auto-accept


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
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_entity_scoring.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.entity_resolution'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/entity_resolution.py`:

```python
"""Entity resolution: match FBref players to Transfermarkt players by name + birth year.

v1 signals: normalized-name similarity (rapidfuzz token_sort_ratio) + birth-year agreement.
FBref exposes only birth_year, so matching is year-level. Nationality/club-season overlap
are deferred (documented). Scoring is deliberately conservative: without a confirmed birth
year, even a perfect name cannot reach the auto-accept band.
"""

from dataclasses import dataclass

from rapidfuzz import fuzz

from app.ingest.fbref import FbrefPlayerSeason
from app.ingest.names import normalize_name
from app.ingest.tm_parse import TmSquadPlayer

_NAME_WEIGHT = 0.6
_YEAR_WEIGHT = 0.4


@dataclass(frozen=True, slots=True)
class FbrefIdentity:
    fbref_id: str
    normalized_name: str
    birth_year: int | None
    raw_name: str | None


@dataclass(frozen=True, slots=True)
class TmIdentity:
    tm_player_id: int
    normalized_names: tuple[str, ...]
    birth_year: int | None
    raw_name: str | None


def fbref_identity(rec: FbrefPlayerSeason) -> FbrefIdentity:
    return FbrefIdentity(
        fbref_id=rec.fbref_id,
        normalized_name=normalize_name(rec.player_name),
        birth_year=rec.birth_year,
        raw_name=rec.player_name,
    )


def tm_identity(player: TmSquadPlayer, extra_names: tuple[str, ...] = ()) -> TmIdentity:
    names = [normalize_name(player.name), *(normalize_name(n) for n in extra_names)]
    unique_names = tuple(dict.fromkeys(n for n in names if n))  # dedup, drop empties, keep order
    return TmIdentity(
        tm_player_id=player.tm_player_id,
        normalized_names=unique_names,
        birth_year=player.date_of_birth.year if player.date_of_birth else None,
        raw_name=player.name,
    )


def _name_similarity(fbref_name: str, tm_names: tuple[str, ...]) -> float:
    if not fbref_name or not tm_names:
        return 0.0
    return max(fuzz.token_sort_ratio(fbref_name, tm_name) for tm_name in tm_names) / 100.0


def score_pair(f: FbrefIdentity, t: TmIdentity) -> float:
    """Confidence in [0,1] that f and t are the same player."""
    name_sim = _name_similarity(f.normalized_name, t.normalized_names)
    if f.birth_year is None or t.birth_year is None:
        # Can't confirm birth year -> name-only, capped so it never auto-accepts.
        return round(_NAME_WEIGHT * name_sim, 4)
    year_match = 1.0 if f.birth_year == t.birth_year else 0.0
    return round(_NAME_WEIGHT * name_sim + _YEAR_WEIGHT * year_match, 4)
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_entity_scoring.py -q`
Expected: all pass. (If `test_close_name_plus_year_lands_in_auto_band` or the vinicius case is off by rounding, confirm rapidfuzz `token_sort_ratio` gives ≥ 83 for those pairs — 0.6*0.83+0.4 = 0.898 ≈ 0.90; the assertions use `>= 0.90` with realistic token overlap, so they should hold. Do NOT change the weights to force a pass; if a specific pair scores 0.89, adjust that test's expected band comment, not the formula.)

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/entity_resolution.py backend/tests/ingest/test_entity_scoring.py
git commit -m "feat: add entity identities and pair scorer" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Resolver — blocking, greedy one-to-one, banding (`entity_resolution.py`, part 2)

**Files:**
- Modify: `backend/app/ingest/entity_resolution.py`
- Test: `backend/tests/ingest/test_entity_resolver.py`

**Interfaces:**
- Consumes: identities + `score_pair` (Task 2).
- Produces: `MatchStatus` string constants (`AUTO_ACCEPTED="auto_accepted"`, `PENDING_REVIEW="pending_review"`, `UNMATCHED="unmatched"`); frozen dataclass `PlayerMatch(fbref_id: str, tm_player_id: int | None, confidence: float, status: str, fbref_name: str | None, tm_name: str | None)`; `resolve(fbref_identities: list[FbrefIdentity], tm_identities: list[TmIdentity], auto_threshold: float = 0.90, review_threshold: float = 0.70, margin: float = 0.05) -> list[PlayerMatch]`. The loader (sub-plan 5) and the CSV exporter (Task 4) consume `PlayerMatch`.

**Behavior:** Every FBref identity yields exactly one `PlayerMatch`. Auto-accept requires the best score ≥ `auto_threshold` AND the runner-up (for that FBref player) at least `margin` behind (ambiguity guard) AND the TM player not already taken by a higher-confidence auto-accept (greedy one-to-one). Scores in `[review_threshold, auto_threshold)` OR auto-band scores blocked by ambiguity/collision → `pending_review` (with the best candidate attached). Below `review_threshold` (or no TM candidates) → `unmatched` (`tm_player_id=None`).

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_entity_resolver.py`:

```python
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
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_entity_resolver.py -q`
Expected: FAIL — `ImportError: cannot import name 'resolve'`.

- [ ] **Step 3: Implement** — append to `backend/app/ingest/entity_resolution.py`:

```python

AUTO_ACCEPTED = "auto_accepted"
PENDING_REVIEW = "pending_review"
UNMATCHED = "unmatched"


@dataclass(frozen=True, slots=True)
class PlayerMatch:
    fbref_id: str
    tm_player_id: int | None
    confidence: float
    status: str
    fbref_name: str | None
    tm_name: str | None


@dataclass(frozen=True, slots=True)
class _Candidate:
    fbref: FbrefIdentity
    tm: TmIdentity
    score: float
    runner_up: float  # best OTHER score for this fbref player (ambiguity guard)


def _rank_candidates(
    fbref_identities: list[FbrefIdentity], tm_identities: list[TmIdentity]
) -> dict[str, _Candidate]:
    best: dict[str, _Candidate] = {}
    for f in fbref_identities:
        scored = sorted(
            ((score_pair(f, t), t) for t in tm_identities), key=lambda x: x[0], reverse=True
        )
        if not scored:
            continue
        top_score, top_tm = scored[0]
        runner_up = scored[1][0] if len(scored) > 1 else 0.0
        best[f.fbref_id] = _Candidate(f, top_tm, top_score, runner_up)
    return best


def resolve(
    fbref_identities: list[FbrefIdentity],
    tm_identities: list[TmIdentity],
    auto_threshold: float = 0.90,
    review_threshold: float = 0.70,
    margin: float = 0.05,
) -> list[PlayerMatch]:
    """One PlayerMatch per FBref identity. Greedy one-to-one auto-accept with an
    ambiguity margin; everything else falls to review or unmatched. Nothing is dropped."""
    candidates = _rank_candidates(fbref_identities, tm_identities)
    # Greedy: assign auto-accepts in descending confidence so the strongest claim wins a TM id.
    taken_tm: set[int] = set()
    auto: dict[str, int] = {}
    for fbref_id, cand in sorted(candidates.items(), key=lambda kv: kv[1].score, reverse=True):
        unambiguous = (cand.score - cand.runner_up) >= margin
        if (
            cand.score >= auto_threshold
            and unambiguous
            and cand.tm.tm_player_id not in taken_tm
        ):
            auto[fbref_id] = cand.tm.tm_player_id
            taken_tm.add(cand.tm.tm_player_id)

    matches: list[PlayerMatch] = []
    for f in fbref_identities:
        cand = candidates.get(f.fbref_id)
        if cand is None:  # no TM identities at all
            matches.append(PlayerMatch(f.fbref_id, None, 0.0, UNMATCHED, f.raw_name, None))
            continue
        if f.fbref_id in auto:
            status = AUTO_ACCEPTED
            tm_id: int | None = cand.tm.tm_player_id
            tm_name: str | None = cand.tm.raw_name
        elif cand.score >= review_threshold:
            status = PENDING_REVIEW
            tm_id = cand.tm.tm_player_id  # surface the best candidate for the reviewer
            tm_name = cand.tm.raw_name
        else:
            status = UNMATCHED
            tm_id = None
            tm_name = None
        matches.append(
            PlayerMatch(f.fbref_id, tm_id, cand.score, status, f.raw_name, tm_name)
        )
    return matches
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_entity_resolver.py -q`
Expected: all pass. (Trace `test_greedy_one_to_one_prevents_double_assignment`: f_strong "joao silva"/2000 vs TM#10 = 1.0; f_weak "joao silva junior"/2000 vs TM#10 = 0.6*token_sort("joao silva junior","joao silva")+0.4 ≈ 0.6*0.8+0.4 = 0.88 < 0.90, so f_weak wouldn't auto-accept anyway — but even if it scored ≥0.90, the greedy loop assigns TM#10 to f_strong first and f_weak is demoted. Both branches yield PENDING_REVIEW for f_weak with tm_player_id=10.)

- [ ] **Step 5: Lint + commit**

```bash
uv run ruff check .
git add backend/app/ingest/entity_resolution.py backend/tests/ingest/test_entity_resolver.py
git commit -m "feat: add entity resolver with greedy one-to-one banding" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Review-queue CSV export (`review_queue.py`)

**Files:**
- Create: `backend/app/ingest/review_queue.py`
- Test: `backend/tests/ingest/test_review_queue.py`

**Interfaces:**
- Consumes: `PlayerMatch`, `MatchStatus` constants (Task 3).
- Produces: `export_review_queue(matches: Iterable[PlayerMatch], path: Path) -> int` — writes a CSV of only the `pending_review` and `unmatched` rows (the ones needing a human), returns the row count written. Columns: `fbref_id, fbref_name, status, confidence, tm_player_id, tm_name`. Auto-accepted rows are excluded (they need no review).

- [ ] **Step 1: Write the failing test** — `backend/tests/ingest/test_review_queue.py`:

```python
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
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/ingest/test_review_queue.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.ingest.review_queue'`.

- [ ] **Step 3: Implement** — `backend/app/ingest/review_queue.py`:

```python
"""Export the entity-resolution review queue (pending + unmatched) to CSV for manual review."""

import csv
from collections.abc import Iterable
from pathlib import Path

from app.ingest.entity_resolution import AUTO_ACCEPTED, PlayerMatch

_HEADER = ["fbref_id", "fbref_name", "status", "confidence", "tm_player_id", "tm_name"]


def export_review_queue(matches: Iterable[PlayerMatch], path: Path) -> int:
    """Write the rows a human must review (everything except auto-accepted). Returns row count."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(_HEADER)
        for m in matches:
            if m.status == AUTO_ACCEPTED:
                continue
            writer.writerow(
                [
                    m.fbref_id,
                    m.fbref_name or "",
                    m.status,
                    f"{m.confidence:.4f}",
                    "" if m.tm_player_id is None else m.tm_player_id,
                    m.tm_name or "",
                ]
            )
            written += 1
    return written
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/ingest/test_review_queue.py -q`
Expected: 3 passed.

- [ ] **Step 5: Run the whole suite + lint**

Run: `uv run pytest -q` → Expected: full suite green (Docker not required).
Run: `uv run ruff check .` → Expected: All checks passed!

- [ ] **Step 6: Commit**

```bash
git add backend/app/ingest/review_queue.py backend/tests/ingest/test_review_queue.py
git commit -m "feat: add entity-resolution review-queue csv export" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## End-of-sub-plan verification

| Check | Command | Expected |
|---|---|---|
| Full suite, no Docker/Chrome/network | `cd backend && uv run pytest -q` | all pass |
| Lint | `cd backend && uv run ruff check .` | All checks passed! |
| Name normalization | `uv run pytest tests/ingest/test_names.py -q` | pass |
| Scorer | `uv run pytest tests/ingest/test_entity_scoring.py -q` | pass |
| Resolver banding | `uv run pytest tests/ingest/test_entity_resolver.py -q` | pass |
| Review-queue CSV | `uv run pytest tests/ingest/test_review_queue.py -q` | pass |
| Conventional commits | `git log --oneline` | 4 `feat:` commits |

**Known limitations to state at close:** matching is birth-year-level (FBref exposes only `birth_year`), so two distinct same-name, same-birth-year players are a residual false-match risk — mitigated by the greedy one-to-one assignment + ambiguity margin (ambiguous pairs go to review, never auto). Nationality and club-season overlap are NOT used as scoring signals in v1 (FBref 3-letter code vs TM country name needs a country dataset; dual-nationality complicates it) — documented as deferred; sub-plan 5 may pass club-season alignment as a future tiebreaker. Persistence into the `entity_matches` table and wiring the review-queue CSV into the CLI are the loader's job (sub-plan 5). The resolver operates on identities the caller has already deduped/ scoped to a league-season; it does not itself fetch or scope.

## Note on scope / hand-off to sub-plan 5 (loader)

Sub-plan 5 will: dedup FBref stints → unique `FbrefIdentity` per player; build `TmIdentity` per TM squad player (optionally enriching `extra_names` from profiles — the `full_name`/"Name in home country" captured in sub-plan 3); call `resolve(...)` per league-season; persist each `PlayerMatch` into `entity_matches` (status/confidence/method); create/link `players` rows (matched → shared `players.id` carrying both `fbref_id` and `tm_player_id`; unmatched → FBref-only `players` row, no market data); and write the review-queue CSV. Carry-over loader notes accumulated across sub-plans 1–4 (cache-vs-refresh collision; one fetcher per sweep; `xag`/`birth_year` schema gaps; profile facts are retrieval-time-only; team NOT NULL; Transfer/Injury idempotency) must all be folded into the sub-plan 5 plan text.
