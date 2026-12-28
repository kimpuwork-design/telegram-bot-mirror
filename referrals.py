"""Referral links: who invited whom, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

BONUS_PER_INVITE = 3


class ReferralStore:
    """Users who arrived through an invite link, with this month's bonus."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    @staticmethod
    def _month() -> str:
        return datetime.now(timezone.utc).date().isoformat()[:7]

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()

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
            pass  # a lost referral is better than a broken /start

    def record(self, new_user_id: int, inviter_id: int) -> bool:
        """Save one new user's referral; False for self or repeat invites."""
        if new_user_id <= 0 or inviter_id <= 0 or new_user_id == inviter_id:
            return False
        with self._lock:
            key = str(new_user_id)
            if key in self._data:
                return False
            self._data[key] = {"inviter": inviter_id, "at": self._today()}
            self._save()
            return True

    def count(self, inviter_id: int) -> int:
        """How many users this person has invited."""
        with self._lock:
            return sum(
                1
                for entry in self._data.values()
                if isinstance(entry, dict) and entry.get("inviter") == inviter_id
            )

    def top(self, limit: int = 5) -> list[tuple[int, int]]:
        """The inviters with the most invited users, most first."""
        with self._lock:
            entries = list(self._data.values())
        counts: dict[int, int] = {}
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            inviter = entry.get("inviter")
            if isinstance(inviter, bool) or not isinstance(inviter, int) or inviter <= 0:
                continue
            counts[inviter] = counts.get(inviter, 0) + 1
        rows = sorted(counts.items(), key=lambda row: (-row[1], row[0]))
        return rows[:limit]

    def bonus(self, user_id: int, per: int = BONUS_PER_INVITE) -> int:
        """Extra downloads this user earned in the current UTC month."""
        if per <= 0:
            return 0
        month = self._month()
        key = str(user_id)
        with self._lock:
            entries = list(self._data.items())
        total = 0
        for new_user, entry in entries:
            if not isinstance(entry, dict):
                continue
            if not str(entry.get("at", "")).startswith(month):
                continue
            if new_user == key or entry.get("inviter") == user_id:
                total += per
        return total
