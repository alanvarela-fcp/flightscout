"""Parse a single FBref player-season stat table into a list of row dicts.

FBref hides most secondary tables inside HTML comments; we strip the comment markers
globally, then select the target table by id and read every cell by its data-stat.
"""

from bs4 import BeautifulSoup, Tag


def _fbref_id(player_cell: Tag) -> str | None:
    csv_id = player_cell.get("data-append-csv")
    if csv_id:
        return str(csv_id)
    a = player_cell.find("a")
    if a is not None and a.get("href"):
        href = str(a["href"])
        parts = href.split("/")
        # "/en/players/<id>/Name" -> ["", "en", "players", "<id>", "Name"]
        if len(parts) >= 4 and parts[1] == "en" and parts[2] == "players":
            return parts[3]
    return None


def parse_stat_table(html: str | bytes, stat_type: str) -> list[dict[str, str]]:
    if isinstance(html, bytes):
        html = html.decode("utf-8", errors="replace")
    # Un-comment: FBref ships secondary tables inside <!-- ... -->.
    uncommented = html.replace("<!--", "").replace("-->", "")
    soup = BeautifulSoup(uncommented, "lxml")
    table = soup.find("table", id=f"stats_{stat_type}")
    if table is None:
        return []
    result: list[dict[str, str]] = []
    for tr in table.find_all("tr"):
        # Live pages put the player cell in a <td> (the row <th> is the ranker column);
        # older/synthetic markup uses <th scope="row">. Accept either.
        player_cell = tr.find(["th", "td"], attrs={"data-stat": "player"})
        if player_cell is None:
            continue  # header/spacer row
        fbref_id = _fbref_id(player_cell)
        if not fbref_id:  # also guards header rows and empty-string ids from malformed hrefs
            continue
        row: dict[str, str] = {"fbref_id": fbref_id, "player": player_cell.get_text(strip=True)}
        for td in tr.find_all("td"):
            key = td.get("data-stat")
            if key:
                row[str(key)] = td.get_text(strip=True)
        result.append(row)
    return result
