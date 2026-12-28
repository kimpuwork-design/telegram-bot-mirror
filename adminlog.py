"""In-memory ring buffer of recent warnings and errors for the admin panel."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

MAX_ENTRIES = 200


class LogBuffer(logging.Handler):
    """Keeps the newest warnings and errors in memory, for the owner's panel."""

    def __init__(self, capacity: int = MAX_ENTRIES) -> None:
        super().__init__(level=logging.WARNING)
        self.capacity = capacity
        self._lock = threading.Lock()
        self._entries: list[dict] = []

    def emit(self, record: logging.LogRecord) -> None:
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
            self._entries.append(entry)
            if len(self._entries) > self.capacity:
                del self._entries[:-self.capacity]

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
