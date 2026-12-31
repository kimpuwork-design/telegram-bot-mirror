"""Keeps each user's settings, history and follows in one note in their chat.

Nothing is kept on the server disk: the note message, pinned in the user's
private chat with the bot, carries the data, and a copy lives in memory while
the bot runs. If the user deletes the note, their records start over.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import zlib
from dataclasses import dataclass, field
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

import i18n
from history import Entry

log = logging.getLogger(__name__)

NOTE_MARKER = "KLS1:"
MAX_HISTORY = 20
MAX_FOLLOWS = 10
SAVE_DELAY_SECONDS = 0.8


@dataclass
class _Record:
    lang: str | None = None
    quality: str | None = None
    bitrate: int | None = None
    platform_quality: dict[str, str] = field(default_factory=dict)
    history: list[dict[str, str]] = field(default_factory=list)
    follows: list[dict[str, str]] = field(default_factory=list)
    report: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "l": self.lang,
            "q": self.quality,
            "b": self.bitrate,
            "pq": self.platform_quality,
            "h": self.history,
            "w": self.follows,
            "r": self.report,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "_Record":
        if not isinstance(raw, dict):
            return cls()

        def pairs(key: str) -> list[dict[str, str]]:
            items = raw.get(key)
            out: list[dict[str, str]] = []
            if isinstance(items, list):
                for item in items:
                    if (
                        isinstance(item, dict)
                        and isinstance(item.get("u"), str)
                        and isinstance(item.get("t"), str)
                    ):
                        out.append({"u": item["u"], "t": item["t"]})
            return out

        follows: list[dict[str, str]] = []
        raw_follows = raw.get("w")
        if isinstance(raw_follows, list):
            for item in raw_follows:
                if (
                    isinstance(item, dict)
                    and isinstance(item.get("u"), str)
                    and isinstance(item.get("t"), str)
                    and isinstance(item.get("s"), str)
                ):
                    follows.append(
                        {"u": item["u"], "t": item["t"], "s": item["s"]}
                    )

        lang = raw.get("l")
        quality = raw.get("q")
        bitrate = raw.get("b")
        report = raw.get("r")
        platform_quality: dict[str, str] = {}
        raw_platforms = raw.get("pq")
        if isinstance(raw_platforms, dict):
            for key, value in raw_platforms.items():
                if (
                    isinstance(key, str)
                    and key
                    and isinstance(value, str)
                    and value in ("360", "720", "1080", "best")
                ):
                    platform_quality[key] = value
        return cls(
            lang=lang if isinstance(lang, str) else None,
            quality=quality if isinstance(quality, str) else None,
            bitrate=bitrate if isinstance(bitrate, int) else None,
            platform_quality=platform_quality,
            history=pairs("h")[:MAX_HISTORY],
            follows=follows[:MAX_FOLLOWS],
            report=report if isinstance(report, str) else None,
        )


def _encode(record: _Record) -> str:
    raw = json.dumps(
        record.as_dict(), ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii")


NOTE_LIMIT = 4000
TITLE_LIMIT = 80


def _note_text(record: _Record, lang: str) -> str:
    return i18n.t(
        lang,
        "chat_note",
        quality=record.quality or "best",
        bitrate=record.bitrate or 192,
        history=len(record.history),
        follows=len(record.follows),
        marker=NOTE_MARKER,
        payload=_encode(record),
    )


def _fitted_note(record: _Record, lang: str) -> str:
    """The note text, trimmed only as much as needed to fit one message."""
    history = [dict(item) for item in record.history]
    follows = [dict(item) for item in record.follows]

    def render() -> str:
        candidate = _Record(
            lang=record.lang,
            quality=record.quality,
            bitrate=record.bitrate,
            platform_quality=dict(record.platform_quality),
            history=history,
            follows=follows,
            report=record.report,
        )
        return _note_text(candidate, lang)

    text = render()
    if len(text) <= NOTE_LIMIT:
        return text
    for item in history:
        item["t"] = item["t"][:TITLE_LIMIT]
    for item in follows:
        item["t"] = item["t"][:TITLE_LIMIT]
    text = render()
    while len(text) > NOTE_LIMIT:
        if history:
            history.pop()
        elif len(follows) > 1:
            follows.pop()
        else:
            return text
        text = render()
    return text


def _decode(payload: str) -> _Record:
    try:
        packed = base64.urlsafe_b64decode(payload.encode("ascii"))
        raw = json.loads(zlib.decompress(packed).decode("utf-8"))
    except Exception:
        return _Record()
    return _Record.from_dict(raw)


class ChatNotes:
    """Per-user data kept in a single editable note message in the user's chat."""

    def __init__(self, bot: Bot | None = None) -> None:
        self._bot = bot
        self._records: dict[int, _Record] = {}
        self._note_ids: dict[int, int] = {}
        self._versions: dict[int, int] = {}
        self._tasks: dict[int, asyncio.Task] = {}
        self._locks: dict[int, asyncio.Lock] = {}
        self._loads: dict[int, asyncio.Lock] = {}

    def set_bot(self, bot: Bot) -> None:
        self._bot = bot

    def _record(self, user_id: int) -> _Record:
        return self._records.setdefault(user_id, _Record())

    def _peek(self, user_id: int) -> _Record | None:
        """The loaded record, without creating one before ensure() has run."""
        return self._records.get(user_id)

    # ------------------------------------------------------------- loading

    async def ensure(self, user_id: int) -> None:
        """Load the user's data from their chat note the first time we see them."""
        if user_id in self._records:
            return
        lock = self._loads.setdefault(user_id, asyncio.Lock())
        async with lock:
            if user_id in self._records:
                return
            record = _Record()
            note_id: int | None = None
            if self._bot is not None:
                try:
                    chat = await self._bot.get_chat(user_id)
                    pinned = getattr(chat, "pinned_message", None)
                    text = getattr(pinned, "text", None) if pinned is not None else None
                    if isinstance(text, str) and NOTE_MARKER in text:
                        payload = text.split(NOTE_MARKER, 1)[1].strip().split()[0]
                        record = _decode(payload)
                        note_id = getattr(pinned, "message_id", None)
                except TelegramAPIError as exc:
                    log.info("could not read chat note for %s: %s", user_id, exc)
                except Exception:
                    log.exception("reading chat note failed for %s", user_id)
            self._records[user_id] = record
            if isinstance(note_id, int):
                self._note_ids[user_id] = note_id

    # ------------------------------------------------------------- getters

    def language(self, user_id: int) -> str | None:
        record = self._peek(user_id)
        value = record.lang if record is not None else None
        return value if isinstance(value, str) else None

    def quality(self, user_id: int) -> str | None:
        record = self._peek(user_id)
        value = record.quality if record is not None else None
        return value if value in ("360", "720", "1080", "best") else None

    def bitrate(self, user_id: int) -> int | None:
        record = self._peek(user_id)
        value = record.bitrate if record is not None else None
        return value if value in (128, 192, 320) else None

    def platform_quality(self, user_id: int) -> dict[str, str]:
        record = self._peek(user_id)
        return dict(record.platform_quality) if record is not None else {}

    def platform_quality_for(self, user_id: int, platform: str) -> str | None:
        record = self._peek(user_id)
        value = record.platform_quality.get(platform) if record is not None else None
        return value if value in ("360", "720", "1080", "best") else None

    def recent(self, user_id: int) -> list[Entry]:
        record = self._peek(user_id)
        if record is None:
            return []
        return [
            Entry(url=item["u"], title=item["t"])
            for item in record.history
        ]

    def follows(self, user_id: int) -> list[tuple[str, str, str]]:
        record = self._peek(user_id)
        if record is None:
            return []
        return [
            (item["u"], item["t"], item["s"])
            for item in record.follows
        ]

    # ------------------------------------------------------------- setters

    def set_language(self, user_id: int, lang: str) -> None:
        self._record(user_id).lang = lang
        self._touch(user_id)

    def set_quality(self, user_id: int, quality: str) -> None:
        self._record(user_id).quality = quality
        self._touch(user_id)

    def set_bitrate(self, user_id: int, bitrate: int) -> None:
        self._record(user_id).bitrate = bitrate
        self._touch(user_id)

    def set_platform_quality(self, user_id: int, platform: str, quality: str) -> None:
        if quality not in ("360", "720", "1080", "best"):
            return
        self._record(user_id).platform_quality[platform] = quality
        self._touch(user_id)

    def clear_platform_quality(self, user_id: int, platform: str) -> None:
        record = self._record(user_id)
        if record.platform_quality.pop(platform, None) is not None:
            self._touch(user_id)

    def add_history(self, user_id: int, url: str, title: str) -> None:
        record = self._record(user_id)
        items = [item for item in record.history if item["u"] != url]
        items.insert(0, {"u": url, "t": title})
        record.history = items[:MAX_HISTORY]
        self._touch(user_id)

    def clear(self, user_id: int, what: str) -> dict[str, int]:
        """Delete saved records; what is history, follows or all."""
        record = self._record(user_id)
        names = ["history", "follows"] if what == "all" else [what]
        removed: dict[str, int] = {}
        for name in names:
            if name == "history":
                removed[name] = len(record.history)
                record.history = []
            elif name == "follows":
                removed[name] = len(record.follows)
                record.follows = []
        if any(removed.values()):
            self._touch(user_id)
        return removed

    def add_follow(self, user_id: int, url: str, title: str, seen: str) -> bool:
        record = self._record(user_id)
        if any(item["u"] == url for item in record.follows):
            return False
        if len(record.follows) >= MAX_FOLLOWS:
            return False
        record.follows.append({"u": url, "t": title, "s": seen})
        self._touch(user_id)
        return True

    def remove_follow(
        self, user_id: int, index: int
    ) -> tuple[str, str, str] | None:
        record = self._record(user_id)
        if not 0 <= index < len(record.follows):
            return None
        item = record.follows.pop(index)
        self._touch(user_id)
        return item["u"], item["t"], item["s"]

    def set_follow_seen(self, user_id: int, url: str, seen: str) -> None:
        record = self._record(user_id)
        for item in record.follows:
            if item["u"] == url and item["s"] != seen:
                item["s"] = seen
                self._touch(user_id)
                return

    def report_day(self, user_id: int) -> str | None:
        """The ISO date this user's chat note last recorded a weekly report."""
        record = self._peek(user_id)
        value = record.report if record is not None else None
        return value if isinstance(value, str) else None

    def set_report_day(self, user_id: int, day: str) -> None:
        record = self._record(user_id)
        if record.report != day:
            record.report = day
            self._touch(user_id)

    # ------------------------------------------------------------- saving

    def _touch(self, user_id: int) -> None:
        self._versions[user_id] = self._versions.get(user_id, 0) + 1
        if self._bot is None:
            return
        task = self._tasks.get(user_id)
        if task is not None and not task.done():
            return
        with contextlib.suppress(RuntimeError):
            self._tasks[user_id] = asyncio.get_running_loop().create_task(
                self._save_loop(user_id)
            )

    async def _save_loop(self, user_id: int) -> None:
        try:
            while True:
                await asyncio.sleep(SAVE_DELAY_SECONDS)
                version = self._versions.get(user_id, 0)
                await self._save(user_id)
                if self._versions.get(user_id, 0) == version:
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("saving chat note failed for %s", user_id)
        finally:
            if self._tasks.get(user_id) is asyncio.current_task():
                self._tasks.pop(user_id, None)

    async def _save(self, user_id: int) -> None:
        if self._bot is None:
            return
        lock = self._locks.setdefault(user_id, asyncio.Lock())
        async with lock:
            record = self._record(user_id)
            lang = record.lang if record.lang in i18n.LANGS else i18n.DEFAULT
            text = _fitted_note(record, lang)
            note_id = self._note_ids.get(user_id)
            if note_id is not None:
                try:
                    await self._bot.edit_message_text(
                        text=text, chat_id=user_id, message_id=note_id
                    )
                    return
                except TelegramAPIError as exc:
                    if "message is not modified" in str(exc).lower():
                        return
                    log.info("note edit failed for %s: %s", user_id, exc)
                    self._note_ids.pop(user_id, None)
            try:
                sent = await self._bot.send_message(
                    user_id, text, disable_web_page_preview=True
                )
            except TelegramAPIError as exc:
                log.info("could not send chat note to %s: %s", user_id, exc)
                return
            self._note_ids[user_id] = sent.message_id
            with contextlib.suppress(TelegramAPIError):
                await self._bot.pin_chat_message(
                    chat_id=user_id,
                    message_id=sent.message_id,
                    disable_notification=True,
                )
