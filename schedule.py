"""One scheduled broadcast message, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path


class ScheduleStore:
    """A single pending broadcast: its text, optional media and the due moment."""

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
        """The pending message as {'text', 'due'} with optional 'kind'/'file_id'."""
        with self._lock:
            data = dict(self._data)
        text = data.get("text")
        due = data.get("due")
        if not isinstance(text, str) or not isinstance(due, str):
            return None
        pending: dict = {"text": text, "due": due}
        kind = data.get("kind")
        file_id = data.get("file_id")
        if kind in ("photo", "video") and isinstance(file_id, str) and file_id:
            pending["kind"] = kind
            pending["file_id"] = file_id
        return pending

    def set(
        self, text: str, due: str, kind: str = "", file_id: str = ""
    ) -> None:
        with self._lock:
            data = {"text": text, "due": due}
            if kind in ("photo", "video") and file_id:
                data["kind"] = kind
                data["file_id"] = file_id
            self._data = data
            self._save()

    def clear(self) -> bool:
        with self._lock:
            if not self._data:
                return False
            self._data = {}
            self._save()
            return True
