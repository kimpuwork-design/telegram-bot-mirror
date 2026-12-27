"""Remembers each user's most recent downloads in a small JSON file."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path("history.json")
MAX_ITEMS = 5


@dataclass(frozen=True)
class Entry:
    url: str
    title: str


class HistoryStore:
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

    def recent(self, user_id: int) -> list[Entry]:
        with self._lock:
            items = self._entries(str(user_id))
        return [Entry(url=item["url"], title=item["title"]) for item in items]
