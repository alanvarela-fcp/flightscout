from app.ingest.fbref_parse import parse_stat_table

# Synthetic FBref-shaped HTML: an UN-commented standard table (John Doe with data-append-csv,
# TWO rows for a mid-season transfer: Benfica then Porto) and a COMMENT-WRAPPED gca table
# (Jane Roe, id only via href — no data-append-csv).
SAMPLE = """
<html><body>
<div id="div_stats_standard">
<table id="stats_standard"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="position">MF</td><td data-stat="nationality">por POR</td>
<td data-stat="age">21-100</td><td data-stat="squad">Benfica</td>
<td data-stat="birth_year">2002</td>
<td data-stat="minutes">1,710</td><td data-stat="goals">5</td>
<td data-stat="progressive_passes">120</td></tr>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="squad">Porto</td><td data-stat="minutes">300</td></tr>
<tr class="thead"><th>spacer</th></tr>
</tbody></table>
</div>
<!--
<div id="div_stats_gca">
<table id="stats_gca"><tbody>
<tr><th scope="row" data-stat="player">
<a href="/en/players/bbbb2222/Jane-Roe">Jane Roe</a></th>
<td data-stat="sca">40</td><td data-stat="gca">6</td></tr>
</tbody></table>
</div>
-->
</body></html>
"""


def _by_id(rows):
    out = {}
    for r in rows:
        out.setdefault(r["fbref_id"], []).append(r)
    return out


def test_parses_uncommented_standard_table() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    by_id = _by_id(rows)
    assert set(by_id) == {"aaaa1111"}
    benfica_row = next(r for r in by_id["aaaa1111"] if r.get("squad") == "Benfica")
    assert benfica_row["player"] == "John Doe"
    assert benfica_row["position"] == "MF"
    assert benfica_row["minutes"] == "1,710"
    assert benfica_row["goals"] == "5"
    assert benfica_row["progressive_passes"] == "120"
    assert benfica_row["birth_year"] == "2002"


def test_mid_season_transfer_rows_are_both_preserved() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    john_rows = [r for r in rows if r["fbref_id"] == "aaaa1111"]
    assert len(john_rows) == 2
    squads = {r.get("squad") for r in john_rows}
    assert squads == {"Benfica", "Porto"}


def test_parses_comment_wrapped_gca_table_and_href_id_fallback() -> None:
    rows = parse_stat_table(SAMPLE, "gca")
    assert [r["fbref_id"] for r in rows] == ["bbbb2222"]
    assert rows[0]["sca"] == "40"
    assert rows[0]["gca"] == "6"


def test_missing_table_returns_empty() -> None:
    assert parse_stat_table(SAMPLE, "defense") == []


def test_accepts_bytes() -> None:
    rows = parse_stat_table(SAMPLE.encode("utf-8"), "standard")
    assert any(r["fbref_id"] == "aaaa1111" for r in rows)


def test_skips_spacer_rows_without_player_cell() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    assert len(rows) == 2  # John's two squad rows; the class="thead" spacer is ignored
