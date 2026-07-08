from datetime import date

from app.ingest.tm_parse import (
    extract_tm_id,
    parse_club_squad,
    parse_competition_clubs,
    parse_player_profile,
)

COMPETITION = """
<html><body><table><tbody>
<tr><td class="hauptlink no-border-links">
<a href="/benfica-lissabon/startseite/verein/294/saison_id/2022">Benfica</a></td></tr>
<tr><td class="hauptlink no-border-links">
<a href="/fc-porto/startseite/verein/720/saison_id/2022">FC Porto</a></td></tr>
</tbody></table></body></html>
"""

SQUAD = """
<html><body><div id="yw1"><table class="items"><tbody>
<tr class="odd">
  <td class="zentriert">10</td>
  <td class="posrela"><table class="inline-table"><tr>
      <td class="hauptlink"><a href="/joao-doe/profil/spieler/111222">João Doe</a></td>
    </tr><tr><td>Attacking Midfield</td></tr></table></td>
  <td class="zentriert">Jun 28, 2002 (21)</td>
  <td class="zentriert"><img class="flaggenrahmen" title="Portugal"/>
      <img class="flaggenrahmen" title="Brazil"/></td>
  <td class="rechts hauptlink"><a href="#">€12.00m</a></td>
</tr>
<tr class="even">
  <td class="zentriert">7</td>
  <td class="posrela"><table class="inline-table"><tr>
      <td class="hauptlink"><a href="/luis-roe/profil/spieler/333444">Luís Roe</a></td>
    </tr><tr><td>Centre-Back</td></tr></table></td>
  <td class="zentriert">-</td>
  <td class="zentriert"><img class="flaggenrahmen" title="Portugal"/></td>
  <td class="rechts hauptlink">-</td>
</tr>
</tbody></table></div></body></html>
"""

PROFILE = """
<html><body>
<h1 class="data-header__headline-wrapper"><span>#10</span> João Doe</h1>
<span class="data-header__club"><a href="/benfica/startseite/verein/294">Benfica</a></span>
<span>Contract expires:</span><span>Jun 30, 2027</span>
<span itemprop="birthDate">Jun 28, 2002 (21)</span>
<span>Full name:</span><span>João Doe da Silva</span>
<span>Citizenship:</span><span>Portugal\xa0Brazil</span>
<span>Height:</span><span>1,80\xa0m</span>
<span>Foot:</span><span>left</span>
<dl><dt>Main position:</dt><dd>Attacking Midfield</dd>
<dt>Other position:</dt><dd>Central Midfield</dd><dd>Second Striker</dd></dl>
</body></html>
"""

NOT_FOUND = "<html><body><div>Page not found</div></body></html>"


def test_extract_tm_id() -> None:
    assert extract_tm_id("/benfica/startseite/verein/294/saison_id/2022") == 294
    assert extract_tm_id("/joao-doe/profil/spieler/111222") == 111222
    assert extract_tm_id("/x/other/thing/99") is None
    assert extract_tm_id(None) is None


def test_parse_competition_clubs() -> None:
    clubs = parse_competition_clubs(COMPETITION)
    assert [(c.tm_club_id, c.name) for c in clubs] == [(294, "Benfica"), (720, "FC Porto")]


def test_parse_club_squad_full_row() -> None:
    players = parse_club_squad(SQUAD)
    assert len(players) == 2
    joao = players[0]
    assert joao.tm_player_id == 111222
    assert joao.name == "João Doe"
    assert joao.position_raw == "Attacking Midfield"
    assert joao.date_of_birth == date(2002, 6, 28)
    assert joao.age == 21
    assert joao.nationalities == ["Portugal", "Brazil"]
    assert joao.market_value_eur == 12_000_000


def test_parse_club_squad_tolerates_missing_values() -> None:
    luis = parse_club_squad(SQUAD)[1]
    assert luis.tm_player_id == 333444
    assert luis.date_of_birth is None
    assert luis.age is None
    assert luis.market_value_eur is None
    assert luis.nationalities == ["Portugal"]


def test_parse_player_profile() -> None:
    profile = parse_player_profile(PROFILE, 111222)
    assert profile is not None
    assert profile.tm_player_id == 111222
    assert profile.name == "João Doe"  # shirt-number span excluded
    assert profile.full_name == "João Doe da Silva"
    assert profile.date_of_birth == date(2002, 6, 28)
    assert profile.age == 21
    assert profile.citizenship == ["Portugal", "Brazil"]
    assert profile.height_cm == 180
    assert profile.foot == "left"
    assert profile.position_main == "Attacking Midfield"
    assert profile.position_other == ["Central Midfield", "Second Striker"]
    assert profile.current_club_tm_id == 294
    assert profile.current_club_name == "Benfica"
    assert profile.contract_expires == date(2027, 6, 30)


def test_parse_player_profile_not_found_returns_none() -> None:
    assert parse_player_profile(NOT_FOUND, 999) is None


# Live TM (verified Task 6) renders each citizenship as its own text node wrapped around
# a flag <img>, separated by <br/> rather than inline text - get_text() then drops the
# whitespace-only fragments between them, losing any separator. This fixture reproduces
# that shape (flag titles, no inline separator text) to guard the flag-title extraction.
PROFILE_FLAG_CITIZENSHIP = """
<html><body>
<h1 class="data-header__headline-wrapper"><span>#9</span> Ana Silva</h1>
<span class="data-header__club"><a href="/sporting/startseite/verein/336">Sporting</a></span>
<span>Contract expires:</span><span>Jun 30, 2026</span>
<span itemprop="birthDate">Jan 1, 2000 (24)</span>
<span>Citizenship:</span><span>
<img class="flaggenrahmen" title="Portugal"/>\xa0\xa0Portugal<br/>
<img class="flaggenrahmen" title="Angola"/>\xa0\xa0Angola
</span>
<span>Height:</span><span>1,70\xa0m</span>
<span>Foot:</span><span>right</span>
<dl><dt>Main position:</dt><dd>Centre-Forward</dd></dl>
</body></html>
"""


def test_parse_player_profile_citizenship_from_flag_titles() -> None:
    profile = parse_player_profile(PROFILE_FLAG_CITIZENSHIP, 555)
    assert profile is not None
    assert profile.citizenship == ["Portugal", "Angola"]


# Real TM profiles often omit "Full name:" entirely and carry the equivalent under
# "Name in home country:" instead (e.g. Rodrigo Pinho's is "Rodrigo Cunha Pereira de
# Pinho"; can also be non-Latin script such as Greek) - the parser must fall back to it.
NAME_IN_HOME_COUNTRY_ONLY = """
<html><body>
<h1 class="data-header__headline-wrapper">Rodrigo Pinho</h1>
<span itemprop="birthDate">Sep 25, 1991 (34)</span>
<span>Name in home country:</span><span>Rodrigo Cunha Pereira de Pinho</span>
</body></html>
"""


def test_full_name_falls_back_to_name_in_home_country() -> None:
    profile = parse_player_profile(NAME_IN_HOME_COUNTRY_ONLY, 55)
    assert profile is not None
    assert profile.full_name == "Rodrigo Cunha Pereira de Pinho"
