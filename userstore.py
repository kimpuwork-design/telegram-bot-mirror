"""Remembers each user's chosen language and defaults in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

DEFAULT_PATH = Path("users.json")
QUALITIES = ("360", "720", "1080", "best")
BITRATES = (128, 192, 320)


class UserStore:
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

    def _entry(self, key: str) -> dict:
        """The stored record of one user; older files hold just the language."""
        raw = self._data.get(key)
        if isinstance(raw, str):
            return {"lang": raw}
        return raw if isinstance(raw, dict) else {}

    def language(self, user_id: int) -> str | None:
        with self._lock:
            value = self._entry(str(user_id)).get("lang")
        return value if isinstance(value, str) else None

    def set_language(self, user_id: int, lang: str) -> None:
        with self._lock:
            entry = self._entry(str(user_id))
            entry["lang"] = lang
            self._data[str(user_id)] = entry
            self._save()

    def quality(self, user_id: int) -> str | None:
        with self._lock:
            value = self._entry(str(user_id)).get("quality")
        return value if value in QUALITIES else None

    def set_quality(self, user_id: int, quality: str) -> None:
        with self._lock:
            entry = self._entry(str(user_id))
            entry["quality"] = quality
            self._data[str(user_id)] = entry
            self._save()

    def bitrate(self, user_id: int) -> int | None:
        with self._lock:
            value = self._entry(str(user_id)).get("bitrate")
        return value if value in BITRATES else None

    def set_bitrate(self, user_id: int, bitrate: int) -> None:
        with self._lock:
            entry = self._entry(str(user_id))
            entry["bitrate"] = bitrate
            self._data[str(user_id)] = entry
            self._save()
