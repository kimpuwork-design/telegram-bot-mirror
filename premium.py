"""Paid plans: the Premium and VIP subscriptions and how to pay for them."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path("subscriptions.json")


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
        """Start the plan today and return the end time."""
        plan = PLANS[plan_key]
        until = datetime.now(timezone.utc) + timedelta(days=plan.days)
        until_text = until.isoformat(timespec="seconds")
        with self._lock:
            self._data[str(user_id)] = {"plan": plan_key, "until": until_text}
            self._save()
        return until_text
