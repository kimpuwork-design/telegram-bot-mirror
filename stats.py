"""Bot-wide counters and memory figures for the owner's admin panel."""

from __future__ import annotations

import json
import math
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path("stats.json")
PLATFORM_STATS_PATH = Path("platform_stats.json")
GROWTH_PATH = Path("growth.json")
GROWTH_KEEP_DAYS = 60
MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))


def _safe_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


@dataclass(frozen=True)
class Stats:
    downloads: int
    users: int
    failed_links: int


class StatsStore:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        users = raw.get("users") if isinstance(raw.get("users"), list) else []
        return {
            "downloads": _safe_int(raw.get("downloads"), 0),
            "failed_links": _safe_int(raw.get("failed_links"), 0),
            "users": [str(user) for user in users],
        }

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def see_user(self, user_id: int) -> bool:
        """Remember a user, True when this id was not seen before."""
        with self._lock:
            key = str(user_id)
            if key in self._data["users"]:
                return False
            self._data["users"].append(key)
            self._save()
            return True

    def add_download(self) -> None:
        with self._lock:
            self._data["downloads"] += 1
            self._save()

    def add_failed_link(self) -> None:
        with self._lock:
            self._data["failed_links"] += 1
            self._save()

    def read(self) -> Stats:
        with self._lock:
            return Stats(
                downloads=self._data["downloads"],
                users=len(self._data["users"]),
                failed_links=self._data["failed_links"],
            )

    def user_ids(self) -> list[int]:
        """Every user id the bot has seen, for owner broadcasts."""
        with self._lock:
            raw = list(self._data["users"])
        ids: list[int] = []
        for user in raw:
            try:
                ids.append(int(user))
            except (TypeError, ValueError):
                continue
        return ids


class PlatformStats:
    """Successful downloads counted per platform, kept in a small JSON file."""

    def __init__(self, path: Path = PLATFORM_STATS_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict[str, int]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        counts: dict[str, int] = {}
        for key, value in raw.items():
            try:
                count = int(value)
            except (TypeError, ValueError):
                continue
            if count > 0:
                counts[str(key)] = count
        return counts

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def add(self, platform_key: str) -> None:
        with self._lock:
            self._data[platform_key] = self._data.get(platform_key, 0) + 1
            self._save()

    def items(self) -> list[tuple[str, int]]:
        """Every platform with its count, most downloaded first."""
        with self._lock:
            rows = list(self._data.items())
        rows.sort(key=lambda row: (-row[1], row[0]))
        return rows


class DailyGrowth:
    """Per-day downloads, new users and money totals, kept in a small JSON file."""

    def __init__(self, path: Path = GROWTH_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    @staticmethod
    def _today() -> str:
        """The Myanmar calendar day, the way the panel shows dates."""
        return datetime.now(MYANMAR_TZ).date().isoformat()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"days": {}}
        days = raw.get("days") if isinstance(raw, dict) else None
        if not isinstance(days, dict):
            return {"days": {}}
        cleaned: dict[str, dict] = {}
        for day, entry in days.items():
            if not isinstance(entry, dict):
                continue
            cleaned[str(day)] = {
                "downloads": _safe_int(entry.get("downloads"), 0),
                "users": _safe_int(entry.get("users"), 0),
                "Ks": _safe_int(entry.get("Ks"), 0),
                "USDT": _safe_float(entry.get("USDT"), 0.0),
            }
        return {"days": cleaned}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def _day(self) -> dict:
        """Caller holds the lock."""
        days = self._data.setdefault("days", {})
        key = self._today()
        if key not in days:
            days[key] = {"downloads": 0, "users": 0, "Ks": 0, "USDT": 0.0}
        return days[key]

    def _prune(self) -> None:
        """Caller holds the lock. Keeps the newest days only."""
        days = self._data.get("days", {})
        if len(days) <= GROWTH_KEEP_DAYS:
            return
        keep = sorted(days)[-GROWTH_KEEP_DAYS:]
        self._data["days"] = {day: days[day] for day in keep}

    def add_download(self) -> None:
        with self._lock:
            self._day()["downloads"] += 1
            self._prune()
            self._save()

    def add_user(self) -> None:
        with self._lock:
            self._day()["users"] += 1
            self._prune()
            self._save()

    def add_money(self, amount: int | float, currency: str) -> None:
        if isinstance(amount, float) and not math.isfinite(amount):
            return
        with self._lock:
            entry = self._day()
            if currency == "Ks":
                entry["Ks"] += int(amount)
            elif currency == "USDT":
                entry["USDT"] = round(entry["USDT"] + float(amount), 2)
            else:
                return
            self._prune()
            self._save()

    def recent(self, days: int = 7) -> list[dict]:
        """The last days, oldest first, with days that have no record filled in."""
        today = datetime.now(MYANMAR_TZ).date()
        keys = [
            (today - timedelta(days=offset)).isoformat()
            for offset in range(days - 1, -1, -1)
        ]
        with self._lock:
            stored = self._data.get("days", {})
            rows = []
            for key in keys:
                entry = stored.get(key) or {}
                rows.append(
                    {
                        "date": key,
                        "downloads": int(entry.get("downloads", 0) or 0),
                        "users": int(entry.get("users", 0) or 0),
                        "Ks": int(entry.get("Ks", 0) or 0),
                        "USDT": float(entry.get("USDT", 0) or 0),
                    }
                )
        return rows


class ReportState:
    """The date on which the owner's weekly report was last sent."""

    def __init__(self, path: Path) -> None:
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

    def last(self) -> str:
        """The ISO date the report last went out, or an empty string."""
        with self._lock:
            value = self._data.get("last", "")
        return str(value) if isinstance(value, str) else ""

    def mark(self, day: str) -> None:
        with self._lock:
            self._data["last"] = day
            self._save()


def process_memory_mb() -> float | None:
    """This Python process's resident memory in MB, or None off Linux."""
    try:
        lines = Path("/proc/self/status").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("VmRSS:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return int(parts[1]) / 1024
    return None


def _read_limit(path: Path) -> int | None:
    """Read a cgroup memory limit, ignoring the Linux unlimited sentinel."""
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if value == "max":
        return None
    try:
        limit = int(value)
    except ValueError:
        return None
    if limit <= 0 or limit >= 1 << 60:
        return None
    return limit


def memory_free() -> tuple[float, float] | None:
    """(available MB, total MB), preferring the container's cgroup limit."""
    for directory, used_name, limit_name in (
        (Path("/sys/fs/cgroup"), "memory.current", "memory.max"),
        (
            Path("/sys/fs/cgroup/memory"),
            "memory.usage_in_bytes",
            "memory.limit_in_bytes",
        ),
    ):
        limit = _read_limit(directory / limit_name)
        if limit is None:
            continue
        try:
            used = int((directory / used_name).read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        if used >= 0:
            total_mb = limit / (1024 * 1024)
            free_mb = max(0.0, (limit - used) / (1024 * 1024))
            return free_mb, total_mb

    try:
        lines = Path("/proc/meminfo").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    info: dict[str, int] = {}
    for line in lines:
        name, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            info[name.strip()] = int(parts[0])  # kB
    total = info.get("MemTotal")
    free = info.get("MemAvailable")
    if free is None:
        free = info.get("MemFree")
    if not total or free is None:
        return None
    return free / 1024, total / 1024
