"""Links each user marked with ⭐ so they can download them again."""

from __future__ import annotations

import json
import threading
from pathlib import Path

DEFAULT_PATH = Path("favourites.json")
MAX_ITEMS = 50


class FavouriteStore:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _save(self) -> None:
        try:
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def _entries(self, key: str) -> list[dict]:
        raw = self._data.get(key)
        items: list[dict] = []
        if isinstance(raw, list):
            for item in raw:
                if (
                    isinstance(item, dict)
                    and isinstance(item.get("url"), str)
                    and isinstance(item.get("title"), str)
                ):
                    items.append({"url": item["url"], "title": item["title"]})
        return items[:MAX_ITEMS]

    def add(self, user_id: int, url: str, title: str) -> None:
        with self._lock:
            key = str(user_id)
            items = [item for item in self._entries(key) if item["url"] != url]
            items.insert(0, {"url": url, "title": title})
            self._data[key] = items[:MAX_ITEMS]
            self._save()

    def list_for(self, user_id: int) -> list[tuple[str, str]]:
        with self._lock:
            items = self._entries(str(user_id))
        return [(item["title"], item["url"]) for item in items]
