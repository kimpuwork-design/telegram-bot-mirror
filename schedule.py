"""One scheduled broadcast message, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path


class ScheduleStore:
    """A single pending broadcast: its text and the moment it is due."""

    def __init__(self, path: Path) -> None:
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
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def get(self) -> dict | None:
        """The pending message as {'text': ..., 'due': ...}, or None."""
        with self._lock:
            text = self._data.get("text")
            due = self._data.get("due")
        if not isinstance(text, str) or not isinstance(due, str):
            return None
        return {"text": text, "due": due}

    def set(self, text: str, due: str) -> None:
        with self._lock:
            self._data = {"text": text, "due": due}
            self._save()

    def clear(self) -> bool:
        with self._lock:
            if not self._data:
                return False
            self._data = {}
            self._save()
            return True
