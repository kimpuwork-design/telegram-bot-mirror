"""Which /start menu buttons are switched on, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

MENU_ITEMS = ("settings", "usage", "history", "favorites", "queue", "language")


class MenuStore:
    """On/off switches for the six user menu buttons; all on by default."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()
        self._enabled = {name: True for name in MENU_ITEMS}
        self._apply()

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

    def _apply(self) -> None:
        self._enabled = {
            name: self._data.get(name) is not False for name in MENU_ITEMS
        }

    def enabled(self, name: str) -> bool:
        with self._lock:
            return self._enabled.get(name, True)

    def as_dict(self) -> dict:
        with self._lock:
            return {name: self._enabled.get(name, True) for name in MENU_ITEMS}

    def set(self, name: str, on: bool) -> bool:
        if name not in MENU_ITEMS:
            return False
        with self._lock:
            self._enabled[name] = bool(on)
            self._data[name] = bool(on)
            self._save()
        return True
