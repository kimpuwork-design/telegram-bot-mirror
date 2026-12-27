"""Per-user daily download limits, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Usage:
    count: int
    bytes_used: int
    remaining_count: int
    remaining_bytes: int

    @property
    def allowed(self) -> bool:
        return self.remaining_count > 0 and self.remaining_bytes > 0


class DailyQuota:
    def __init__(self, path: Path, max_downloads: int, max_bytes: int) -> None:
        self.path = path
        self.max_downloads = max_downloads
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        self._data = self._load()

    @staticmethod
    def _today() -> str:
        # UTC day, so the reset moment is the same everywhere.
        return datetime.now(timezone.utc).date().isoformat()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"date": self._today(), "users": {}}
        if not isinstance(raw, dict) or not isinstance(raw.get("users"), dict):
            return {"date": self._today(), "users": {}}
        return raw

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass  # a lost count is better than a failed download

    def _users(self) -> dict:
        """Caller holds the lock. Rolls the counters over at midnight UTC."""
        if self._data.get("date") != self._today():
            self._data = {"date": self._today(), "users": {}}
        return self._data["users"]

    def usage(self, user_id: int) -> Usage:
        with self._lock:
            entry = self._users().get(str(user_id)) or {}
            count = int(entry.get("count", 0))
            used = int(entry.get("bytes", 0))
        return Usage(
            count=count,
            bytes_used=used,
            remaining_count=max(0, self.max_downloads - count),
            remaining_bytes=max(0, self.max_bytes - used),
        )

    def add(self, user_id: int, size: int) -> None:
        with self._lock:
            users = self._users()
            entry = users.setdefault(str(user_id), {"count": 0, "bytes": 0})
            entry["count"] = int(entry.get("count", 0)) + 1
            entry["bytes"] = int(entry.get("bytes", 0)) + max(0, int(size))
            self._save()


OVERRIDES_PATH = Path("quota_overrides.json")


class QuotaOverrides:
    """Per-user daily limits set by the owner, overriding the defaults."""

    def __init__(self, path: Path = OVERRIDES_PATH) -> None:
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

    def get(self, user_id: int) -> tuple[int, int] | None:
        with self._lock:
            entry = self._data.get(str(user_id))
        if not isinstance(entry, dict):
            return None
        try:
            return int(entry.get("count", 0)), int(entry.get("bytes", 0))
        except (TypeError, ValueError):
            return None

    def set(self, user_id: int, max_downloads: int, max_bytes: int) -> None:
        with self._lock:
            self._data[str(user_id)] = {"count": max_downloads, "bytes": max_bytes}
            self._save()

    def remove(self, user_id: int) -> bool:
        with self._lock:
            if str(user_id) not in self._data:
                return False
            self._data.pop(str(user_id), None)
            self._save()
            return True
