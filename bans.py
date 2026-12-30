"""Users the bot owner has blocked, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

DEFAULT_PATH = Path("bans.json")


class BanStore:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> list[int]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        ids: list[int] = []
        for item in raw:
            try:
                ids.append(int(item))
            except (TypeError, ValueError):
                continue
        return ids

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def is_banned(self, user_id: int) -> bool:
        with self._lock:
            return user_id in self._data

    def add(self, user_id: int) -> None:
        with self._lock:
            if user_id not in self._data:
                self._data.append(user_id)
                self._save()

    def remove(self, user_id: int) -> bool:
        with self._lock:
            if user_id not in self._data:
                return False
            self._data.remove(user_id)
            self._save()
            return True

    def list_ids(self) -> list[int]:
        """Everyone currently banned, smallest id first."""
        with self._lock:
            return sorted(self._data)
