"""Bot-wide switches the owner changes from the admin panel, kept in one file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from premium import TRIAL_DAYS
from referrals import BONUS_PER_INVITE

MAX_TRIAL_DAYS = 3650
MAX_AUTODELETE_MINUTES = 30 * 24 * 60
MAX_INVITE_BONUS = 1000


def _nonneg(value: object, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return number if number >= 0 else default


class BotSettings:
    """Maintenance, group auto, autodelete delay, trial, invite and error alerts."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()
        self._maintenance = False
        self._group_auto = False
        self._autodelete_minutes = 0
        self._trial_days = TRIAL_DAYS
        self._invite_bonus = BONUS_PER_INVITE
        self._error_alert = False
        self._error_alert_last = ""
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
        self._maintenance = self._data.get("maintenance") is True
        self._group_auto = self._data.get("group_auto") is True
        self._autodelete_minutes = min(
            _nonneg(self._data.get("autodelete_minutes"), 0),
            MAX_AUTODELETE_MINUTES,
        )
        self._trial_days = min(
            _nonneg(self._data.get("trial_days"), TRIAL_DAYS), MAX_TRIAL_DAYS
        )
        self._invite_bonus = min(
            _nonneg(self._data.get("invite_bonus"), BONUS_PER_INVITE),
            MAX_INVITE_BONUS,
        )
        self._error_alert = self._data.get("error_alert") is True
        self._error_alert_last = str(self._data.get("error_alert_last", "") or "")

    def as_dict(self) -> dict:
        with self._lock:
            return {
                "maintenance": self._maintenance,
                "group_auto": self._group_auto,
                "autodelete_minutes": self._autodelete_minutes,
                "trial_days": self._trial_days,
                "invite_bonus": self._invite_bonus,
                "error_alert": self._error_alert,
                "error_alert_last": self._error_alert_last,
            }

    def _store(self, name: str, value: object) -> None:
        with self._lock:
            setattr(self, "_" + name, value)
            self._data[name] = value
            self._save()

    @property
    def maintenance(self) -> bool:
        with self._lock:
            return self._maintenance

    @property
    def group_auto(self) -> bool:
        with self._lock:
            return self._group_auto

    @property
    def autodelete_minutes(self) -> int:
        with self._lock:
            return self._autodelete_minutes

    @property
    def trial_days(self) -> int:
        with self._lock:
            return self._trial_days

    @property
    def invite_bonus(self) -> int:
        with self._lock:
            return self._invite_bonus

    @property
    def error_alert(self) -> bool:
        with self._lock:
            return self._error_alert

    @property
    def error_alert_last(self) -> str:
        with self._lock:
            return self._error_alert_last

    def set_maintenance(self, on: bool) -> None:
        self._store("maintenance", bool(on))

    def set_group_auto(self, on: bool) -> None:
        self._store("group_auto", bool(on))

    def set_autodelete(self, minutes: int) -> None:
        self._store(
            "autodelete_minutes", min(max(0, minutes), MAX_AUTODELETE_MINUTES)
        )

    def set_trial_days(self, days: int) -> None:
        self._store("trial_days", min(max(0, days), MAX_TRIAL_DAYS))

    def set_invite_bonus(self, count: int) -> None:
        self._store("invite_bonus", min(max(0, count), MAX_INVITE_BONUS))

    def set_error_alert(self, on: bool) -> None:
        self._store("error_alert", bool(on))

    def set_error_alert_last(self, when: str) -> None:
        self._store("error_alert_last", str(when or ""))

    def update(self, **changes: object) -> dict:
        """Change any of the settings, save them and return them all."""
        with self._lock:
            for name in ("maintenance", "group_auto", "error_alert"):
                if name in changes:
                    value = bool(changes[name])
                    setattr(self, "_" + name, value)
                    self._data[name] = value
            for name in ("autodelete_minutes", "trial_days", "invite_bonus"):
                if name in changes:
                    value = max(0, int(str(changes[name]).strip()))
                    if name == "autodelete_minutes":
                        value = min(value, MAX_AUTODELETE_MINUTES)
                    elif name == "trial_days":
                        value = min(value, MAX_TRIAL_DAYS)
                    elif name == "invite_bonus":
                        value = min(value, MAX_INVITE_BONUS)
                    setattr(self, "_" + name, value)
                    self._data[name] = value
            self._save()
            return {
                "maintenance": self._maintenance,
                "group_auto": self._group_auto,
                "autodelete_minutes": self._autodelete_minutes,
                "trial_days": self._trial_days,
                "invite_bonus": self._invite_bonus,
                "error_alert": self._error_alert,
                "error_alert_last": self._error_alert_last,
            }
