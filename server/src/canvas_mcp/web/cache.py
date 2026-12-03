"""On-disk cache of fetched resources, keyed by URL. Re-walks don't hit the sites again."""

import hashlib
import json
from datetime import datetime
from pathlib import Path


class DiskCache:
    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def _paths(self, url: str) -> tuple[Path, Path]:
        key = hashlib.sha256(url.encode()).hexdigest()[:32]
        return self._dir / f"{key}.json", self._dir / f"{key}.bin"

    def get(self, url: str) -> tuple[dict, bytes] | None:
        meta, body = self._paths(url)
        if not (meta.exists() and body.exists()):
            return None
        return json.loads(meta.read_text()), body.read_bytes()

    def put(self, url: str, meta: dict, data: bytes) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        meta_path, body_path = self._paths(url)
        body_path.write_bytes(data)
        meta_path.write_text(json.dumps({**meta, "cached_at": datetime.now().isoformat()}))
