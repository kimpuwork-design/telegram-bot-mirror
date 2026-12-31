"""Paid plans: the Premium and VIP subscriptions and how to pay for them."""

from __future__ import annotations

import json
import math
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path("subscriptions.json")
SETTINGS_PATH = Path("premium.json")
PAYMENT_LOG_PATH = Path("payments.json")
PROMO_PATH = Path("promos.json")
GIFT_PATH = Path("gift_codes.json")
TRIALS_PATH = Path("trials.json")
PENDING_REQUESTS_PATH = Path("payment_requests.json")
REMIND_DAYS = 3
MAX_PAYMENTS = 500
MAX_PENDING_REQUESTS = 500
FREE_DEFAULT_LIMIT = 10
TRIAL_DAYS = 3
GIFT_PLAN_CHOICES = ("premium", "vip")
MAX_GIFT_DAYS = 3650
MAX_SUB_DAYS = 3650
MAX_UNTIL = datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
MAX_PROMO_DAYS = 3650
MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    days: int
    month_limit: int | None  # downloads per month; None means unlimited
    price_ks: int
    price_usdt: str
    enabled: bool = True


DEFAULT_PLANS: dict[str, Plan] = {
    "premium": Plan("premium", "Premium", 30, 50, 3000, "2"),
    "vip": Plan("vip", "VIP", 90, 200, 7000, "5"),
}
PLANS: dict[str, Plan] = dict(DEFAULT_PLANS)

PAYMENT_LABELS: dict[str, str] = {
    "kbzpay": "KBZPay",
    "wavepay": "WavePay",
    "binance": "Binance Pay",
}

# Where the money is sent. The owner changes these with /setpremium pay.
DEFAULT_ACCOUNTS: dict[str, str] = {
    "kbzpay": "09-xxx-xxx-xxx",
    "wavepay": "09-xxx-xxx-xxx",
    "binance": "Binance ID / email: xxxxxxxx",
}
PAYMENT_METHODS: dict[str, dict[str, str]] = {
    key: {"label": label, "account": DEFAULT_ACCOUNTS[key]}
    for key, label in PAYMENT_LABELS.items()
}

# The sites a plan may download from, by their short key.
PLATFORMS: dict[str, str] = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "facebook": "Facebook",
    "instagram": "Instagram",
    "x": "X (Twitter)",
    "pinterest": "Pinterest",
    "threads": "Threads",
    "reddit": "Reddit",
    "telegram": "Telegram",
    "direct": "Direct file",
    "other": "Other sites",
}
PLAN_ORDER: list[str] = ["free", *DEFAULT_PLANS]
DEFAULT_PLAN_PLATFORMS: dict[str, tuple[str, ...]] = {
    "free": ("youtube",),
    "premium": (
        "youtube",
        "tiktok",
        "facebook",
        "instagram",
        "x",
        "pinterest",
        "threads",
        "reddit",
        "direct",
    ),
    "vip": tuple(PLATFORMS.keys()),
}
# Which platforms each plan may download from. The owner edits these.
PLAN_PLATFORMS: dict[str, set[str]] = {
    key: set(value) for key, value in DEFAULT_PLAN_PLATFORMS.items()
}


def _pos_int(value: object) -> int | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _nonneg_int(value: object) -> int | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _myanmar_today() -> str:
    """The Myanmar calendar date, the way times are shown in the panel."""
    return datetime.now(MYANMAR_TZ).date().isoformat()


def _myanmar_day(raw: object) -> str:
    """The Myanmar calendar date of a stored UTC timestamp."""
    text = str(raw or "")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return text[:10]
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(MYANMAR_TZ).date().isoformat()


def _clean_date(value: object) -> str:
    """A YYYY-MM-DD date, or "" when the text is not one."""
    raw = str(value or "").strip()[:10]
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        return ""


def usdt_text(value: object) -> str | None:
    """A positive USDT amount, kept as the owner wrote it."""
    cleaned = str(value).strip()
    try:
        amount = float(cleaned)
    except (TypeError, ValueError):
        return None
    return cleaned if amount > 0 and math.isfinite(amount) else None


def _finite_number(value: object) -> bool:
    """True for a real number that JSON and the panel can both carry."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not isinstance(value, float) or math.isfinite(value)


def clean_plan_key(text: object) -> str:
    """A short lowercase id for a paid plan, or "" when the text cannot be one."""
    cleaned = str(text or "").strip().lower().replace(" ", "_")
    if not cleaned or len(cleaned) > 20 or cleaned == "free":
        return ""
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789_-"
    if any(char not in allowed for char in cleaned):
        return ""
    return cleaned


def clean_plan_name(text: object) -> str:
    """A plain plan name for messages, or "" when empty, too long or unsafe."""
    cleaned = str(text or "").strip()
    cleaned = "".join(char for char in cleaned if char not in "<>&")
    cleaned = " ".join(cleaned.split())
    if not cleaned or len(cleaned) > 32:
        return ""
    return cleaned


def clean_gift_code(text: object) -> str:
    """A gift code as it is kept: uppercase letters, digits, _ or - only."""
    cleaned = str(text or "").strip().upper()
    if not cleaned or len(cleaned) > 32:
        return ""
    allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    if any(char not in allowed for char in cleaned):
        return ""
    return cleaned


class PremiumSettings:
    """The owner's limits, prices and payment accounts, kept in a small JSON file."""

    def __init__(
        self, path: Path = SETTINGS_PATH, free_default: int = FREE_DEFAULT_LIMIT
    ) -> None:
        self.path = path
        self._free_default = free_default
        self._free_limit: int | None = free_default
        self._qr: dict[str, str] = {}
        self._lock = threading.Lock()
        self._data = self._load()
        self._apply(self._data)

    @property
    def free_limit(self) -> int | None:
        """How many files a Free user may download a month, None if unlimited."""
        return self._free_limit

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

    def _apply(self, data: dict) -> None:
        """Put the saved values, or the defaults, into PLANS and PAYMENT_METHODS."""
        PLANS.clear()
        PLANS.update(DEFAULT_PLANS)
        removed = data.get("removed")
        if isinstance(removed, list):
            for key in removed:
                if isinstance(key, str):
                    PLANS.pop(key, None)
        for key, method in PAYMENT_METHODS.items():
            method["account"] = DEFAULT_ACCOUNTS[key]
        self._free_limit = self._free_default
        saved_free = data.get("free")
        if isinstance(saved_free, dict) and "limit" in saved_free:
            parsed_free = _nonneg_int(saved_free.get("limit"))
            if parsed_free is not None:
                self._free_limit = parsed_free or None
        saved_plans = data.get("plans")
        if isinstance(saved_plans, dict):
            for key, saved in saved_plans.items():
                if not isinstance(saved, dict):
                    continue
                key_text = str(key)
                base = DEFAULT_PLANS.get(key_text)
                if base is None:
                    cleaned_key = clean_plan_key(key_text)
                    cleaned_name = clean_plan_name(saved.get("name"))
                    days = _pos_int(saved.get("days"))
                    price_ks = _pos_int(saved.get("price_ks"))
                    price_usdt = usdt_text(saved.get("price_usdt"))
                    raw_limit = saved.get("month_limit")
                    limit = _nonneg_int(raw_limit) if raw_limit is not None else None
                    if (
                        not cleaned_key
                        or not cleaned_name
                        or days is None
                        or price_ks is None
                        or price_usdt is None
                        or (raw_limit is not None and limit is None)
                    ):
                        continue
                    PLANS[cleaned_key] = Plan(
                        cleaned_key,
                        cleaned_name,
                        days,
                        limit or None,
                        price_ks,
                        price_usdt,
                        saved.get("enabled") is not False,
                    )
                    continue
                days = _pos_int(saved.get("days")) or base.days
                if "month_limit" in saved or "daily_limit" in saved:
                    raw_limit = saved.get("month_limit", saved.get("daily_limit"))
                    if raw_limit is None:
                        limit = None
                    else:
                        parsed_limit = _nonneg_int(raw_limit)
                        if parsed_limit is None:
                            limit = base.month_limit
                        else:
                            limit = parsed_limit or None
                else:
                    limit = base.month_limit
                price_ks = _pos_int(saved.get("price_ks")) or base.price_ks
                price_usdt = usdt_text(saved.get("price_usdt") or "") or base.price_usdt
                saved_name = clean_plan_name(saved.get("name")) or base.name
                PLANS[key_text] = Plan(
                    base.key,
                    saved_name,
                    days,
                    limit,
                    price_ks,
                    price_usdt,
                    saved.get("enabled") is not False,
                )
        PLAN_PLATFORMS.clear()
        known_plans = {"free", *PLANS.keys()}
        PLAN_PLATFORMS.update(
            {
                key: set(value)
                for key, value in DEFAULT_PLAN_PLATFORMS.items()
                if key in known_plans
            }
        )
        for key in PLANS:
            PLAN_PLATFORMS.setdefault(key, set(PLATFORMS.keys()))
        saved_platforms = data.get("platforms")
        if isinstance(saved_platforms, dict):
            for key in ("free", *PLANS.keys()):
                saved_list = saved_platforms.get(key)
                if not isinstance(saved_list, list):
                    continue
                PLAN_PLATFORMS[key] = {
                    str(item) for item in saved_list if str(item) in PLATFORMS
                }
        PLAN_ORDER[:] = ["free", *PLANS.keys()]
        saved_payment = data.get("payment")
        if isinstance(saved_payment, dict):
            for key, account in saved_payment.items():
                method = PAYMENT_METHODS.get(str(key))
                if method is None or not isinstance(account, str):
                    continue
                cleaned = account.strip()
                if cleaned:
                    method["account"] = cleaned
        self._qr = {}
        saved_qr = data.get("qr")
        if isinstance(saved_qr, dict):
            for key in PAYMENT_METHODS:
                file_id = saved_qr.get(key)
                if isinstance(file_id, str) and file_id.strip():
                    self._qr[key] = file_id.strip()

    def qr(self, method_key: str) -> str | None:
        """The Telegram file id of this method's QR image, if the owner set one."""
        return self._qr.get(method_key)

    def set_qr(self, method_key: str, file_id: str) -> bool:
        """Save a payment method's QR image, live at once."""
        cleaned = file_id.strip()
        if method_key not in PAYMENT_METHODS or not cleaned:
            return False
        with self._lock:
            self._qr[method_key] = cleaned
            saved_qr = self._data.get("qr")
            if not isinstance(saved_qr, dict):
                saved_qr = {}
                self._data["qr"] = saved_qr
            saved_qr[method_key] = cleaned
            self._save()
        return True

    def clear_qr(self, method_key: str) -> bool:
        """Remove a payment method's QR image."""
        with self._lock:
            if method_key not in self._qr:
                return False
            self._qr.pop(method_key, None)
            saved_qr = self._data.get("qr")
            if isinstance(saved_qr, dict):
                saved_qr.pop(method_key, None)
            self._save()
        return True

    def set_free_limit(self, limit: int) -> int | None:
        """Change the Free plan's monthly download limit (0 = unlimited)."""
        if limit < 0:
            return None
        with self._lock:
            value = limit or None
            self._free_limit = value
            saved_free = self._data.get("free")
            if not isinstance(saved_free, dict):
                saved_free = {}
                self._data["free"] = saved_free
            saved_free["limit"] = limit
            self._save()
            return value

    def set_platforms(self, plan_key: str, keys: list[str]) -> set[str] | None:
        """Replace which platforms one plan can download from, and save."""
        if plan_key not in PLAN_PLATFORMS:
            return None
        if any(key not in PLATFORMS for key in keys):
            return None
        with self._lock:
            chosen = set(keys)
            PLAN_PLATFORMS[plan_key] = chosen
            saved_platforms = self._data.get("platforms")
            if not isinstance(saved_platforms, dict):
                saved_platforms = {}
                self._data["platforms"] = saved_platforms
            saved_platforms[plan_key] = [
                key for key in PLATFORMS if key in chosen
            ]
            self._save()
            return chosen

    def set_plan(self, key: str, **changes: object) -> Plan | None:
        """Change one plan's fields, save, and return the new plan."""
        with self._lock:
            base = PLANS.get(key)
            if base is None:
                return None
            days = changes.get("days", base.days)
            if isinstance(days, bool) or not isinstance(days, int) or days <= 0 or days > 3650:
                return None
            limit = changes.get("month_limit", base.month_limit)
            if limit is not None:
                if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
                    return None
                if limit == 0:
                    limit = None
            price_ks = changes.get("price_ks", base.price_ks)
            if isinstance(price_ks, bool) or not isinstance(price_ks, int) or price_ks <= 0:
                return None
            price_usdt = usdt_text(changes.get("price_usdt", base.price_usdt))
            if price_usdt is None:
                return None
            enabled = changes.get("enabled", base.enabled)
            if not isinstance(enabled, bool):
                return None
            plan = Plan(key, base.name, days, limit, price_ks, price_usdt, enabled)
            PLANS[key] = plan
            self._store_plan(plan)
            self._save()
            return plan

    def _store_plan(self, plan: Plan) -> None:
        saved_plans = self._data.get("plans")
        if not isinstance(saved_plans, dict):
            saved_plans = {}
            self._data["plans"] = saved_plans
        saved_plans[plan.key] = {
            "name": plan.name,
            "days": plan.days,
            "month_limit": plan.month_limit,
            "price_ks": plan.price_ks,
            "price_usdt": plan.price_usdt,
            "enabled": plan.enabled,
        }

    def add_plan(
        self,
        key: str,
        name: str,
        days: int,
        month_limit: int | None,
        price_ks: int,
        price_usdt: str,
    ) -> Plan | None:
        """Make a new paid plan, save it, and return it."""
        cleaned_key = clean_plan_key(key)
        cleaned_name = clean_plan_name(name)
        usdt = usdt_text(price_usdt)
        if (
            not cleaned_key
            or not cleaned_name
            or cleaned_key in PLANS
            or isinstance(days, bool)
            or isinstance(price_ks, bool)
            or days <= 0
            or days > 3650
            or price_ks <= 0
            or (month_limit is not None and month_limit < 0)
            or usdt is None
        ):
            return None
        plan = Plan(
            cleaned_key,
            cleaned_name,
            days,
            month_limit or None,
            price_ks,
            usdt,
            True,
        )
        with self._lock:
            PLANS[cleaned_key] = plan
            PLAN_PLATFORMS[cleaned_key] = set(PLATFORMS.keys())
            PLAN_ORDER[:] = ["free", *PLANS.keys()]
            saved_removed = self._data.get("removed")
            if isinstance(saved_removed, list) and cleaned_key in saved_removed:
                saved_removed.remove(cleaned_key)
            self._store_plan(plan)
            self._save()
        return plan

    def remove_plan(self, key: str) -> bool:
        """Remove a paid plan with its platforms and saved values."""
        if key not in PLANS:
            return False
        with self._lock:
            PLANS.pop(key, None)
            PLAN_PLATFORMS.pop(key, None)
            PLAN_ORDER[:] = ["free", *PLANS.keys()]
            if key in DEFAULT_PLANS:
                saved_removed = self._data.get("removed")
                if not isinstance(saved_removed, list):
                    saved_removed = []
                    self._data["removed"] = saved_removed
                if key not in saved_removed:
                    saved_removed.append(key)
            saved_plans = self._data.get("plans")
            if isinstance(saved_plans, dict):
                saved_plans.pop(key, None)
            saved_platforms = self._data.get("platforms")
            if isinstance(saved_platforms, dict):
                saved_platforms.pop(key, None)
            self._save()
            return True

    def set_payment(self, key: str, account: str) -> dict[str, str] | None:
        """Change where one payment method sends money, save, and return it."""
        method = PAYMENT_METHODS.get(key)
        cleaned = account.strip()
        if method is None or not cleaned:
            return None
        with self._lock:
            method["account"] = cleaned
            saved_payment = self._data.get("payment")
            if not isinstance(saved_payment, dict):
                saved_payment = {}
                self._data["payment"] = saved_payment
            saved_payment[key] = cleaned
            self._save()
        return method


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
        try:
            span = int(days)
        except (TypeError, ValueError):
            span = 1
        span = max(1, min(span, MAX_SUB_DAYS))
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
        try:
            end = start + timedelta(days=span)
        except OverflowError:
            end = MAX_UNTIL
        until_text = min(end, MAX_UNTIL).isoformat(timespec="seconds")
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


class PaymentLog:
    """Approved Premium payments, oldest first, kept in a small JSON file."""

    def __init__(self, path: Path = PAYMENT_LOG_PATH) -> None:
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
        for item in raw:
            if not isinstance(item, dict):
                continue
            entry = dict(item)
            for name in ("amount", "discount"):
                value = entry.get(name)
                if isinstance(value, float) and not math.isfinite(value):
                    entry[name] = 0
            entries.append(entry)
        return entries

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def record(
        self,
        user_id: int,
        plan: str,
        days: int,
        method: str,
        amount: int | float,
        currency: str,
        promo: str = "",
        discount: int | float = 0,
        slip: str = "",
    ) -> None:
        """Add one approved payment with its amount and the time it was approved."""
        if isinstance(amount, float) and not math.isfinite(amount):
            amount = 0
        if isinstance(discount, float) and not math.isfinite(discount):
            discount = 0
        entry = {
            "user_id": user_id,
            "plan": plan,
            "days": days,
            "method": method,
            "amount": amount,
            "currency": currency,
            "promo": promo,
            "discount": discount,
            "status": "approved",
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if slip:
            entry["slip"] = slip
        self._append(entry)

    def record_rejected(
        self,
        user_id: int,
        plan: str,
        days: int,
        method: str,
        reason: str,
        amount: int | float = 0,
        currency: str = "",
        promo: str = "",
        discount: int | float = 0,
        slip: str = "",
    ) -> None:
        """Add one rejected payment request with the reason the owner gave."""
        if isinstance(amount, float) and not math.isfinite(amount):
            amount = 0
        if isinstance(discount, float) and not math.isfinite(discount):
            discount = 0
        entry = {
            "user_id": user_id,
            "plan": plan,
            "days": days,
            "method": method,
            "amount": amount,
            "currency": currency,
            "promo": promo,
            "discount": discount,
            "status": "rejected",
            "reason": reason,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if slip:
            entry["slip"] = slip
        self._append(entry)

    def _append(self, entry: dict) -> None:
        with self._lock:
            self._data.append(entry)
            if len(self._data) > MAX_PAYMENTS:
                del self._data[:-MAX_PAYMENTS]
            self._save()

    def recent(self, limit: int = 50, user_id: int | None = None) -> list[dict]:
        """Payments newest first, optionally only one user's."""
        with self._lock:
            items = [dict(item) for item in self._data]
        if user_id is not None:
            items = [item for item in items if item.get("user_id") == user_id]
        items.reverse()
        return items[:limit]

    def entries(self) -> list[dict]:
        """Every approved payment, oldest first, for exporting."""
        with self._lock:
            items = [dict(item) for item in self._data]
        return [item for item in items if item.get("status") != "rejected"]

    def summary(self) -> dict:
        """Counts and money totals of every approved payment.

        Totals are split by plan and by payment method, with today's and this
        month's totals by Myanmar calendar day, as the panel shows the time.
        """
        today = _myanmar_today()
        month = today[:7]

        def blank() -> dict:
            return {"count": 0, "Ks": 0, "USDT": 0.0}

        def add(bucket: dict, entry: dict) -> None:
            bucket["count"] += 1
            amount = entry.get("amount")
            currency = entry.get("currency")
            if not _finite_number(amount):
                return
            if currency == "Ks":
                bucket["Ks"] += int(amount)
            elif currency == "USDT":
                bucket["USDT"] = round(bucket["USDT"] + float(amount), 2)

        total = blank()
        today_bucket = blank()
        month_bucket = blank()
        by_plan: dict[str, dict] = {}
        by_method: dict[str, dict] = {}
        with self._lock:
            items = [dict(item) for item in self._data]
        for entry in items:
            if entry.get("status") == "rejected":
                continue
            add(total, entry)
            day = _myanmar_day(entry.get("at", ""))
            if day == today:
                add(today_bucket, entry)
            if day[:7] == month:
                add(month_bucket, entry)
            plan_name = str(entry.get("plan", ""))
            if plan_name:
                if plan_name not in by_plan:
                    by_plan[plan_name] = {"name": plan_name, **blank()}
                add(by_plan[plan_name], entry)
            method_name = str(entry.get("method", ""))
            if method_name:
                if method_name not in by_method:
                    by_method[method_name] = {"name": method_name, **blank()}
                add(by_method[method_name], entry)
        return {
            "total": total,
            "today": today_bucket,
            "month": month_bucket,
            "by_plan": list(by_plan.values()),
            "by_method": list(by_method.values()),
        }

    def top_spenders(self, limit: int = 5) -> list[dict]:
        """Users who paid the most, ranked by Ks then USDT, highest first."""
        buckets: dict[int, dict] = {}
        with self._lock:
            items = [dict(item) for item in self._data]
        for entry in items:
            if entry.get("status") == "rejected":
                continue
            user_id = entry.get("user_id")
            if isinstance(user_id, bool) or not isinstance(user_id, int):
                continue
            if user_id <= 0:
                continue
            if user_id not in buckets:
                buckets[user_id] = {
                    "user_id": user_id,
                    "count": 0,
                    "Ks": 0,
                    "USDT": 0.0,
                }
            bucket = buckets[user_id]
            bucket["count"] += 1
            amount = entry.get("amount")
            currency = entry.get("currency")
            if not _finite_number(amount):
                continue
            if currency == "Ks":
                bucket["Ks"] += int(amount)
            elif currency == "USDT":
                bucket["USDT"] = round(bucket["USDT"] + float(amount), 2)
        rows = list(buckets.values())
        rows.sort(
            key=lambda row: (
                -row["Ks"],
                -row["USDT"],
                -row["count"],
                row["user_id"],
            )
        )
        return rows[:limit]

    def promo_stats(self) -> list[dict]:
        """Uses and total discount given by each promo code, most used first."""
        buckets: dict[str, dict] = {}
        with self._lock:
            items = [dict(item) for item in self._data]
        for entry in items:
            if entry.get("status") == "rejected":
                continue
            code = str(entry.get("promo", "") or "")
            if not code:
                continue
            if code not in buckets:
                buckets[code] = {
                    "code": code,
                    "count": 0,
                    "Ks": 0,
                    "USDT": 0.0,
                }
            bucket = buckets[code]
            bucket["count"] += 1
            discount = entry.get("discount", 0)
            if not _finite_number(discount):
                continue
            currency = entry.get("currency")
            if currency == "Ks":
                bucket["Ks"] += int(discount)
            elif currency == "USDT":
                bucket["USDT"] = round(bucket["USDT"] + float(discount), 2)
        rows = list(buckets.values())
        rows.sort(key=lambda row: (-row["count"], row["code"]))
        return rows


class PendingRequests:
    """Payment receipts waiting for the owner's approval, kept in a JSON file."""

    def __init__(self, path: Path = PENDING_REQUESTS_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict[str, dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        items = [
            (str(token), value)
            for token, value in raw.items()
            if isinstance(token, str) and token and isinstance(value, dict)
        ]
        return dict(items[-MAX_PENDING_REQUESTS:])

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def save(self) -> None:
        """Write the current requests to disk after changing one in place."""
        with self._lock:
            self._save()

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def __getitem__(self, token: str) -> dict:
        with self._lock:
            return self._data[token]

    def __setitem__(self, token: str, request: dict) -> None:
        with self._lock:
            self._data[token] = request
            while len(self._data) > MAX_PENDING_REQUESTS:
                self._data.pop(next(iter(self._data)), None)
            self._save()

    def get(self, token: str, default: dict | None = None) -> dict | None:
        with self._lock:
            return self._data.get(token, default)

    def pop(self, token: str, default: dict | None = None) -> dict | None:
        with self._lock:
            value = self._data.pop(token, default)
            if value is not default:
                self._save()
            return value

    def values(self) -> list[dict]:
        with self._lock:
            return list(self._data.values())

    def items(self) -> list[tuple[str, dict]]:
        with self._lock:
            return list(self._data.items())


class PromoCodes:
    """Discount codes the owner made, with optional use limits and expiry dates."""

    def __init__(self, path: Path = PROMO_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    @staticmethod
    def _load_entry(value: object) -> dict | None:
        """One code from either the old percent-only or the new full form."""
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            value = {"percent": value}
        if not isinstance(value, dict):
            return None
        percent = _pos_int(value.get("percent"))
        if percent is None or percent >= 100:
            return None
        return {
            "percent": percent,
            "max_uses": _pos_int(value.get("max_uses")),
            "used": _nonneg_int(value.get("used")) or 0,
            "expires": _clean_date(value.get("expires")),
        }

    def _load(self) -> dict[str, dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        codes: dict[str, dict] = {}
        for key, value in raw.items():
            if not isinstance(key, str) or not key.strip():
                continue
            entry = self._load_entry(value)
            if entry is None:
                continue
            codes[key.strip().upper()] = entry
        return codes

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    @staticmethod
    def _detail(code: str, entry: dict, today: str) -> dict:
        max_uses = entry.get("max_uses")
        used = int(entry.get("used", 0) or 0)
        remaining = None if max_uses is None else max(0, max_uses - used)
        expires = str(entry.get("expires", "") or "")
        expired = bool(expires) and today > expires
        exhausted = remaining is not None and remaining <= 0
        return {
            "code": code,
            "percent": int(entry.get("percent", 0)),
            "max_uses": max_uses,
            "used": used,
            "remaining": remaining,
            "expires": expires,
            "expired": expired,
            "exhausted": exhausted,
            "active": not expired and not exhausted,
        }

    def get(self, code: str) -> int | None:
        """The percent off this code gives; None when unknown, used up or expired."""
        cleaned = code.strip().upper()
        today = _myanmar_today()
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return None
            detail = self._detail(cleaned, entry, today)
            if not detail["active"]:
                return None
            return detail["percent"]

    def set(
        self,
        code: str,
        percent: int,
        max_uses: int | None = None,
        expires: str | None = None,
    ) -> str | None:
        """Add or replace a code, and return it written the way it is kept."""
        cleaned = code.strip().upper()
        if not cleaned or percent <= 0 or percent >= 100:
            return None
        with self._lock:
            self._data[cleaned] = {
                "percent": int(percent),
                "max_uses": _pos_int(max_uses),
                "used": 0,
                "expires": _clean_date(expires),
            }
            self._save()
        return cleaned

    def edit(self, code: str, remaining: int | None, expires: str) -> bool:
        """Set how many uses are left (None = unlimited) and the last valid date."""
        cleaned = code.strip().upper()
        until = _clean_date(expires)
        if str(expires or "").strip() and not until:
            return False
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return False
            used = int(entry.get("used", 0) or 0)
            entry["max_uses"] = (
                None if remaining is None else used + max(0, int(remaining))
            )
            entry["expires"] = until
            self._save()
            return True

    def consume(self, code: str) -> None:
        """Count one approved payment that used this code."""
        cleaned = code.strip().upper()
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return
            entry["used"] = int(entry.get("used", 0) or 0) + 1
            self._save()

    def remove(self, code: str) -> bool:
        cleaned = code.strip().upper()
        with self._lock:
            if cleaned not in self._data:
                return False
            self._data.pop(cleaned, None)
            self._save()
            return True

    def items(self) -> list[dict]:
        """Every code with its percent, uses and expiry, sorted by code."""
        today = _myanmar_today()
        with self._lock:
            return [
                self._detail(code, entry, today)
                for code, entry in sorted(self._data.items())
            ]



class GiftCodes:
    """Gift subscription codes the owner made, with uses limits and expiry dates."""

    def __init__(self, path: Path = GIFT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    @staticmethod
    def _load_entry(value: object) -> dict | None:
        """One gift code cleaned up, or None when it cannot be used."""
        if not isinstance(value, dict):
            return None
        days = _pos_int(value.get("days"))
        plan = str(value.get("plan", "")).strip().lower()
        if days is None or days > MAX_GIFT_DAYS or plan not in GIFT_PLAN_CHOICES:
            return None
        raw_max = value.get("max_uses")
        max_uses: int | None = None
        if raw_max not in (None, ""):
            max_uses = _pos_int(raw_max)
            if max_uses is None:
                return None
        used = _nonneg_int(value.get("used")) or 0
        return {
            "days": days,
            "plan": plan,
            "max_uses": max_uses,
            "used": used,
            "expires": _clean_date(value.get("expires")),
        }

    def _load(self) -> dict[str, dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        codes: dict[str, dict] = {}
        for key, value in raw.items():
            if not isinstance(key, str):
                continue
            cleaned = clean_gift_code(key)
            if not cleaned:
                continue
            entry = self._load_entry(value)
            if entry is not None:
                codes[cleaned] = entry
        return codes

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    @staticmethod
    def _detail(code: str, entry: dict, today: str) -> dict:
        max_uses = entry.get("max_uses")
        used = int(entry.get("used", 0) or 0)
        remaining = None if max_uses is None else max(0, max_uses - used)
        expires = str(entry.get("expires", "") or "")
        expired = bool(expires) and today > expires
        exhausted = remaining is not None and remaining <= 0
        return {
            "code": code,
            "days": int(entry.get("days", 0)),
            "plan": str(entry.get("plan", "")),
            "max_uses": max_uses,
            "used": used,
            "remaining": remaining,
            "expires": expires,
            "expired": expired,
            "exhausted": exhausted,
            "active": not expired and not exhausted,
        }

    def lookup(self, code: str) -> dict | None:
        """One code with its used, remaining, expiry and active state."""
        cleaned = clean_gift_code(code)
        if not cleaned:
            return None
        today = _myanmar_today()
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return None
            return self._detail(cleaned, entry, today)

    def add(
        self,
        code: str,
        days: int,
        plan: str,
        max_uses: int | None = None,
        expires: str | None = None,
    ) -> str | None:
        """Add one new gift code, and return it written the way it is kept."""
        cleaned = clean_gift_code(code)
        plan_key = str(plan or "").strip().lower()
        parsed_days = _pos_int(days)
        if not cleaned or plan_key not in GIFT_PLAN_CHOICES:
            return None
        if parsed_days is None or parsed_days > MAX_GIFT_DAYS:
            return None
        parsed_max: int | None = None
        if max_uses not in (None, ""):
            parsed_max = _pos_int(max_uses)
            if parsed_max is None:
                return None
        expires_text = str(expires or "").strip()
        until = _clean_date(expires_text) if expires_text else ""
        if expires_text and not until:
            return None
        with self._lock:
            if cleaned in self._data:
                return None
            self._data[cleaned] = {
                "days": parsed_days,
                "plan": plan_key,
                "max_uses": parsed_max,
                "used": 0,
                "expires": until,
            }
            self._save()
        return cleaned

    def edit(
        self,
        code: str,
        days: int,
        plan: str,
        remaining: int | None,
        expires: str,
    ) -> bool:
        """Change a gift code's days, plan, uses left (None = unlimited) and expiry."""
        cleaned = clean_gift_code(code)
        plan_key = str(plan or "").strip().lower()
        parsed_days = _pos_int(days)
        if not cleaned or plan_key not in GIFT_PLAN_CHOICES:
            return False
        if parsed_days is None or parsed_days > MAX_GIFT_DAYS:
            return False
        parsed_remaining: int | None = None
        if remaining is not None:
            parsed_remaining = _nonneg_int(remaining)
            if parsed_remaining is None:
                return False
        expires_text = str(expires or "").strip()
        until = _clean_date(expires_text) if expires_text else ""
        if expires_text and not until:
            return False
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return False
            used = int(entry.get("used", 0) or 0)
            entry["days"] = parsed_days
            entry["plan"] = plan_key
            entry["max_uses"] = (
                None if parsed_remaining is None else used + parsed_remaining
            )
            entry["expires"] = until
            self._save()
            return True

    def claim(self, code: str) -> tuple[str, dict | None]:
        """Use one gift code once and return its details, or why it cannot be used."""
        cleaned = clean_gift_code(code)
        if not cleaned:
            return "missing", None
        today = _myanmar_today()
        with self._lock:
            entry = self._data.get(cleaned)
            if entry is None:
                return "missing", None
            detail = self._detail(cleaned, entry, today)
            if detail["expired"]:
                return "expired", detail
            if detail["exhausted"]:
                return "used_up", detail
            entry["used"] = int(entry.get("used", 0) or 0) + 1
            self._save()
            return "ok", self._detail(cleaned, entry, today)

    def remove(self, code: str) -> bool:
        cleaned = clean_gift_code(code)
        if not cleaned:
            return False
        with self._lock:
            if cleaned not in self._data:
                return False
            self._data.pop(cleaned, None)
            self._save()
            return True

    def items(self) -> list[dict]:
        """Every gift code with its fields and uses, sorted by code."""
        today = _myanmar_today()
        with self._lock:
            return [
                self._detail(code, entry, today)
                for code, entry in sorted(self._data.items())
            ]


class TrialClaims:
    """Who already used the free trial, kept in a small JSON file."""

    def __init__(self, path: Path = TRIALS_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> list[int]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        ids: list[int] = []
        for item in raw:
            try:
                ids.append(int(item))
            except (TypeError, ValueError):
                continue
        return ids

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def claimed(self, user_id: int) -> bool:
        with self._lock:
            return user_id in self._data

    def claim(self, user_id: int) -> bool:
        """Mark the trial used; False when it was already used."""
        with self._lock:
            if user_id in self._data:
                return False
            self._data.append(user_id)
            self._save()
            return True

    def reset(self, user_id: int) -> bool:
        """Let this user take the free trial again."""
        with self._lock:
            if user_id not in self._data:
                return False
            self._data.remove(user_id)
            self._save()
            return True
