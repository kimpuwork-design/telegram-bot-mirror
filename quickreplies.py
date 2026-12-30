"""Quick reply templates for answering feedback from the admin panel."""

from __future__ import annotations

import json
import secrets
import threading
from pathlib import Path

DEFAULT_PATH = Path("reply_templates.json")
MAX_TEMPLATES = 50
MAX_NAME = 60
MAX_TEXT = 1000


class ReplyTemplates:
    """Owner-written quick replies kept in a small JSON file."""

    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> list[dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        entries: list[dict] = []
        seen: set[str] = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            entry_id = str(item.get("id", "")).strip()
            if (
                not entry_id
                or len(entry_id) > 40
                or any(
                    char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
                    for char in entry_id
                )
                or entry_id in seen
            ):
                continue
            name = str(item.get("name", "") or "").strip()[:MAX_NAME]
            text = str(item.get("text", "") or "").strip()[:MAX_TEXT]
            if not name or not text:
                continue
            seen.add(entry_id)
            entries.append({"id": entry_id, "name": name, "text": text})
            if len(entries) >= MAX_TEMPLATES:
                break
        return entries

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def add(self, name: str, text: str) -> dict | None:
        """Keep one new template and return it, or None when the list is full."""
        label = str(name or "").strip()[:MAX_NAME]
        body = str(text or "").strip()[:MAX_TEXT]
        if not label or not body:
            return None
        with self._lock:
            if len(self._data) >= MAX_TEMPLATES:
                return None
            taken = {str(entry.get("id", "")) for entry in self._data}
            entry_id = secrets.token_hex(4)
            while entry_id in taken:
                entry_id = secrets.token_hex(4)
            entry = {"id": entry_id, "name": label, "text": body}
            self._data.append(entry)
            self._save()
            return dict(entry)

    def items(self) -> list[dict]:
        """Every saved template, oldest first."""
        with self._lock:
            return [dict(entry) for entry in self._data]

    def remove(self, template_id: str) -> bool:
        wanted = str(template_id or "").strip()
        if not wanted:
            return False
        with self._lock:
            for index, entry in enumerate(self._data):
                if entry.get("id") == wanted:
                    del self._data[index]
                    self._save()
                    return True
        return False
