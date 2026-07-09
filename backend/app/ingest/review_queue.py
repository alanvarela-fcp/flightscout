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
