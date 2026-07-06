"""Raw-response disk cache. Stores raw bytes + retrieval metadata so a full re-run
never re-hits the source sites (BRIEF scraping constraints)."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CachedResponse:
    content: bytes
    url: str
    fetched_at: str
    status: int
    source: str


class RawCache:
    def __init__(self, base_dir: Path) -> None:
        self._base = Path(base_dir)

    def _paths(self, source: str, url: str) -> tuple[Path, Path]:
        key = hashlib.sha1(url.encode("utf-8")).hexdigest()
        folder = self._base / source
        return folder / f"{key}.body", folder / f"{key}.meta.json"

    def get(self, source: str, url: str) -> CachedResponse | None:
        body_path, meta_path = self._paths(source, url)
        if not body_path.exists() or not meta_path.exists():
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return CachedResponse(
            content=body_path.read_bytes(),
            url=meta["url"],
            fetched_at=meta["fetched_at"],
            status=meta["status"],
            source=meta["source"],
        )

    def set(
        self, source: str, url: str, content: bytes, status: int, fetched_at: str
    ) -> None:
        body_path, meta_path = self._paths(source, url)
        body_path.parent.mkdir(parents=True, exist_ok=True)
        body_path.write_bytes(content)
        meta_path.write_text(
            json.dumps(
                {"url": url, "status": status, "fetched_at": fetched_at, "source": source}
            ),
            encoding="utf-8",
        )
