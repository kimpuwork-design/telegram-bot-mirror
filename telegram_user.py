"""Signs in with a user's own Telegram account to reach private chats.

The Bot API only sees chats the bot itself is a member of, so a paid or
invite-only channel is out of reach. A MTProto session made with the user's
own account can read those posts and download their media.
"""

from __future__ import annotations

import contextlib
import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path

_TELETHON_READY = False


def _load_telethon() -> None:
    """Import telethon on first use, so the bot starts with less memory."""
    global _TELETHON_READY
    if _TELETHON_READY:
        return
    global TelegramClient, utils, StringSession, types
    global AuthKeyUnregisteredError, ChannelPrivateError, FloodWaitError
    global PasswordHashInvalidError, PhoneCodeExpiredError, PhoneCodeInvalidError
    global SessionPasswordNeededError, UsernameInvalidError, UsernameNotOccupiedError
    from telethon import TelegramClient, utils
    from telethon.errors import (
        AuthKeyUnregisteredError,
        ChannelPrivateError,
        FloodWaitError,
        PasswordHashInvalidError,
        PhoneCodeExpiredError,
        PhoneCodeInvalidError,
        SessionPasswordNeededError,
        UsernameInvalidError,
        UsernameNotOccupiedError,
    )
    from telethon.sessions import StringSession
    from telethon.tl import types

    _TELETHON_READY = True


DEFAULT_PATH = Path("tg_sessions.json")
ALBUM_SPAN = 20
MEDIA_SCAN_LIMIT = 100

KIND_SUFFIX = {
    "video": ".mp4",
    "video_note": ".mp4",
    "animation": ".mp4",
    "photo": ".jpg",
    "audio": ".mp3",
    "voice": ".ogg",
    "document": ".bin",
}


class AccountError(RuntimeError):
    """Signing in or reading a post with the user's account did not work."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class PasswordNeeded(AccountError):
    """The account has two-step verification turned on."""

    def __init__(self) -> None:
        super().__init__("password")


class Cancelled(Exception):
    """The user pressed the stop button while the file was downloading."""


@dataclass(frozen=True)
class Account:
    api_id: int
    api_hash: str
    session: str


@dataclass(frozen=True)
class Post:
    path: Path
    title: str
    kind: str
    size: int


@dataclass(frozen=True)
class ChatInfo:
    source: str
    title: str
    kind: str


@dataclass(frozen=True)
class MediaItem:
    message_id: int
    title: str
    kind: str


class SessionStore:
    """The signed-in accounts, one per Telegram user id, in a JSON file."""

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

    def get(self, user_id: int) -> Account | None:
        with self._lock:
            raw = self._data.get(str(user_id))
        if not isinstance(raw, dict):
            return None
        try:
            api_id = int(raw.get("api_id", 0))
        except (TypeError, ValueError):
            return None
        api_hash = raw.get("api_hash")
        session = raw.get("session")
        if not api_id or not isinstance(api_hash, str) or not isinstance(session, str):
            return None
        if not api_hash or not session:
            return None
        return Account(api_id=api_id, api_hash=api_hash, session=session)

    def save(self, user_id: int, account: Account) -> None:
        with self._lock:
            self._data[str(user_id)] = {
                "api_id": account.api_id,
                "api_hash": account.api_hash,
                "session": account.session,
            }
            self._save()

    def remove(self, user_id: int) -> bool:
        with self._lock:
            existed = self._data.pop(str(user_id), None) is not None
            if existed:
                self._save()
        return existed


@dataclass
class _Pending:
    client: TelegramClient
    api_id: int
    api_hash: str
    phone: str
    phone_code_hash: str


_pending: dict[int, _Pending] = {}


def _new_client(session: str, api_id: int, api_hash: str) -> TelegramClient:
    _load_telethon()
    return TelegramClient(
        StringSession(session),
        api_id,
        api_hash,
        device_model="KLS Downloader",
        system_version="1.0",
        app_version="1.0",
    )


async def _close(client: TelegramClient) -> None:
    with contextlib.suppress(Exception):
        await client.disconnect()


async def request_code(user_id: int, api_id: int, api_hash: str, phone: str) -> None:
    """Ask Telegram to send the login code to this phone number."""
    _load_telethon()
    client = _new_client("", api_id, api_hash)
    try:
        await client.connect()
        sent = await client.send_code_request(phone)
    except FloodWaitError as exc:
        await _close(client)
        raise AccountError("flood") from exc
    except Exception as exc:
        await _close(client)
        raise AccountError("phone") from exc

    old = _pending.pop(user_id, None)
    if old is not None:
        await _close(old.client)
    _pending[user_id] = _Pending(
        client, api_id, api_hash, phone, getattr(sent, "phone_code_hash", "")
    )


async def submit_code(user_id: int, code: str) -> Account:
    """Finish signing in with the code Telegram sent to the phone."""
    _load_telethon()
    pending = _pending.get(user_id)
    if pending is None:
        raise AccountError("expired")
    try:
        await pending.client.sign_in(
            phone=pending.phone,
            code=code,
            phone_code_hash=pending.phone_code_hash,
        )
    except SessionPasswordNeededError as exc:
        raise PasswordNeeded() from exc
    except (PhoneCodeInvalidError, PhoneCodeExpiredError) as exc:
        raise AccountError("code") from exc
    except FloodWaitError as exc:
        raise AccountError("flood") from exc
    except Exception as exc:
        raise AccountError("login") from exc
    return await _finish(user_id, pending)


async def submit_password(user_id: int, password: str) -> Account:
    """Finish signing in with the account's two-step verification password."""
    _load_telethon()
    pending = _pending.get(user_id)
    if pending is None:
        raise AccountError("expired")
    try:
        await pending.client.sign_in(password=password)
    except PasswordHashInvalidError as exc:
        raise AccountError("password") from exc
    except FloodWaitError as exc:
        raise AccountError("flood") from exc
    except Exception as exc:
        raise AccountError("login") from exc
    return await _finish(user_id, pending)


async def _finish(user_id: int, pending: _Pending) -> Account:
    session = pending.client.session.save()
    await _close(pending.client)
    _pending.pop(user_id, None)
    return Account(api_id=pending.api_id, api_hash=pending.api_hash, session=session)


async def cancel(user_id: int) -> None:
    """Forget a half finished login."""
    pending = _pending.pop(user_id, None)
    if pending is not None:
        await _close(pending.client)


async def revoke(account: Account) -> None:
    """Log the session out on Telegram's side."""
    client = _new_client(account.session, account.api_id, account.api_hash)
    try:
        await client.connect()
        await client.log_out()
    except Exception:
        pass
    finally:
        await _close(client)


async def _connected(account: Account) -> TelegramClient:
    """A connected client for the account, checked to still be signed in."""
    _load_telethon()
    client = _new_client(account.session, account.api_id, account.api_hash)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise AccountError("login_again")
    except AuthKeyUnregisteredError as exc:
        await _close(client)
        raise AccountError("login_again") from exc
    except BaseException:
        await _close(client)
        raise
    return client


async def _entity_for(client: TelegramClient, chat_ref: str | int):
    _load_telethon()
    try:
        return await client.get_entity(chat_ref)
    except (
        ChannelPrivateError,
        UsernameInvalidError,
        UsernameNotOccupiedError,
        ValueError,
    ) as exc:
        raise AccountError("no_access") from exc
    except FloodWaitError as exc:
        raise AccountError("flood") from exc
    except Exception as exc:
        raise AccountError("no_access") from exc


async def list_chats(account: Account) -> list[ChatInfo]:
    """Every channel and group the account is in, newest first."""
    _load_telethon()
    client = await _connected(account)
    try:
        try:
            dialogs = await client.get_dialogs()
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("dialogs") from exc
        chats: list[ChatInfo] = []
        for dialog in dialogs:
            entity = getattr(dialog, "entity", None)
            if not isinstance(entity, (types.Channel, types.Chat)):
                continue
            title = getattr(entity, "title", None) or getattr(dialog, "name", None)
            if not title:
                continue
            kind = "channel" if getattr(entity, "broadcast", False) else "group"
            try:
                source = str(utils.get_peer_id(entity))
            except Exception:
                continue
            chats.append(ChatInfo(source=source, title=title, kind=kind))
        return chats
    finally:
        await _close(client)


async def list_media(
    account: Account,
    chat_ref: str | int,
    limit: int = 10,
) -> list[MediaItem]:
    """The latest media posts of one chat, newest first."""
    _load_telethon()
    client = await _connected(account)
    try:
        entity = await _entity_for(client, chat_ref)
        items: list[MediaItem] = []
        try:
            async for message in client.iter_messages(
                entity, limit=MEDIA_SCAN_LIMIT
            ):
                kind = _kind_of(message)
                message_id = getattr(message, "id", 0)
                if kind is None or not message_id:
                    continue
                items.append(
                    MediaItem(
                        message_id=message_id,
                        title=_post_title(message, f"{kind}-{message_id}"),
                        kind=kind,
                    )
                )
                if len(items) >= limit:
                    break
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("no_access") from exc
        return items
    finally:
        await _close(client)


def _kind_of(message: object) -> str | None:
    _load_telethon()
    for name in ("photo", "video_note", "video", "animation", "voice", "audio", "document"):
        if getattr(message, name, None):
            return name
    media = getattr(message, "media", None)
    if media is None:
        return None
    if isinstance(media, types.MessageMediaPhoto):
        return "photo"
    if isinstance(media, types.MessageMediaDocument):
        document = getattr(media, "document", None)
        for attribute in getattr(document, "attributes", []) or []:
            if isinstance(attribute, types.DocumentAttributeVideo):
                return "video_note" if attribute.round_message else "video"
            if isinstance(attribute, types.DocumentAttributeAudio):
                return "voice" if attribute.voice else "audio"
            if isinstance(attribute, types.DocumentAttributeAnimated):
                return "animation"
        return "document"
    return None


def _safe_name(file_name: str | None, kind: str, message_id: int) -> str:
    name = Path(file_name).name if file_name else ""
    suffix = Path(name).suffix or KIND_SUFFIX.get(kind, ".bin")
    stem = Path(name).stem if name else ""
    safe = re.sub(r"[^\w.\- ]+", "_", stem).strip()
    if not safe:
        safe = f"{kind}-{message_id}"
    return f"{safe[:80]}{suffix}"


def _post_title(message: object, fallback: str) -> str:
    raw = getattr(message, "message", None) or ""
    first = raw.strip().splitlines()[0].strip() if raw.strip() else ""
    if not first:
        return fallback
    return first[:120]


async def resolve_post(
    account: Account,
    chat_ref: str | int,
    message_id: int,
) -> list[int]:
    """The media message ids of the post, or of its whole album when it is in one."""
    _load_telethon()
    client = _new_client(account.session, account.api_id, account.api_hash)
    await client.connect()
    try:
        try:
            if not await client.is_user_authorized():
                raise AccountError("login_again")
        except AuthKeyUnregisteredError as exc:
            raise AccountError("login_again") from exc

        try:
            entity = await client.get_entity(chat_ref)
        except (
            ChannelPrivateError,
            UsernameInvalidError,
            UsernameNotOccupiedError,
            ValueError,
        ) as exc:
            raise AccountError("no_access") from exc
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("no_access") from exc

        try:
            message = await client.get_messages(entity, ids=message_id)
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("no_access") from exc
        if message is None or not getattr(message, "id", 0):
            raise AccountError("not_found")

        has_media = _kind_of(message) is not None
        grouped_id = getattr(message, "grouped_id", None)
        if not grouped_id:
            if not has_media:
                raise AccountError("no_media")
            return [message.id]

        try:
            nearby = await client.get_messages(
                entity,
                limit=50,
                min_id=message_id - ALBUM_SPAN,
                max_id=message_id + ALBUM_SPAN,
            )
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception:
            nearby = []

        ids: list[int] = []
        for item in nearby or []:
            if getattr(item, "grouped_id", None) != grouped_id:
                continue
            if _kind_of(item) is None:
                continue
            ids.append(item.id)
        if not has_media and not ids:
            raise AccountError("no_media")
        ids = sorted(set(ids))
        return ids or [message.id]
    finally:
        await _close(client)


async def download_post(
    account: Account,
    chat_ref: str | int,
    message_id: int,
    workdir: Path,
    progress,
    stop: threading.Event,
) -> Post:
    """Download the media of one post the account can see."""
    _load_telethon()
    client = _new_client(account.session, account.api_id, account.api_hash)
    await client.connect()
    try:
        try:
            if not await client.is_user_authorized():
                raise AccountError("login_again")
        except AuthKeyUnregisteredError as exc:
            raise AccountError("login_again") from exc

        try:
            entity = await client.get_entity(chat_ref)
        except (
            ChannelPrivateError,
            UsernameInvalidError,
            UsernameNotOccupiedError,
            ValueError,
        ) as exc:
            raise AccountError("no_access") from exc
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("no_access") from exc

        try:
            message = await client.get_messages(entity, ids=message_id)
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("no_access") from exc
        if message is None or not getattr(message, "id", 0):
            raise AccountError("not_found")

        kind = _kind_of(message)
        if kind is None:
            raise AccountError("no_media")
        file = getattr(message, "file", None)
        name = _safe_name(getattr(file, "name", None), kind, message_id)
        title = _post_title(message, Path(name).stem)

        progress.stage = "downloading"
        progress.downloaded = 0
        total_size = getattr(file, "size", None)
        progress.total = total_size if total_size else None

        async def on_progress(done: int, total: int | None) -> None:
            progress.downloaded = done
            if total:
                progress.total = total
            if stop.is_set():
                raise Cancelled()

        target = workdir / name
        try:
            saved = await client.download_media(
                message, file=str(target), progress_callback=on_progress
            )
        except Cancelled:
            raise
        except FloodWaitError as exc:
            raise AccountError("flood") from exc
        except Exception as exc:
            raise AccountError("download") from exc
        if not saved:
            raise AccountError("download")
        path = Path(saved)
        if not path.exists() or path.stat().st_size == 0:
            raise AccountError("download")
        size = path.stat().st_size
        progress.downloaded = size
        progress.total = size
        return Post(path=path, title=title, kind=kind, size=size)
    finally:
        await _close(client)
