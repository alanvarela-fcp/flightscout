from app.ingest.cache import CachedResponse
from app.ingest.fbref import FbrefAdapter, FbrefPlayerSeason
from app.ingest.fbref_urls import player_season_stats_url
from app.ingest.leagues import get_league

LEAGUE = get_league("POR-Primeira Liga")

# John Doe transfers mid-season: Benfica row + Porto row in standard; his passing/gca rows
# exist for the Benfica stint only. Jane Roe plays only for Porto. Real FBref pages carry the
# squad cell on every table, so the synthetic fixtures do too.
_STANDARD = """
<table id="stats_standard"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="position">MF</td><td data-stat="nationality">por POR</td>
<td data-stat="squad">Benfica</td><td data-stat="birth_year">2002</td>
<td data-stat="minutes">1,710</td><td data-stat="games_starts">18</td>
<td data-stat="goals">5</td><td data-stat="assists">3</td>
<td data-stat="xg">4.2</td><td data-stat="npxg">3.1</td>
<td data-stat="cards_yellow">4</td><td data-stat="cards_red">0</td></tr>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="position">MF</td><td data-stat="squad">Porto</td>
<td data-stat="minutes">300</td><td data-stat="goals">1</td></tr>
<tr><th scope="row" data-stat="player" data-append-csv="bbbb2222">
<a href="/en/players/bbbb2222/Jane-Roe">Jane Roe</a></th>
<td data-stat="position">FW</td><td data-stat="squad">Porto</td>
<td data-stat="minutes">900</td><td data-stat="goals">9</td></tr>
<tr><th scope="row" data-stat="player" data-append-csv="cccc3333">
<a href="/en/players/cccc3333/No-Team">No Team</a></th>
<td data-stat="position">DF</td>
<td data-stat="minutes">450</td><td data-stat="goals">0</td></tr>
</tbody></table>
"""
_PASSING = """
<table id="stats_passing"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="squad">Benfica</td>
<td data-stat="xa">2.8</td><td data-stat="xg_assist">3.0</td>
<td data-stat="assisted_shots">30</td><td data-stat="progressive_passes">120</td></tr>
</tbody></table>
"""
_GCA = """
<table id="stats_gca"><tbody>
<tr><th scope="row" data-stat="player" data-append-csv="aaaa1111">
<a href="/en/players/aaaa1111/John-Doe">John Doe</a></th>
<td data-stat="squad">Benfica</td>
<td data-stat="sca">40</td><td data-stat="gca">6</td></tr>
</tbody></table>
"""


class _FakeFetcher:
    """Serves per-stat-type HTML keyed by the stat_type embedded in the requested URL."""

    def __init__(self, league, season_start_year):
        from app.ingest.fbref_urls import STAT_TYPES

        self._by_url = {}
        empty = "<html><body></body></html>"
        bodies = {"standard": _STANDARD, "passing": _PASSING, "gca": _GCA}
        for st in STAT_TYPES:
            url = player_season_stats_url(league, season_start_year, st)
            self._by_url[url] = f"<html><body>{bodies.get(st, empty)}</body></html>"

    def fetch(self, url: str) -> CachedResponse:
        return CachedResponse(
            content=self._by_url[url].encode("utf-8"),
            url=url,
            fetched_at="2026-07-06T00:00:00Z",
            status=200,
            source="fbref",
        )


def _records():
    adapter = FbrefAdapter(_FakeFetcher(LEAGUE, 2022))
    return adapter.read_player_season(LEAGUE, 2022)


def test_one_record_per_player_team_stint() -> None:
    records = _records()
    keys = {(r.fbref_id, r.team) for r in records}
    assert keys == {("aaaa1111", "Benfica"), ("aaaa1111", "Porto"), ("bbbb2222", "Porto")}


def test_advanced_stats_attach_to_the_right_stint() -> None:
    records = {(r.fbref_id, r.team): r for r in _records()}
    john_benfica = records[("aaaa1111", "Benfica")]
    assert isinstance(john_benfica, FbrefPlayerSeason)
    assert john_benfica.player_name == "John Doe"
    assert john_benfica.position == "MF"
    assert john_benfica.birth_year == 2002
    assert john_benfica.minutes == 1710  # comma stripped
    assert john_benfica.starts == 18
    assert john_benfica.goals == 5
    assert john_benfica.xg == 4.2
    assert john_benfica.xa == 2.8
    assert john_benfica.xag == 3.0
    assert john_benfica.key_passes == 30
    assert john_benfica.progressive_passes == 120
    assert john_benfica.sca == 40.0
    assert john_benfica.gca == 6.0
    assert john_benfica.league_code == "POR-Primeira Liga"
    assert john_benfica.season_start_year == 2022

    john_porto = records[("aaaa1111", "Porto")]
    assert john_porto.minutes == 300
    assert john_porto.goals == 1
    assert john_porto.sca is None  # gca row belongs to the Benfica stint
    assert john_porto.xa is None
    assert john_porto.progressive_passes is None


def test_player_absent_from_advanced_tables_has_null_advanced_fields() -> None:
    records = {(r.fbref_id, r.team): r for r in _records()}
    jane = records[("bbbb2222", "Porto")]
    assert jane.minutes == 900
    assert jane.goals == 9
    assert jane.sca is None
    assert jane.progressive_passes is None
    assert jane.xag is None


def test_ingests_all_players_unfiltered() -> None:
    # No minutes/position filtering: 3 stints (John x2 teams, Jane x1), 900-min Jane included.
    # The teamless "No Team" row is skipped, not a 4th record.
    assert len(_records()) == 3


def test_teamless_rows_are_skipped_not_phantom_stints() -> None:
    records = _records()
    assert not any(r.fbref_id == "cccc3333" for r in records)
    keys = {(r.fbref_id, r.team) for r in records}
    assert not any(team == "" or team is None for _fbref_id, team in keys)
