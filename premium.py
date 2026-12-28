"""Paid plans: the Premium and VIP subscriptions and how to pay for them."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path("subscriptions.json")
REMIND_DAYS = 3


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    days: int
    daily_limit: int | None  # None means unlimited
    price_ks: int
    price_usdt: str


PLANS: dict[str, Plan] = {
    "premium": Plan("premium", "Premium", 30, 50, 3000, "2"),
    "vip": Plan("vip", "VIP", 90, None, 7000, "5"),
}

# Where the money is sent. Change these to your own accounts.
PAYMENT_METHODS: dict[str, dict[str, str]] = {
    "kbzpay": {"label": "KBZPay", "account": "09-xxx-xxx-xxx"},
    "wavepay": {"label": "WavePay", "account": "09-xxx-xxx-xxx"},
    "binance": {
        "label": "Binance Pay",
        "account": "Binance ID / email: xxxxxxxx",
    },
}


class SubscriptionStore:
    """Who has a paid plan, and until when, kept in a small JSON file."""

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
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def active(self, user_id: int) -> tuple[Plan, str] | None:
        """The plan this user has right now, with its end time, if any."""
        with self._lock:
            entry = self._data.get(str(user_id))
        if not isinstance(entry, dict):
            return None
        plan = PLANS.get(str(entry.get("plan", "")))
        until_raw = entry.get("until")
        if plan is None or not isinstance(until_raw, str):
            return None
        try:
            until = datetime.fromisoformat(until_raw)
        except ValueError:
            return None
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        if until <= datetime.now(timezone.utc):
            return None
        return plan, until.isoformat(timespec="seconds")

    def activate(self, user_id: int, plan_key: str) -> str:
        """Start the plan, or add to the days still left, and return the end."""
        return self.grant(user_id, plan_key, PLANS[plan_key].days)

    def grant(self, user_id: int, plan_key: str, days: int) -> str:
        """Give this user the plan for a number of days, adding to days left."""
        plan = PLANS[plan_key]
        now = datetime.now(timezone.utc)
        start = now
        with self._lock:
            existing = self._data.get(str(user_id))
        if isinstance(existing, dict):
            try:
                previous = datetime.fromisoformat(str(existing.get("until")))
            except ValueError:
                previous = None
            if previous is not None:
                if previous.tzinfo is None:
                    previous = previous.replace(tzinfo=timezone.utc)
                if previous > now:
                    start = previous
        until_text = (start + timedelta(days=days)).isoformat(timespec="seconds")
        with self._lock:
            self._data[str(user_id)] = {
                "plan": plan_key,
                "until": until_text,
                "reminder_sent": False,
                "expired_notice": False,
            }
            self._save()
        return until_text

    def remove(self, user_id: int) -> bool:
        with self._lock:
            if str(user_id) not in self._data:
                return False
            self._data.pop(str(user_id), None)
            self._save()
            return True

    def active_list(self) -> list[tuple[int, Plan, str]]:
        """Everyone whose plan is still running, soonest end first."""
        now = datetime.now(timezone.utc)
        rows: list[tuple[int, Plan, str]] = []
        with self._lock:
            items = list(self._data.items())
        for key, entry in items:
            if not isinstance(entry, dict):
                continue
            plan = PLANS.get(str(entry.get("plan", "")))
            if plan is None:
                continue
            try:
                user_id = int(key)
                until = datetime.fromisoformat(str(entry.get("until")))
            except (TypeError, ValueError):
                continue
            if until.tzinfo is None:
                until = until.replace(tzinfo=timezone.utc)
            if until > now:
                rows.append((user_id, plan, until.isoformat(timespec="seconds")))
        rows.sort(key=lambda row: row[2])
        return rows

    def take_notices(self) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
        """Users to remind of an ending plan, then those whose plan just ended.

        Each notice is handed out once; renewing resets both flags.
        """
        now = datetime.now(timezone.utc)
        soon = now + timedelta(days=REMIND_DAYS)
        expiring: list[tuple[int, str, str]] = []
        expired: list[tuple[int, str]] = []
        changed = False
        with self._lock:
            for key, entry in list(self._data.items()):
                if not isinstance(entry, dict):
                    continue
                plan = PLANS.get(str(entry.get("plan", "")))
                try:
                    user_id = int(key)
                    until = datetime.fromisoformat(str(entry.get("until")))
                except (TypeError, ValueError):
                    continue
                if plan is None:
                    continue
                if until.tzinfo is None:
                    until = until.replace(tzinfo=timezone.utc)
                if until <= now:
                    if not entry.get("expired_notice"):
                        entry["expired_notice"] = True
                        changed = True
                        expired.append((user_id, plan.name))
                elif until <= soon and not entry.get("reminder_sent"):
                    entry["reminder_sent"] = True
                    changed = True
                    expiring.append((user_id, plan.name, until.isoformat(timespec="seconds")))
            if changed:
                self._save()
        return expiring, expired
