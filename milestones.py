"""Referral milestone rewards and who already claimed them, in a JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

PLAN_CHOICES = ("premium", "vip")
MAX_REWARD_DAYS = 3650


class ReferralMilestones:
    """Invite-count rewards the owner sets, plus the milestones each user got."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"rewards": [], "claimed": {}}
        if not isinstance(raw, dict):
            return {"rewards": [], "claimed": {}}
        claimed: dict[str, list[int]] = {}
        raw_claimed = raw.get("claimed")
        if isinstance(raw_claimed, dict):
            for key, values in raw_claimed.items():
                if not isinstance(values, list):
                    continue
                numbers: list[int] = []
                for item in values:
                    try:
                        number = int(item)
                    except (TypeError, ValueError):
                        continue
                    if number > 0 and number not in numbers:
                        numbers.append(number)
                if numbers:
                    claimed[str(key)] = numbers
        return {"rewards": self._clean_rewards(raw.get("rewards")), "claimed": claimed}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    @staticmethod
    def _clean_rewards(raw: object) -> list[dict]:
        rewards: list[dict] = []
        if not isinstance(raw, list):
            return rewards
        seen: set[int] = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                invites = int(item.get("invites", 0))
                days = int(item.get("days", 0))
            except (TypeError, ValueError):
                continue
            plan = str(item.get("plan", "")).strip().lower()
            if (
                invites < 1
                or days < 1
                or days > MAX_REWARD_DAYS
                or plan not in PLAN_CHOICES
                or invites in seen
            ):
                continue
            seen.add(invites)
            rewards.append({"invites": invites, "days": days, "plan": plan})
        rewards.sort(key=lambda row: row["invites"])
        return rewards

    def rewards(self) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self._data.get("rewards", [])]

    def add(self, invites: int, days: int, plan: str) -> bool:
        """Add one milestone reward; False for invalid values or a taken count."""
        if invites < 1 or days < 1 or days > MAX_REWARD_DAYS:
            return False
        if plan not in PLAN_CHOICES:
            return False
        with self._lock:
            rows = self._clean_rewards(self._data.get("rewards"))
            if any(row["invites"] == invites for row in rows):
                return False
            rows.append({"invites": invites, "days": days, "plan": plan})
            rows.sort(key=lambda row: row["invites"])
            self._data["rewards"] = rows
            self._save()
        return True

    def remove(self, invites: int) -> bool:
        with self._lock:
            rows = self._clean_rewards(self._data.get("rewards"))
            kept = [row for row in rows if row["invites"] != invites]
            if len(kept) == len(rows):
                return False
            self._data["rewards"] = kept
            self._save()
            return True

    def claimed(self, user_id: int) -> list[int]:
        with self._lock:
            values = self._data.get("claimed", {}).get(str(user_id), [])
            return [int(value) for value in values]

    def claim(self, user_id: int, invites: int) -> bool:
        """Mark one milestone as given to this user; False if already claimed."""
        with self._lock:
            claimed = self._data.setdefault("claimed", {})
            values = claimed.setdefault(str(user_id), [])
            if invites in values:
                return False
            values.append(invites)
            self._save()
            return True
