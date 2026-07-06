from app.ingest.fbref_parse import parse_stat_table

# Synthetic FBref-shaped HTML: an UN-commented standard table (John Doe with data-append-csv)
# and a COMMENT-WRAPPED gca table (Jane Roe, id only via href — no data-append-csv).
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


def test_parses_uncommented_standard_table() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    assert set(rows) == {"aaaa1111"}
    john = rows["aaaa1111"]
    assert john["player"] == "John Doe"
    assert john["position"] == "MF"
    assert john["minutes"] == "1,710"
    assert john["goals"] == "5"
    assert john["progressive_passes"] == "120"
    assert john["birth_year"] == "2002"


def test_parses_comment_wrapped_gca_table_and_href_id_fallback() -> None:
    rows = parse_stat_table(SAMPLE, "gca")
    assert set(rows) == {"bbbb2222"}  # id recovered from href, no data-append-csv
    assert rows["bbbb2222"]["sca"] == "40"
    assert rows["bbbb2222"]["gca"] == "6"


def test_missing_table_returns_empty() -> None:
    assert parse_stat_table(SAMPLE, "defense") == {}


def test_accepts_bytes() -> None:
    rows = parse_stat_table(SAMPLE.encode("utf-8"), "standard")
    assert "aaaa1111" in rows


def test_skips_spacer_rows_without_player_cell() -> None:
    rows = parse_stat_table(SAMPLE, "standard")
    assert len(rows) == 1  # the class="thead" spacer row is ignored
