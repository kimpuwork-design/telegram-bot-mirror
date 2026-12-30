"""User feedback messages from /feedback, kept for a limited time."""

from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path("feedback.json")
MAX_MESSAGES = 300
RETENTION_DAYS = 30


class FeedbackStore:
    """User feedback messages, newest last, kept in a small JSON file."""

    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()
        with self._lock:
            if self._prune_locked():
                self._save()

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
            try:
                user_id = int(item.get("user_id", 0))
                moment = datetime.fromisoformat(str(item.get("at", "")))
            except (TypeError, ValueError):
                continue
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            body = str(item.get("text", "") or "").strip()
            if user_id <= 0 or not body:
                continue
            seen.add(entry_id)
            entries.append(
                {
                    "id": entry_id,
                    "user_id": user_id,
                    "name": str(item.get("name", "") or "")[:100] or str(user_id),
                    "text": body[:3000],
                    "at": moment.astimezone(timezone.utc).isoformat(timespec="seconds"),
                    "replied": bool(item.get("replied")),
                }
            )
        return entries

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def _prune_locked(self) -> bool:
        """Drop messages older than the retention limit and keep the newest ones."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
        kept: list[dict] = []
        for entry in self._data:
            try:
                moment = datetime.fromisoformat(str(entry.get("at", "")))
            except ValueError:
                continue
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            if moment >= cutoff:
                kept.append(entry)
        if len(kept) > MAX_MESSAGES:
            kept = kept[-MAX_MESSAGES:]
        changed = len(kept) != len(self._data)
        self._data = kept
        return changed

    def add(self, user_id: int, name: str, text: str) -> dict | None:
        """Keep one new feedback message and return it."""
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None
        body = str(text or "").strip()[:3000]
        if uid <= 0 or not body:
            return None
        label = str(name or "").strip()[:100] or str(uid)
        with self._lock:
            self._prune_locked()
            taken = {str(entry.get("id", "")) for entry in self._data}
            entry_id = secrets.token_hex(6)
            while entry_id in taken:
                entry_id = secrets.token_hex(6)
            entry = {
                "id": entry_id,
                "user_id": uid,
                "name": label,
                "text": body,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "replied": False,
            }
            self._data.append(entry)
            if len(self._data) > MAX_MESSAGES:
                del self._data[:-MAX_MESSAGES]
            self._save()
            return dict(entry)

    def get(self, feedback_id: str) -> dict | None:
        wanted = str(feedback_id or "").strip()
        if not wanted:
            return None
        with self._lock:
            for entry in self._data:
                if entry.get("id") == wanted:
                    return dict(entry)
        return None

    def items(self) -> list[dict]:
        """Every kept feedback message, newest first."""
        with self._lock:
            if self._prune_locked():
                self._save()
            entries = [dict(entry) for entry in self._data]
        entries.reverse()
        return entries

    def mark_replied(self, feedback_id: str) -> bool:
        wanted = str(feedback_id or "").strip()
        if not wanted:
            return False
        with self._lock:
            for entry in self._data:
                if entry.get("id") == wanted:
                    entry["replied"] = True
                    self._save()
                    return True
        return False

    def remove(self, feedback_id: str) -> bool:
        wanted = str(feedback_id or "").strip()
        if not wanted:
            return False
        with self._lock:
            for index, entry in enumerate(self._data):
                if entry.get("id") == wanted:
                    del self._data[index]
                    self._save()
                    return True
        return False
