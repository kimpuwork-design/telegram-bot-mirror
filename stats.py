"""Bot-wide counters and memory figures for the owner's admin panel."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path("stats.json")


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
            "downloads": int(raw.get("downloads", 0) or 0),
            "failed_links": int(raw.get("failed_links", 0) or 0),
            "users": [str(user) for user in users],
        }

    def _save(self) -> None:
        try:
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def see_user(self, user_id: int) -> None:
        with self._lock:
            key = str(user_id)
            if key not in self._data["users"]:
                self._data["users"].append(key)
                self._save()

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


def memory_free() -> tuple[float, float] | None:
    """(available MB, total MB) from /proc/meminfo, or None off Linux."""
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
