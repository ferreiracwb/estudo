from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class JsonFileCache:
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe_key = key.replace("/", "_").replace(":", "_")
        return self.cache_dir / f"{safe_key}.json"

    def get(self, key: str, max_age_hours: int | None = None) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        if max_age_hours is not None:
            age_limit = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
            updated = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            if updated < age_limit:
                return None
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def set(self, key: str, value: Any) -> None:
        serializable = asdict(value) if is_dataclass(value) else value
        with self._path(key).open("w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2, default=str)
