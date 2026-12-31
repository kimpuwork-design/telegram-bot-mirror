"""In-memory ring buffer of recent warnings and errors for the admin panel."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

MAX_ENTRIES = 200


class LogBuffer(logging.Handler):
    """Keeps the newest warnings and errors in memory, for the owner's panel."""

    def __init__(self, capacity: int = MAX_ENTRIES) -> None:
        super().__init__(level=logging.INFO)
        self._polling: dict | None = None
        self._failures = 0
        self.capacity = capacity
        self._lock = threading.Lock()
        self._entries: list[dict] = []
        self._error_seq = 0

    def emit(self, record: logging.LogRecord) -> None:
        dispatcher = record.name == "aiogram.dispatcher"
        if record.levelno < logging.WARNING and not dispatcher:
            return
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        if record.exc_info and record.exc_info[1] is not None:
            error = record.exc_info[1]
            message = f"{message} ({type(error).__name__}: {error})"
        entry = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": message[:500],
        }
        with self._lock:
            previous = self._polling
            if dispatcher and message.startswith(
                (
                    "Failed to fetch updates - TelegramNetworkError:",
                    "Failed to fetch updates - TelegramServerError:",
                )
            ):
                self._failures += 1
                entry["level"] = "WARNING"
                entry["message"] = f"Telegram ပြန်ချိတ်နေသည် ({self._failures} ကြိမ် မအောင်မြင်) — {message[:350]}"
                self._polling = entry
            elif dispatcher and previous and message.startswith("Connection established"):
                entry["level"] = "WARNING"
                entry["message"] = f"Telegram ပြန်ချိတ်ပြီးပါပြီ ({self._failures} ကြိမ် မအောင်မြင်ခဲ့ပါ) — {previous['message'].partition(' — ')[2]}"
                self._failures = 0
                self._polling = None
            elif record.levelno < logging.WARNING:
                return
            elif dispatcher and previous and message.startswith("Sleep for ") and "try again" in message:
                return
            else:
                previous = None
            if previous is not None:
                self._entries = [item for item in self._entries if item is not previous]
            self._entries.append(entry)
            if len(self._entries) > self.capacity:
                del self._entries[:-self.capacity]
            if entry["level"] in ("ERROR", "CRITICAL"):
                self._error_seq += 1
                entry["seq"] = self._error_seq

    def last_error_seq(self) -> int:
        """The newest ERROR/CRITICAL sequence number seen so far."""
        with self._lock:
            return self._error_seq

    def errors_since(self, seq: int = 0) -> tuple[list[dict], int]:
        """ERROR/CRITICAL entries newer than seq, oldest first, and the newest seq."""
        with self._lock:
            latest = self._error_seq
            items = [
                dict(item)
                for item in self._entries
                if item.get("level") in ("ERROR", "CRITICAL")
                and int(item.get("seq", 0) or 0) > seq
            ]
        return items, latest

    def entries(self, limit: int = 100) -> list[dict]:
        """The newest entries first."""
        with self._lock:
            items = list(self._entries)
        items.reverse()
        return items[:limit]

    def counts(self) -> dict:
        with self._lock:
            items = list(self._entries)
        errors = sum(
            1 for item in items if item["level"] in ("ERROR", "CRITICAL")
        )
        return {"errors": errors, "warnings": len(items) - errors}
