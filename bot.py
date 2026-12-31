"""Telegram File / Video Downloader Bot — entry point."""

from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import csv
import hashlib
import html
import io
import json
import logging
import re
import secrets
import shutil
import string
import subprocess
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import (
    BotCommand,
    BufferedInputFile,
    CallbackQuery,
    ErrorEvent,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultCachedAudio,
    InlineQueryResultCachedDocument,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    Message,
    SwitchInlineQueryChosenChat,
    WebAppInfo,
)

import adminweb
import config
from adminlog import LogBuffer
import gallery
import i18n
import telegram_user
from telegram_user import Account, AccountError, PasswordNeeded
from bans import BanStore
from botsettings import (
    MAX_AUTODELETE_MINUTES,
    MAX_INVITE_BONUS,
    MAX_TRIAL_DAYS,
    BotSettings,
)
from chatstore import MAX_FOLLOWS, ChatNotes
from feedback import FeedbackStore
from quickreplies import ReplyTemplates
from history import Entry
from menustore import MENU_ITEMS, MenuStore
from quota import MonthlyQuota, QuotaNotices, QuotaOverrides, Usage
from premium import (
    GIFT_PLAN_CHOICES,
    MAX_GIFT_DAYS,
    MAX_PROMO_DAYS,
    MAX_SUB_DAYS,
    PAYMENT_METHODS,
    PLAN_ORDER,
    PLAN_PLATFORMS,
    PLANS,
    PLATFORMS,
    TRIAL_DAYS,
    GiftCodes,
    PaymentLog,
    PendingRequests,
    Plan,
    PremiumSettings,
    PromoCodes,
    SubscriptionStore,
    TrialClaims,
    clean_gift_code,
    clean_plan_key,
    clean_plan_name,
    usdt_text,
)
import railway_billing
from referrals import BONUS_PER_INVITE, ReferralStore
from milestones import PLAN_CHOICES, ReferralMilestones
from schedule import ScheduleStore
from stats import (
    DailyGrowth,
    PlatformStats,
    ReportState,
    StatsStore,
    memory_free,
    process_memory_mb,
)
from textstore import TextStore
from downloader import (
    AUDIO_EXT,
    FOLLOW_ENTRIES,
    PLAYLIST_PREVIEW,
    SUBTITLE_LANGS,
    USER_AGENT,
    VIDEO_EXT,
    Downloader,
    MediaInfo,
    PlaylistEntry,
    Progress,
    Stopped,
    TooLarge,
    Unsupported,
    burn_subtitles,
    compress_video,
    fetch_image,
    filename_from_url,
    human_bytes,
    is_direct_file,
    resolve_direct_filename,
    rewrite_link,
    split_file,
    split_video,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)
log = logging.getLogger("bot")

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
BARE_URL_RE = re.compile(
    r"(?<![\w/@.-])(?:[a-z0-9-]+\.)*"
    r"(?:youtube\.com|youtu\.be|youtube-nocookie\.com|tiktok\.com|douyin\.com|"
    r"facebook\.com|fb\.com|fb\.watch|fb\.me|instagram\.com|instagr\.am|"
    r"x\.com|twitter\.com|t\.co|pinterest\.com|pin\.it|threads\.net|"
    r"threads\.com|reddit\.com|redd\.it|t\.me|telegram\.me|telegram\.dog|"
    r"drive\.google\.com|dropbox\.com)/[^\s<>\"']*",
    re.IGNORECASE,
)
BARE_FILE_RE = re.compile(
    r"(?<![\w/@.-])(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"']*\."
    r"(?:mp4|mkv|webm|mov|mp3|m4a|flac|wav|pdf|zip|rar|7z|tar|gz|apk|exe|"
    r"docx?|xlsx?|pptx?|epub|jpg|jpeg|png|gif|webp)(?:\?[^\s<>\"']*)?",
    re.IGNORECASE,
)
URL_TRAILING = ".,;:!?)]}>\"'*`~။၊"
TG_POST_RE = re.compile(
    r"^https?://(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)/"
    r"(?:c/(?P<private>-?\d+)|(?P<public>[A-Za-z][A-Za-z0-9_]{3,}))/"
    r"(?P<path>\d+(?:/\d+)?)/?(?:\?.*)?$",
    re.IGNORECASE,
)
TG_RESERVED_NAMES = {
    "c",
    "joinchat",
    "addstickers",
    "addemoji",
    "addtheme",
    "addlist",
    "proxy",
    "socks",
    "share",
    "iv",
    "login",
    "setlanguage",
    "confirmphone",
    "contact",
    "boost",
}
MAX_URL_LEN = 2048
MAX_VIDEO_SECONDS = 2 * 60 * 60
CLOUD_MEDIA_DOWNLOAD_LIMIT = 20 * 1024 * 1024
LOCAL_MEDIA_DOWNLOAD_LIMIT = 2000 * 1024 * 1024
DEFAULT_COOKIES_FILE = "cookies.txt"

router = Router()
_pending: dict[str, str] = {}
_inline_ok = False
_forward_files: dict[str, tuple[str, str, str]] = {}
_forward_pending: dict[int, tuple[str, float]] = {}
_forward_targets: dict[int, list[str]] = {}
_searches: dict[str, list[PlaylistEntry]] = {}
_search_queries: dict[str, str] = {}
SEARCH_PAGE_SIZE = 5
SEARCH_MAX = 25
_history_pages: dict[str, tuple[list[Entry], str, str]] = {}
MAX_TEXT_OVERRIDE = 3500
HISTORY_PAGE_SIZE = 5
BATCH_VISIBLE = 15
_background_tasks: set[asyncio.Task] = set()
_thumbnails: dict[str, str] = {}
_playlists: dict[str, list[tuple[str, str]]] = {}
_playlist_totals: dict[str, int] = {}
_playlist_selected: dict[str, set[int]] = {}
_jobs: dict[str, threading.Event] = {}
_slots: DownloadSlots | None = None
_downloader: Downloader | None = None
_quota: MonthlyQuota | None = None
_notes: ChatNotes | None = None
_feedback: FeedbackStore | None = None
_reply_templates: ReplyTemplates | None = None
_bans: BanStore | None = None
_quota_overrides: QuotaOverrides | None = None
_quota_notices: QuotaNotices | None = None
_referrals: ReferralStore | None = None
_milestones: ReferralMilestones | None = None
_subs: SubscriptionStore | None = None
_premium_settings: PremiumSettings | None = None
_payments: PaymentLog | None = None
_promos: PromoCodes | None = None
_gifts: GiftCodes | None = None
_trials: TrialClaims | None = None
_promo_waiting: dict[int, float] = {}
_reject_waiting: dict[int, tuple[str, float]] = {}
_promo_codes: dict[int, str] = {}
_premium_pending: dict[int, dict[str, object]] = {}
_premium_requests: PendingRequests = PendingRequests()
_failed_links: dict[int, list[str]] = {}
_stats: StatsStore | None = None
_platform_stats: PlatformStats | None = None
_growth: DailyGrowth | None = None
_report_state: ReportState | None = None
_bot: Bot | None = None
_web_runner: object | None = None
_admin_webapp_url: str | None = None
_log_buffer: LogBuffer | None = None
_schedule: ScheduleStore | None = None
_bot_settings: BotSettings | None = None
_railway_billing: railway_billing.RailwayBilling | None = None
_texts: TextStore | None = None
_menus: MenuStore | None = None
_announce_state: dict = {
    "running": False,
    "sent": 0,
    "failed": 0,
    "total": 0,
    "kind": "",
    "at": "",
}
_started_at = 0.0
_owner_id: int | None = None
_upload_limit = 49 * 1024 * 1024
_media_download_limit = CLOUD_MEDIA_DOWNLOAD_LIMIT
_cookies_path = Path(DEFAULT_COOKIES_FILE)
_announce_pending: dict[int, float] = {}
_trim_waiting: dict[tuple[int, int], tuple[str, str, float]] = {}
_autodelete_minutes = 0
_group_auto = False
_maintenance = False
_error_alert = False
_error_alert_seen = 0
_error_alert_pending = 0
_error_alert_latest: dict | None = None
_error_alert_retry_after = 0.0
_accounts: telegram_user.SessionStore | None = None
_gallery: gallery.Gallery | None = None
_login_state: dict[int, dict[str, str]] = {}
_tg_api_id: int | None = None
_tg_api_hash: str | None = None
_tgchats: dict[str, list[telegram_user.ChatInfo]] = {}
_tgchat_media: dict[str, list[tuple[str, telegram_user.MediaItem]]] = {}


# --------------------------------------------------------------------- helpers


def apply_bot_settings() -> None:
    """Copy the saved panel settings into the live switches."""
    global _maintenance, _group_auto, _autodelete_minutes, _error_alert
    if _bot_settings is None:
        return
    _maintenance = _bot_settings.maintenance
    _group_auto = _bot_settings.group_auto
    _autodelete_minutes = _bot_settings.autodelete_minutes
    _error_alert = _bot_settings.error_alert


def reset_error_alert_state() -> None:
    """Start error alert tracking fresh from the latest logged error."""
    global _error_alert_seen, _error_alert_pending, _error_alert_latest
    global _error_alert_retry_after
    _error_alert_seen = _log_buffer.last_error_seq() if _log_buffer is not None else 0
    _error_alert_pending = 0
    _error_alert_latest = None
    _error_alert_retry_after = 0.0


def save_maintenance(on: bool) -> None:
    """Switch maintenance mode on or off and remember it for restarts."""
    global _maintenance
    _maintenance = on
    if _bot_settings is not None:
        _bot_settings.set_maintenance(on)


def save_group_auto(on: bool) -> None:
    global _group_auto
    _group_auto = on
    if _bot_settings is not None:
        _bot_settings.set_group_auto(on)


def save_autodelete(minutes: int) -> None:
    global _autodelete_minutes
    _autodelete_minutes = minutes
    if _bot_settings is not None:
        _bot_settings.set_autodelete(minutes)


def trial_days() -> int:
    """Days of the free Premium trial; 0 when the trial is off."""
    if _bot_settings is not None:
        return _bot_settings.trial_days
    return TRIAL_DAYS


def invite_bonus() -> int:
    """Extra downloads each side gets for one invite."""
    if _bot_settings is not None:
        return _bot_settings.invite_bonus
    return BONUS_PER_INVITE


def menu_enabled(name: str) -> bool:
    """Whether the /start menu button and its command are switched on."""
    if _menus is None:
        return True
    return _menus.enabled(name)


def user_lang(user_id: int) -> str:
    """The language the user picked on their first /start, else the default."""
    if _notes is not None:
        stored = _notes.language(user_id)
        if stored in i18n.LANGS:
            return stored
    return i18n.DEFAULT


async def ensure_user_notes(user_id: int) -> None:
    """Load a user's chat note before reading their language or settings."""
    if _notes is not None:
        with contextlib.suppress(Exception):
            await _notes.ensure(user_id)


_BUTTON_HAS_STYLE = "style" in getattr(InlineKeyboardButton, "model_fields", {})


def button(
    text: str, callback_data: str, style: str | None = None
) -> InlineKeyboardButton:
    """An inline button, coloured when the Bot API supports button styles."""
    if style and _BUTTON_HAS_STYLE:
        return InlineKeyboardButton(
            text=text, callback_data=callback_data, style=style
        )
    return InlineKeyboardButton(text=text, callback_data=callback_data)


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button("🇲🇲 မြန်မာ", "lang:my", "primary"),
                button("🇬🇧 English", "lang:en", "primary"),
            ]
        ]
    )


def main_keyboard(lang: str) -> InlineKeyboardMarkup | None:
    """The menu buttons under /start and /help that are switched on."""
    rows: list[list[InlineKeyboardButton]] = []
    first: list[InlineKeyboardButton] = []
    if menu_enabled("settings"):
        first.append(
            button(f"⚙️ {i18n.t(lang, 'menu_settings')}", "mn:settings", "primary")
        )
    if menu_enabled("usage"):
        first.append(
            button(f"📊 {i18n.t(lang, 'menu_usage')}", "mn:usage", "primary")
        )
    if first:
        rows.append(first)
    second: list[InlineKeyboardButton] = []
    if menu_enabled("history"):
        second.append(
            button(f"🕘 {i18n.t(lang, 'menu_history')}", "mn:history", "primary")
        )
    if second:
        rows.append(second)
    third: list[InlineKeyboardButton] = []
    if menu_enabled("queue"):
        third.append(
            button(f"📋 {i18n.t(lang, 'menu_queue')}", "mn:queue", "primary")
        )
    if menu_enabled("language"):
        third.append(
            button(
                f"🌐 {i18n.t(lang, 'menu_language')}",
                "mn:language",
                "primary",
            )
        )
    if third:
        rows.append(third)
    if not rows:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


QUALITY_CHOICES = (("360p", "360"), ("720p", "720"), ("1080p", "1080"))
BITRATES = ("128", "192", "320")
M4A_BITRATES = ("128", "192", "256")


def bitrate_keyboard(url_key: str, preferred: int | None = None) -> InlineKeyboardMarkup:
    buttons = []
    for kbps in BITRATES:
        label = f"🎵 {kbps} kbps"
        chosen = preferred is not None and int(kbps) == preferred
        if chosen:
            label = f"✅ {label}"
        buttons.append(
            button(label, f"mb:{kbps}:{url_key}", "success" if chosen else "primary")
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def m4a_bitrate_keyboard(url_key: str) -> InlineKeyboardMarkup:
    buttons = []
    for kbps in M4A_BITRATES:
        buttons.append(
            button(f"🎧 {kbps} kbps", f"mb4:{kbps}:{url_key}", "primary")
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


DEFAULT_QUALITIES = ("360", "720", "1080", "best")


def platform_quality(user_id: int, platform: str) -> str | None:
    """The user's default video quality for one platform, when they set it."""
    if _notes is None or platform not in PLATFORMS:
        return None
    stored = _notes.platform_quality_for(user_id, platform)
    return stored if stored in DEFAULT_QUALITIES else None


def user_quality(user_id: int, platform: str | None = None) -> str:
    if platform:
        stored_platform = platform_quality(user_id, platform)
        if stored_platform is not None:
            return stored_platform
    if _notes is not None:
        stored = _notes.quality(user_id)
        if stored in DEFAULT_QUALITIES:
            return stored
    return "best"


def user_bitrate(user_id: int) -> int:
    if _notes is not None:
        stored = _notes.bitrate(user_id)
        if stored is not None:
            return stored
    return 192


def quality_label(lang: str, code: str) -> str:
    if code == "best":
        return i18n.t(lang, "quality_best")
    return f"{code}p"


def platform_quality_label(lang: str, user_id: int, platform: str) -> str:
    code = platform_quality(user_id, platform)
    if code is None:
        return i18n.t(lang, "settings_platform_none")
    if code == "best":
        return "⭐ " + i18n.t(lang, "quality_best")
    return f"{code}p"


def platform_defaults_text(user_id: int, lang: str) -> str:
    """The platforms this user set a default quality for, on one line."""
    parts = [
        f"{name} {platform_quality_label(lang, user_id, key)}"
        for key, name in PLATFORMS.items()
        if platform_quality(user_id, key) is not None
    ]
    return ", ".join(parts) if parts else i18n.t(lang, "settings_platform_none")


def settings_text(user_id: int, lang: str) -> str:
    return i18n.t(
        lang,
        "settings_text",
        quality=quality_label(lang, user_quality(user_id)),
        bitrate=user_bitrate(user_id),
        platforms=platform_defaults_text(user_id, lang),
    )


def settings_keyboard(user_id: int, lang: str) -> InlineKeyboardMarkup:
    current_quality = user_quality(user_id)
    current_bitrate = user_bitrate(user_id)
    quality_row = []
    for label, code in QUALITY_CHOICES:
        chosen = code == current_quality
        text = f"✅ {label}" if chosen else label
        quality_row.append(
            button(text, f"st:q:{code}", "success" if chosen else "primary")
        )
    best_chosen = current_quality == "best"
    best_button = button(
        f"✅ ⭐ {i18n.t(lang, 'quality_best')}"
        if best_chosen
        else f"⭐ {i18n.t(lang, 'quality_best')}",
        "st:q:best",
        "success" if best_chosen else "primary",
    )
    platform_button = button(
        i18n.t(lang, "settings_platform_button"), "st:p", "primary"
    )
    bitrate_row = []
    for kbps in BITRATES:
        chosen = int(kbps) == current_bitrate
        text = f"🎵 {kbps} kbps"
        if chosen:
            text = f"✅ {text}"
        bitrate_row.append(
            button(text, f"st:b:{kbps}", "success" if chosen else "primary")
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[quality_row, [best_button], [platform_button], bitrate_row]
    )


def settings_platforms_text(user_id: int, lang: str) -> str:
    lines = [i18n.t(lang, "settings_platforms_header"), ""]
    for key, name in PLATFORMS.items():
        lines.append(
            i18n.t(
                lang,
                "settings_platforms_line",
                platform=name,
                quality=platform_quality_label(lang, user_id, key),
            )
        )
    lines += ["", i18n.t(lang, "settings_platforms_hint")]
    return "\n".join(lines)


def platform_settings_keyboard(user_id: int, lang: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, name in PLATFORMS.items():
        code = platform_quality(user_id, key)
        label = f"{name} — {platform_quality_label(lang, user_id, key)}"
        rows.append([button(label, f"st:p:{key}", "success" if code else "primary")])
    rows.append([button(i18n.t(lang, "settings_back"), "st:back", "primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def platform_quality_prompt_text(user_id: int, platform: str, lang: str) -> str:
    return i18n.t(
        lang,
        "settings_platform_prompt",
        platform=PLATFORMS.get(platform, platform),
        quality=platform_quality_label(lang, user_id, platform),
    )


def platform_quality_keyboard(
    user_id: int, platform: str, lang: str
) -> InlineKeyboardMarkup:
    current = platform_quality(user_id, platform)
    options = list(QUALITY_CHOICES) + [
        ("⭐ " + i18n.t(lang, "quality_best"), "best")
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for start in (0, 2):
        row: list[InlineKeyboardButton] = []
        for label, code in options[start : start + 2]:
            chosen = code == current
            row.append(
                button(
                    ("✅ " if chosen else "") + label,
                    f"st:pq:{platform}:{code}",
                    "success" if chosen else "primary",
                )
            )
        rows.append(row)
    if current is not None:
        rows.append(
            [
                button(
                    i18n.t(lang, "settings_platform_clear"),
                    f"st:pd:{platform}",
                    "danger",
                )
            ]
        )
    rows.append([button(i18n.t(lang, "settings_back"), "st:p", "primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def subtitle_mode_keyboard(
    subcode: str, url_key: str, lang: str
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    i18n.t(lang, "button_subs_file"),
                    f"sb:file:{subcode}:{url_key}",
                    "primary",
                )
            ],
            [
                button(
                    i18n.t(lang, "button_subs_burn"),
                    f"sb:burn:{subcode}:{url_key}",
                    "success",
                )
            ],
        ]
    )


def choice_title(status: Message) -> str:
    """The heading of the choice message, whether it is text or a photo caption."""
    if status.text is not None:
        lines = (status.html_text or "").splitlines()
        return (
            html.unescape(re.sub(r"<[^>]+>", "", lines[0])).strip() if lines else ""
        )
    lines = (status.caption or "").splitlines()
    return lines[0].strip() if lines else ""


def job_key(chat_id: int, message_id: int) -> str:
    return f"{chat_id}:{message_id}"


def upload_timeout(size: int) -> int:
    """Seconds to allow for uploading a file of this size (at least 512 KB/s)."""
    return max(120, size // (512 * 1024))


def help_text(lang: str) -> str:
    return i18n.t(
        lang,
        "help",
        upload_limit=human_bytes(_upload_limit),
        media_limit=human_bytes(_media_download_limit),
    )


def stop_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[button(i18n.t(lang, "stop_button"), "stop", "danger")]]
    )


def keyboard(
    url_key: str,
    *,
    lang: str,
    video: bool = True,
    audio: bool = True,
    qualities: bool = False,
    subs: list[str] | None = None,
    video_label: str | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if video and qualities:
        rows.append(
            [
                button(label, f"dl:video:{code}:none:{url_key}", "primary")
                for label, code in QUALITY_CHOICES
            ]
        )
        rows.append(
            [
                button(
                    i18n.t(lang, "button_best"),
                    f"dl:video:best:none:{url_key}",
                    "primary",
                )
            ]
        )
        rows.append(
            [
                button(
                    i18n.t(lang, "button_auto"),
                    f"dl:auto:best:none:{url_key}",
                    "success",
                )
            ]
        )
        rows.append(
            [
                button(i18n.t(lang, "button_trim"), f"tr:{url_key}", "primary"),
                button(i18n.t(lang, "button_thumbnail"), f"tn:{url_key}", "primary"),
                button(i18n.t(lang, "button_compress"), f"cp:{url_key}", "primary"),
            ]
        )
    elif video:
        rows.append(
            [
                button(
                    video_label or i18n.t(lang, "button_video"),
                    f"dl:video:best:none:{url_key}",
                    "success",
                )
            ]
        )
    for code in subs or ():
        if code in SUBTITLE_LANGS:
            sub_name = i18n.t(lang, f"subtitle_lang_{code}")
            rows.append(
                [
                    button(
                        i18n.t(lang, "button_subs", lang=sub_name),
                        f"dl:video:best:{code}:{url_key}",
                        "primary",
                    )
                ]
            )
    if audio:
        rows.append(
            [
                button(
                    i18n.t(lang, "button_audio"),
                    f"dl:audio:best:none:{url_key}",
                    "success",
                ),
                button(
                    i18n.t(lang, "button_audio_m4a"),
                    f"dl:m4a:best:none:{url_key}",
                    "success",
                ),
                button(
                    i18n.t(lang, "button_audio_flac"),
                    f"dl:flac:best:none:{url_key}",
                    "success",
                ),
            ]
        )
    rows.append(
        [button(i18n.t(lang, "button_details"), f"dt:{url_key}", "primary")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def remember(url: str, thumbnail: str | None = None) -> str:
    key = secrets.token_hex(6)
    _pending[key] = url
    if thumbnail:
        _thumbnails[key] = thumbnail
    while len(_pending) > 3000:
        oldest = next(iter(_pending))
        _pending.pop(oldest, None)
        _thumbnails.pop(oldest, None)
    return key


def remember_playlist(
    items: list[tuple[str, str]], total: int | None = None
) -> str:
    key = secrets.token_hex(6)
    _playlists[key] = items
    _playlist_totals[key] = total or len(items)
    while len(_playlists) > 1500:
        oldest = next(iter(_playlists))
        _playlists.pop(oldest, None)
        _playlist_totals.pop(oldest, None)
        _playlist_selected.pop(oldest, None)
    return key


def playlist_page(items: list[tuple[str, str]], page: int) -> list[tuple[str, str]]:
    start = page * PLAYLIST_PREVIEW
    return items[start : start + PLAYLIST_PREVIEW]


def playlist_page_count(items: list[tuple[str, str]]) -> int:
    return max(1, (len(items) + PLAYLIST_PREVIEW - 1) // PLAYLIST_PREVIEW)


def playlist_page_text(
    items: list[tuple[str, str]], page: int, total: int, lang: str
) -> str:
    pages = playlist_page_count(items)
    start = page * PLAYLIST_PREVIEW
    lines = [
        i18n.t(lang, "playlist_page", total=total, page=page + 1, pages=pages),
        "",
    ]
    for index in range(start, min(start + PLAYLIST_PREVIEW, len(items))):
        title = re.sub(r"\s+", " ", items[index][0]).strip() or i18n.t(
            lang, "item_n", n=index + 1
        )
        lines.append(f"{index + 1}. {html.escape(title[:70])}")
    lines += ["", i18n.t(lang, "playlist_pick")]
    return "\n".join(lines)


def playlist_keyboard(
    playlist_key: str, items: list[tuple[str, str]], lang: str, page: int = 0
) -> InlineKeyboardMarkup:
    pages = playlist_page_count(items)
    start = page * PLAYLIST_PREVIEW
    shown = playlist_page(items, page)
    selected = _playlist_selected.get(playlist_key, set())
    rows: list[list[InlineKeyboardButton]] = []
    for offset, (title, _) in enumerate(shown):
        index = start + offset
        label = re.sub(r"\s+", " ", title).strip()[:40] or i18n.t(
            lang, "item_n", n=index + 1
        )
        picked = index in selected
        if picked:
            label = f"✅ {label}"
        rows.append(
            [
                button(
                    f"{index + 1}. {label}",
                    f"pl:tog:{playlist_key}:{index}",
                    "success" if picked else "primary",
                )
            ]
        )
    if selected:
        rows.append(
            [
                button(
                    i18n.t(lang, "playlist_selected_button", count=len(selected)),
                    f"pl:dl:{playlist_key}:{page}",
                    "success",
                ),
                button(
                    i18n.t(lang, "playlist_selected_mp3_button"),
                    f"pl:smp3:{playlist_key}:{page}",
                    "success",
                ),
            ]
        )
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            button(
                i18n.t(lang, "playlist_prev"),
                f"pl:page:{playlist_key}:{page - 1}",
                "primary",
            )
        )
    if page + 1 < pages:
        nav.append(
            button(
                i18n.t(lang, "playlist_next"),
                f"pl:page:{playlist_key}:{page + 1}",
                "primary",
            )
        )
    if nav:
        rows.append(nav)
    rows.append(
        [
            button(
                i18n.t(lang, "playlist_all_button", total=len(shown)),
                f"pl:all:{playlist_key}:{page}",
                "success",
            )
        ]
    )
    rows.append(
        [
            button(
                i18n.t(lang, "playlist_mp3_button"),
                f"pl:mp3:{playlist_key}:{page}",
                "success",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def playlist_mp3_keyboard(
    playlist_key: str, page: int, lang: str, preferred: int | None = None
) -> InlineKeyboardMarkup:
    buttons = []
    for kbps in BITRATES:
        label = f"🎵 {kbps} kbps"
        chosen = preferred is not None and int(kbps) == preferred
        if chosen:
            label = f"✅ {label}"
        buttons.append(
            button(
                label,
                f"pm:{kbps}:{playlist_key}:{page}",
                "success" if chosen else "primary",
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def playlist_selected_mp3_keyboard(
    playlist_key: str, lang: str, preferred: int | None = None
) -> InlineKeyboardMarkup:
    buttons = []
    for kbps in BITRATES:
        label = f"🎵 {kbps} kbps"
        chosen = preferred is not None and int(kbps) == preferred
        if chosen:
            label = f"✅ {label}"
        buttons.append(
            button(
                label,
                f"ps:{kbps}:{playlist_key}",
                "success" if chosen else "primary",
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def history_keyboard(
    playlist_key: str,
    entries: list[Entry],
    lang: str,
    page: int = 0,
    token: str = "",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    start = page * HISTORY_PAGE_SIZE if token else 0
    shown = entries[start : start + HISTORY_PAGE_SIZE] if token else entries
    for offset, entry in enumerate(shown):
        index = start + offset
        label = re.sub(r"\s+", " ", entry.title).strip()[:40] or i18n.t(
            lang, "item_n", n=index + 1
        )
        rows.append(
            [
                button(
                    f"{index + 1}. {label}",
                    f"pl:one:{playlist_key}:{index}",
                    "primary",
                )
            ]
        )
    if token:
        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(
                button(
                    i18n.t(lang, "search_prev"),
                    f"hp:{token}:{page - 1}",
                    "primary",
                )
            )
        if start + HISTORY_PAGE_SIZE < len(entries):
            nav.append(
                button(
                    i18n.t(lang, "search_next"),
                    f"hp:{token}:{page + 1}",
                    "primary",
                )
            )
        if nav:
            rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_duration(seconds: float) -> str:
    hours, rem = divmod(int(seconds), 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def parse_seconds(part: str) -> float | None:
    piece = part.strip()
    if not re.fullmatch(r"\d+(?::\d{1,2}){0,2}(?:\.\d+)?", piece):
        return None
    total = 0.0
    for chunk in piece.split(":"):
        total = total * 60 + float(chunk)
    return total


def parse_time_range(text: str) -> tuple[float, float] | None:
    """Read a range like '1:20-2:45' or '80-165' (seconds)."""
    cleaned = text.strip().replace("–", "-").replace("—", "-")
    cleaned = re.sub(r"\s+to\s+", "-", cleaned, flags=re.IGNORECASE)
    parts = cleaned.split("-")
    if len(parts) != 2:
        return None
    start = parse_seconds(parts[0])
    end = parse_seconds(parts[1])
    if start is None or end is None or end <= start:
        return None
    return start, end


async def handle_trim(
    bot: Bot, message: Message, url: str, title: str, text: str, lang: str
) -> None:
    """Start downloading only the part of the video the user asked for."""
    assert _downloader is not None
    parsed = parse_time_range(text)
    if parsed is None:
        await message.reply(i18n.t(lang, "trim_invalid"))
        return
    blocked = url_blocked_message(message.from_user.id, lang, url)
    if blocked:
        await message.reply(blocked)
        return
    start, end = parsed

    status = await message.reply(i18n.t(lang, "status_checking"))
    try:
        info = await _downloader.probe(url)
    except Unsupported as exc:
        log.info("trim probe failed for %s: %s", url, exc)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(probe_error_text(lang, exc))
        return
    except Exception:
        log.exception("trim probe error for %s", url)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "probe_error"))
        return

    if info.duration and (start >= info.duration or end > info.duration + 1):
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                i18n.t(
                    lang,
                    "trim_out_of_range",
                    duration=format_duration(info.duration),
                )
            )
        return

    user_id = message.from_user.id
    blocked = quota_exhausted(user_id, lang)
    if blocked:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return

    status_id = await start_progress(bot, status, progress_text(Progress(), lang))
    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=user_id,
            lang=lang,
            url=url,
            mode="video",
            quality=user_quality(user_id, url_platform(url)),
            subtitle=None,
            title=title or filename_from_url(url),
            clip=(start, end),
        )
    )


def backup_paths() -> list[Path]:
    """Every state file worth keeping in the owner's /backup archive."""
    names = (
        "_quota",
        "_stats",
        "_bans",
        "_quota_overrides",
        "_quota_notices",
        "_referrals",
        "_milestones",
        "_premium_settings",
        "_subs",
        "_premium_requests",
        "_payments",
        "_promos",
        "_gifts",
        "_trials",
        "_platform_stats",
        "_growth",
        "_report_state",
        "_schedule",
        "_bot_settings",
        "_texts",
        "_menus",
        "_feedback",
        "_reply_templates",
        "_accounts",
        "_cookies_path",
    )
    files: list[Path] = []
    for name in names:
        store = globals().get(name)
        path = getattr(store, "path", None) if store is not None else None
        if path is None and name == "_cookies_path":
            path = store
        if path is None:
            continue
        candidate = Path(path)
        if candidate.is_file() and candidate not in files:
            files.append(candidate)
    return files


async def send_backup(bot: Bot, message: Message, lang: str) -> None:
    """Send the bot's data files to the owner as one ZIP archive."""
    files = backup_paths()
    if not files:
        await message.reply(i18n.t(lang, "backup_empty"))
        return

    workdir = Path(tempfile.mkdtemp(prefix="tgbackup-"))
    try:
        archive = workdir / "backup.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in files:
                bundle.write(path, arcname=path.name)
        await send_with_flood_wait(
            bot.send_document,
            message.chat.id,
            FSInputFile(archive, filename="backup.zip"),
            caption=i18n.t(lang, "backup_caption", count=len(files)),
        )
    except (OSError, zipfile.BadZipFile, TelegramAPIError):
        log.exception("backup failed")
        await message.reply(i18n.t(lang, "backup_error"))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def new_forward_token() -> str:
    token = secrets.token_hex(6)
    _forward_files[token] = ("", "", "")
    while len(_forward_files) > 3000:
        _forward_files.pop(next(iter(_forward_files)), None)
    return token


def register_forward(token: str, sent: Message, caption: str) -> None:
    """Remember a delivered file so the bot can also send it to another chat."""
    kind = ""
    file_id = ""
    if sent.video:
        kind, file_id = "video", sent.video.file_id
    elif sent.animation:
        kind, file_id = "video", sent.animation.file_id
    elif sent.audio:
        kind, file_id = "audio", sent.audio.file_id
    elif sent.photo:
        kind, file_id = "photo", sent.photo[-1].file_id
    elif sent.document:
        kind, file_id = "document", sent.document.file_id
    elif sent.voice:
        kind, file_id = "audio", sent.voice.file_id
    if kind and file_id:
        _forward_files[token] = (kind, file_id, caption)


def forward_button(token: str, lang: str) -> InlineKeyboardButton:
    """The button that lets the file be sent to any chat the user picks."""
    text = i18n.t(lang, "forward_button")
    if _inline_ok:
        chosen = SwitchInlineQueryChosenChat(
            query=f"fw:{token}",
            allow_user_chats=True,
            allow_bot_chats=True,
            allow_group_chats=True,
            allow_channel_chats=True,
        )
        if _BUTTON_HAS_STYLE:
            return InlineKeyboardButton(
                text=text,
                switch_inline_query_chosen_chat=chosen,
                style="success",
            )
        return InlineKeyboardButton(
            text=text, switch_inline_query_chosen_chat=chosen
        )
    return button(text, f"fw:{token}", "success")


async def send_forward_file(
    bot: Bot, chat_id: int | str, kind: str, file_id: str, caption: str
) -> None:
    """Send a delivered file to another chat using its file id."""
    if kind == "video":
        await send_with_flood_wait(
            bot.send_video,
            chat_id,
            file_id,
            caption=caption,
            supports_streaming=True,
        )
    elif kind == "audio":
        await send_audio_or_file(bot, chat_id, file_id, caption)
    elif kind == "photo":
        await send_with_flood_wait(bot.send_photo, chat_id, file_id, caption=caption)
    else:
        await send_with_flood_wait(bot.send_document, chat_id, file_id, caption=caption)


def parse_forward_target(text: str) -> int | str:
    """Read @username, t.me/username or a numeric chat id from what was typed."""
    target = text.strip()
    for host in ("t.me/", "telegram.me/", "telegram.dog/"):
        if host not in target:
            continue
        piece = target.split(host, 1)[1].split("?")[0].strip("/")
        if piece.startswith("c/"):
            parts = piece.split("/")
            private = parts[1] if len(parts) > 1 else ""
            if private.isdigit():
                return int("-100" + private)
            if private.startswith("-") and private[1:].isdigit():
                return int(private)
            target = piece
        elif piece:
            target = "@" + piece.split("/")[0]
        break
    if target.lstrip("-").isdigit():
        return int(target)
    if not target.startswith("@"):
        target = "@" + target
    return target


def remember_forward_target(user_id: int, target: str) -> None:
    items = _forward_targets.setdefault(user_id, [])
    if target in items:
        items.remove(target)
    items.insert(0, target)
    while len(items) > 5:
        items.pop()


async def finish_forward(
    bot: Bot, message: Message, user_id: int, token: str, target: str
) -> None:
    """Send a delivered file to the chat the user typed."""
    lang = user_lang(user_id)
    entry = _forward_files.get(token)
    if not entry or not entry[1]:
        await message.reply(i18n.t(lang, "forward_expired"))
        return
    kind, file_id, caption = entry
    chat = parse_forward_target(target)
    try:
        await send_forward_file(bot, chat, kind, file_id, caption)
    except TelegramAPIError as exc:
        log.info("forward to %s failed: %s", chat, exc)
        await message.reply(i18n.t(lang, "forward_failed"))
        return
    remember_forward_target(user_id, target.strip())
    await message.reply(i18n.t(lang, "forward_sent"))


def delivery_keyboard(
    url: str,
    lang: str,
    options: bool = True,
    forward_key: str | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if options:
        rows.append(
            [button(i18n.t(lang, "again_button"), f"op:{remember(url)}", "primary")]
        )
    if forward_key:
        rows.append([forward_button(forward_key, lang)])
    rows.append([button(i18n.t(lang, "premium_button"), "pr:open", "primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def retry_keyboard(url: str, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [button(i18n.t(lang, "retry_button"), f"rf:{remember(url)}", "primary")]
        ]
    )


def history_page_count(entries: list[Entry]) -> int:
    return max(1, (len(entries) + HISTORY_PAGE_SIZE - 1) // HISTORY_PAGE_SIZE)


def history_page_text(
    entries: list[Entry], query: str, page: int, lang: str
) -> str:
    start = page * HISTORY_PAGE_SIZE
    shown = entries[start : start + HISTORY_PAGE_SIZE]
    pages = history_page_count(entries)
    if query:
        lines = [
            i18n.t(
                lang,
                "history_search_header",
                query=html.escape(query),
                count=len(entries),
            )
        ]
    else:
        lines = [i18n.t(lang, "history_header")]
    if pages > 1:
        lines.append(
            i18n.t(lang, "history_page_line", page=page + 1, pages=pages)
        )
    for offset, entry in enumerate(shown):
        index = start + offset + 1
        title = re.sub(r"\s+", " ", entry.title).strip() or entry.url
        lines.append(f"{index}. {html.escape(title[:70])}")
    return "\n".join(lines)


def remember_history(entries: list[Entry], query: str = "") -> str:
    key = secrets.token_hex(6)
    playlist_key = remember_playlist([(entry.title, entry.url) for entry in entries])
    _history_pages[key] = (entries, query, playlist_key)
    while len(_history_pages) > 1500:
        oldest = next(iter(_history_pages))
        _history_pages.pop(oldest, None)
    return key


async def show_history(
    message: Message, lang: str, user_id: int | None = None, query: str = ""
) -> None:
    if user_id is None:
        user_id = message.from_user.id
    entries = _notes.recent(user_id) if _notes is not None else []
    needle = query.strip().casefold()
    if needle:
        entries = [
            entry
            for entry in entries
            if needle in entry.title.casefold() or needle in entry.url.casefold()
        ]
        if not entries:
            await message.answer(
                i18n.t(lang, "history_search_empty", query=html.escape(query.strip()))
            )
            return
    elif not entries:
        await message.answer(i18n.t(lang, "history_empty"))
        return
    cleaned = query.strip()
    token = remember_history(entries, cleaned)
    playlist_key = _history_pages[token][2]
    await message.answer(
        history_page_text(entries, cleaned, 0, lang),
        reply_markup=history_keyboard(playlist_key, entries, lang, 0, token),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data.startswith("hp:"))
async def on_history_page(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token = parts[1]
    page_data = _history_pages.get(token)
    try:
        page = int(parts[2])
    except ValueError:
        page = -1
    if not page_data or not 0 <= page < history_page_count(page_data[0]):
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    entries, query, playlist_key = page_data
    await callback.answer()
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(
            history_page_text(entries, query, page, lang),
            reply_markup=history_keyboard(playlist_key, entries, lang, page, token),
            disable_web_page_preview=True,
        )


async def export_history(bot: Bot, message: Message, lang: str) -> None:
    """Send the user's /history records as a CSV file."""
    user_id = message.from_user.id
    entries = _notes.recent(user_id) if _notes is not None else []
    if not entries:
        await message.answer(i18n.t(lang, "history_empty"))
        return
    workdir = Path(tempfile.mkdtemp(prefix="tgexport-"))
    try:
        path = workdir / "history.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    i18n.t(lang, "export_col_no"),
                    i18n.t(lang, "export_col_title"),
                    i18n.t(lang, "export_col_url"),
                ]
            )
            for index, entry in enumerate(entries, 1):
                writer.writerow([index, entry.title, entry.url])
        await send_with_flood_wait(
            bot.send_document,
            message.chat.id,
            FSInputFile(path, filename="history.csv"),
            caption=i18n.t(lang, "export_caption", count=len(entries)),
        )
    except TelegramAPIError:
        log.exception("sending history CSV failed")
        await message.reply(i18n.t(lang, "export_error"))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def quota_text(usage: Usage, lang: str) -> str:
    return i18n.t(
        lang,
        "quota_full",
        remaining_count=usage.remaining_count,
        count=usage.count,
        used_mb=f"{usage.bytes_used / (1024 * 1024):.1f}",
    )


def active_subscription(user_id: int) -> tuple[Plan, str] | None:
    if _subs is None:
        return None
    return _subs.active(user_id)


def queue_priority(user_id: int) -> bool:
    """Premium and VIP subscribers skip ahead in the download line."""
    return active_subscription(user_id) is not None


def user_download_limit(user_id: int) -> int | None:
    """Downloads this user gets a month, None when there is no limit."""
    override = _quota_overrides.get(user_id) if _quota_overrides is not None else None
    if override is not None:
        limit = override
    else:
        plan = active_subscription(user_id)
        if plan is not None:
            limit = plan[0].month_limit
        elif _premium_settings is not None:
            limit = _premium_settings.free_limit
        else:
            assert _quota is not None
            limit = _quota.max_downloads
    if limit is not None and _referrals is not None:
        limit += _referrals.bonus(user_id, per=invite_bonus())
    return limit


def usage_with_limits(user_id: int) -> tuple[Usage, int | None]:
    """This month's usage and the user's effective download count limit."""
    assert _quota is not None
    usage = _quota.usage(user_id)
    max_count = user_download_limit(user_id)
    remaining = (
        usage.count + 1 if max_count is None else max(0, max_count - usage.count)
    )
    usage = Usage(
        count=usage.count,
        bytes_used=usage.bytes_used,
        remaining_count=remaining,
    )
    return usage, max_count


def quota_exhausted(user_id: int, lang: str) -> str | None:
    """Returns the message to show when this user is out of quota this month."""
    if _owner_id is not None and user_id == _owner_id:
        return None
    max_count = user_download_limit(user_id)
    if max_count is None:
        return None
    usage, _max_count = usage_with_limits(user_id)
    if usage.allowed:
        return None
    return quota_text(usage, lang)


async def notify_low_quota(bot: Bot, chat_id: int, user_id: int, lang: str) -> None:
    """Warn a user once a month when a download or two is left."""
    if _owner_id is not None and user_id == _owner_id:
        return
    if _quota_notices is None:
        return
    max_count = user_download_limit(user_id)
    if max_count is None:
        return
    usage, _max_count = usage_with_limits(user_id)
    remaining = usage.remaining_count
    if remaining not in (1, 2):
        return
    if not _quota_notices.should_notify(user_id):
        return
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(
            bot.send_message,
            chat_id,
            i18n.t(lang, "quota_low_notice", remaining=remaining),
        )
        _quota_notices.mark(user_id)


async def show_usage(message: Message, lang: str, user_id: int | None = None) -> None:
    """How much of this month's download allowance this user has used."""
    if user_id is None:
        user_id = message.from_user.id if message.from_user else message.chat.id
    usage, max_count = usage_with_limits(user_id)
    if _owner_id is not None and user_id == _owner_id:
        text = i18n.t(
            lang,
            "usage_text_owner",
            count=usage.count,
            used_mb=f"{usage.bytes_used / (1024 * 1024):.1f}",
        )
        await message.reply(text, disable_web_page_preview=True)
        return
    plan = active_subscription(user_id)
    used_mb = f"{usage.bytes_used / (1024 * 1024):.1f}"
    if max_count is None:
        text = i18n.t(
            lang,
            "usage_text_unlimited",
            count=usage.count,
            used_mb=used_mb,
            plan=plan[0].name if plan is not None else i18n.t(lang, "free_plan_name"),
            until=myanmar_date_text(plan[1]) if plan is not None else "-",
        )
        await message.reply(text, disable_web_page_preview=True)
        return
    text = i18n.t(
        lang,
        "usage_text",
        count=usage.count,
        max_count=max_count,
        remaining_count=usage.remaining_count,
        used_mb=used_mb,
    )
    if plan is not None:
        text += "\n\n" + i18n.t(
            lang,
            "usage_plan_line",
            plan=plan[0].name,
            until=myanmar_date_text(plan[1]),
            limit=plan_limit_text(plan[0], lang),
        )
    if not usage.allowed:
        text += "\n\n" + i18n.t(lang, "usage_limit_reached")
    await message.reply(text, disable_web_page_preview=True)


def invite_link(user_id: int) -> str:
    return f"https://t.me/kls_downloader_bot?start=ref_{user_id}"


def referral_milestone_plan_name(plan_key: str) -> str:
    plan = PLANS.get(plan_key)
    return plan.name if plan is not None else plan_key.capitalize()


def next_referral_milestone(user_id: int, count: int) -> tuple[dict, int] | None:
    """The first unclaimed milestone still ahead of this user, with invites left."""
    if _milestones is None:
        return None
    claimed = set(_milestones.claimed(user_id))
    for reward in _milestones.rewards():
        invites = int(reward["invites"])
        if invites in claimed or invites <= count:
            continue
        return reward, invites - count
    return None


async def apply_referral_milestones(bot: Bot, user_id: int) -> None:
    """Give every configured referral milestone this user has reached."""
    if _referrals is None or _milestones is None or _subs is None:
        return
    count = _referrals.count(user_id)
    if count <= 0:
        return
    claimed = set(_milestones.claimed(user_id))
    for reward in _milestones.rewards():
        invites = int(reward["invites"])
        if invites in claimed or count < invites:
            continue
        plan_key = str(reward["plan"])
        plan = PLANS.get(plan_key)
        if plan is None:
            continue
        days = int(reward["days"])
        if not _milestones.claim(user_id, invites):
            continue
        until = _subs.grant(user_id, plan_key, days)
        if _notes is not None:
            with contextlib.suppress(Exception):
                await _notes.ensure(user_id)
        lang = user_lang(user_id)
        with contextlib.suppress(TelegramAPIError):
            await send_with_flood_wait(
                bot.send_message,
                user_id,
                i18n.t(
                    lang,
                    "referral_milestone_reached",
                    invites=invites,
                    plan=html.escape(plan.name),
                    days=days,
                    until=myanmar_date_text(until),
                ),
            )


async def _apply_all_referral_milestones() -> None:
    if _bot is None or _stats is None or _milestones is None:
        return
    for user_id in _stats.user_ids():
        try:
            await apply_referral_milestones(_bot, user_id)
        except Exception:
            log.exception("referral milestone check failed for %s", user_id)


async def show_invite(
    message: Message, lang: str, user_id: int | None = None
) -> None:
    """The user's invite link and how many people joined through it."""
    if user_id is None:
        user_id = message.from_user.id
    count = _referrals.count(user_id) if _referrals is not None else 0
    per = invite_bonus()
    bonus = _referrals.bonus(user_id, per=per) if _referrals is not None else 0
    text = i18n.t(
        lang,
        "invite_text",
        link=invite_link(user_id),
        count=count,
        bonus=bonus,
        per=per,
    )
    next_reward = next_referral_milestone(user_id, count)
    if next_reward is not None:
        reward, remaining = next_reward
        text += "\n\n" + i18n.t(
            lang,
            "invite_next_milestone",
            invites=reward["invites"],
            plan=html.escape(referral_milestone_plan_name(str(reward["plan"]))),
            days=reward["days"],
            remaining=remaining,
        )
    await message.answer(text, disable_web_page_preview=True)


async def handle_referral(
    bot: Bot, message: Message, raw_inviter: str, new_user: bool
) -> None:
    """Reward both sides when a new user arrives through an invite link."""
    if _referrals is None or message.from_user is None:
        return
    try:
        inviter_id = int(raw_inviter.strip())
    except ValueError:
        return
    user_id = message.from_user.id
    if not new_user or inviter_id <= 0:
        return
    if not _referrals.record(user_id, inviter_id):
        return
    per = invite_bonus()
    user = message.from_user
    name = f"@{user.username}" if user.username else (user.full_name or str(user.id))
    await ensure_user_notes(inviter_id)
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(
            bot.send_message,
            inviter_id,
            i18n.t(
                user_lang(inviter_id),
                "invite_joined",
                name=html.escape(name[:100]),
                per=per,
            ),
        )
    await message.answer(i18n.t(i18n.DEFAULT, "invite_new_bonus", per=per))
    try:
        await apply_referral_milestones(bot, inviter_id)
    except Exception:
        log.exception("referral milestone grant failed for %s", inviter_id)


def plan_limit_text(plan: Plan, lang: str) -> str:
    if plan.month_limit is None:
        return i18n.t(lang, "premium_unlimited")
    return i18n.t(lang, "premium_per_month", count=plan.month_limit)


def free_limit_text(lang: str) -> str:
    limit = _premium_settings.free_limit if _premium_settings is not None else None
    if limit is None:
        return i18n.t(lang, "premium_unlimited")
    return i18n.t(lang, "premium_per_month", count=limit)


PLATFORM_DOMAINS: dict[str, tuple[str, ...]] = {
    "youtube": ("youtube.com", "youtu.be", "youtube-nocookie.com"),
    "tiktok": ("tiktok.com", "douyin.com"),
    "facebook": ("facebook.com", "fb.com", "fb.watch", "fb.me"),
    "instagram": ("instagram.com", "instagr.am"),
    "x": ("x.com", "twitter.com", "t.co"),
    "pinterest": ("pinterest.com", "pin.it"),
    "threads": ("threads.net", "threads.com"),
    "reddit": ("reddit.com", "redd.it"),
    "telegram": ("t.me", "telegram.me", "telegram.dog"),
}


def url_platform(url: str) -> str:
    """The platform key a link belongs to."""
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    for key, domains in PLATFORM_DOMAINS.items():
        if any(host == domain or host.endswith("." + domain) for domain in domains):
            return key
    if is_direct_file(url):
        return "direct"
    return "other"


def current_plan_key(user_id: int) -> str:
    plan = active_subscription(user_id)
    return plan[0].key if plan is not None else "free"


def plan_platforms_text(plan_key: str, lang: str) -> str:
    chosen = PLAN_PLATFORMS.get(plan_key, set())
    labels = [PLATFORMS[key] for key in PLATFORMS if key in chosen]
    return ", ".join(labels) if labels else i18n.t(lang, "platforms_none")


def plan_display_name(plan_key: str, lang: str) -> str:
    plan = PLANS.get(plan_key)
    return plan.name if plan is not None else i18n.t(lang, "free_plan_name")


def platform_block_message(
    user_id: int, lang: str, platform_key: str
) -> str | None:
    """The message to show when this user's plan may not download that platform."""
    if _owner_id is not None and user_id == _owner_id:
        return None
    plan_key = current_plan_key(user_id)
    if platform_key in PLAN_PLATFORMS.get(plan_key, set()):
        return None
    return i18n.t(
        lang,
        "platform_not_in_plan",
        platform=PLATFORMS.get(platform_key, platform_key),
        plan=plan_display_name(plan_key, lang),
    )


def plain_alert(text: str) -> str:
    """A message as plain text for callback alerts, which parse no HTML."""
    plain = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = [re.sub(r"\s+", " ", line).strip() for line in plain.splitlines()]
    return " — ".join(line for line in lines if line)[:200]


def download_blocked_message(user_id: int, lang: str) -> str | None:
    """The alert text when maintenance mode or a ban stops downloads."""
    if _maintenance:
        return plain_alert(i18n.t(lang, "maintenance_text"))
    if _bans is not None and _bans.is_banned(user_id):
        return plain_alert(i18n.t(lang, "banned_text"))
    return None


def url_blocked_message(user_id: int, lang: str, url: str) -> str | None:
    return platform_block_message(user_id, lang, url_platform(url))


def urls_blocked_message(user_id: int, lang: str, urls: list[str]) -> str | None:
    for url in urls:
        blocked = url_blocked_message(user_id, lang, url)
        if blocked:
            return blocked
    return None


def count_platform_download(platform_key: str) -> None:
    """Add one successful download to its platform's counter."""
    if _platform_stats is not None:
        _platform_stats.add(platform_key)


def count_daily_download() -> None:
    """Add one successful download to today's growth numbers."""
    if _growth is not None:
        _growth.add_download()


GROWTH_BARS = "▁▂▃▄▅▆▇"


def growth_text(lang: str) -> str:
    """The owner's last seven days: downloads, new users and money per day."""
    rows = _growth.recent(7) if _growth is not None else []
    total_downloads = sum(row["downloads"] for row in rows)
    total_users = sum(row["users"] for row in rows)
    total_ks = sum(row["Ks"] for row in rows)
    total_usdt = round(sum(row["USDT"] for row in rows), 2)
    peak = max((row["downloads"] for row in rows), default=0)
    best_day = "-"
    if peak:
        best_day = next(row["date"] for row in rows if row["downloads"] == peak)
    lines = [
        i18n.t(lang, "growth_header"),
        "",
        i18n.t(
            lang,
            "growth_total_line",
            downloads=total_downloads,
            users=total_users,
            money=money_text(total_ks, total_usdt),
        ),
        i18n.t(lang, "growth_best_line", day=best_day, downloads=peak),
        "",
    ]
    for row in rows:
        index = round(row["downloads"] / peak * (len(GROWTH_BARS) - 1)) if peak else 0
        lines.append(
            i18n.t(
                lang,
                "growth_day_line",
                day=row["date"][5:],
                bar=GROWTH_BARS[index],
                downloads=row["downloads"],
                users=row["users"],
                money=money_text(row["Ks"], row["USDT"]),
            )
        )
    return "\n".join(lines)


def weekly_report_text(lang: str) -> str:
    """The owner's last seven days: totals, best day and top platform."""
    rows = _growth.recent(7) if _growth is not None else []
    total_downloads = sum(row["downloads"] for row in rows)
    total_users = sum(row["users"] for row in rows)
    total_ks = sum(row["Ks"] for row in rows)
    total_usdt = round(sum(row["USDT"] for row in rows), 2)
    peak = max((row["downloads"] for row in rows), default=0)
    best_day = "-"
    if peak:
        best_day = next(row["date"] for row in rows if row["downloads"] == peak)
    top_row = None
    if _platform_stats is not None:
        items = _platform_stats.items()
        if items:
            top_row = items[0]
    lines = [
        i18n.t(lang, "report_header"),
        "",
        i18n.t(
            lang,
            "growth_total_line",
            downloads=total_downloads,
            users=total_users,
            money=money_text(total_ks, total_usdt),
        ),
        i18n.t(lang, "growth_best_line", day=best_day, downloads=peak),
    ]
    if top_row is not None:
        lines.append(
            i18n.t(
                lang,
                "report_platform_line",
                platform=PLATFORMS.get(top_row[0], top_row[0]),
                count=top_row[1],
            )
        )
    else:
        lines.append(i18n.t(lang, "report_platform_none"))
    return "\n".join(lines)


def platformstats_text(lang: str) -> str:
    rows = _platform_stats.items() if _platform_stats is not None else []
    if not rows:
        return i18n.t(lang, "platformstats_empty")
    lines = [i18n.t(lang, "platformstats_header"), ""]
    for index, (key, count) in enumerate(rows, 1):
        lines.append(
            i18n.t(
                lang,
                "platformstats_line",
                index=index,
                name=PLATFORMS.get(key, key),
                count=count,
            )
        )
    return "\n".join(lines)


def premium_status_line(user_id: int, lang: str) -> str:
    plan = active_subscription(user_id)
    if plan is None:
        return ""
    return i18n.t(
        lang,
        "premium_status_line",
        plan=plan[0].name,
        until=myanmar_date_text(plan[1]),
    )


def promo_percent(user_id: int) -> tuple[str, int] | None:
    """The promo code this user applied, with its percent, if it still exists."""
    code = _promo_codes.get(user_id)
    if not code or _promos is None:
        return None
    percent = _promos.get(code)
    if percent is None:
        _promo_codes.pop(user_id, None)
        return None
    return code, percent


def discounted_ks(plan: Plan, percent: int) -> int:
    return max(1, round(plan.price_ks * (100 - percent) / 100))


def discounted_usdt(plan: Plan, percent: int) -> str:
    try:
        base = float(plan.price_usdt)
    except ValueError:
        base = 0.0
    text = f"{base * (100 - percent) / 100:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def plan_prices(plan: Plan, percent: int | None) -> tuple[str, str]:
    """The plan's Ks and USDT prices, discounted when a promo is applied."""
    if percent is None:
        return f"{plan.price_ks:,}", plan.price_usdt
    return f"{discounted_ks(plan, percent):,}", discounted_usdt(plan, percent)


def premium_plans() -> list[Plan]:
    """Enabled plans shown on /premium, capped so the message fits Telegram."""
    plans: list[Plan] = []
    used = 0
    for plan in PLANS.values():
        if not plan.enabled:
            continue
        size = (
            len(plan.name)
            + len(plan_platforms_text(plan.key, i18n.DEFAULT))
            + 90
        )
        if plans and used + size > 2400:
            break
        plans.append(plan)
        used += size
    return plans


def premium_text(user_id: int, lang: str) -> str:
    promo = promo_percent(user_id)
    percent = promo[1] if promo else None
    lines = [i18n.t(lang, "premium_header"), ""]
    if promo:
        lines.append(
            i18n.t(
                lang,
                "premium_promo_active",
                code=html.escape(promo[0]),
                percent=promo[1],
            )
        )
        lines.append("")
    shown_plans = premium_plans()
    if not shown_plans:
        lines.append(i18n.t(lang, "premium_no_plans"))
    for plan in shown_plans:
        ks, usdt = plan_prices(plan, percent)
        lines.append(
            i18n.t(
                lang,
                "premium_plan_line",
                name=plan.name,
                days=plan.days,
                limit=plan_limit_text(plan, lang),
                ks=ks,
                usdt=usdt,
            )
        )
        lines.append(
            i18n.t(
                lang,
                "premium_plan_platforms",
                platforms=plan_platforms_text(plan.key, lang),
            )
        )
    lines += ["", i18n.t(lang, "premium_pay_header")]
    for method in PAYMENT_METHODS.values():
        lines.append(
            i18n.t(
                lang,
                "premium_pay_line",
                method=method["label"],
                account=html.escape(method["account"]),
            )
        )
    lines.append("")
    status = premium_status_line(user_id, lang)
    lines.append(status or i18n.t(lang, "premium_free_line"))
    return "\n".join(lines)


def payment_amount_text(entry: dict) -> str:
    """The money of one payment as written in the CSV export."""
    amount = entry.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return ""
    if entry.get("currency") == "USDT":
        text = f"{float(amount):.2f}".rstrip("0").rstrip(".")
        return f"{text} USDT"
    return f"{int(amount)} Ks"


async def export_payments(bot: Bot, message: Message, lang: str) -> None:
    """Send every approved payment to the owner as a CSV file."""
    if _payments is None:
        await message.answer(i18n.t(lang, "subhistory_empty"))
        return
    rows = _payments.entries()
    if not rows:
        await message.answer(i18n.t(lang, "subhistory_empty"))
        return
    workdir = Path(tempfile.mkdtemp(prefix="tgpay-"))
    try:
        path = workdir / "payments.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["user_id", "plan", "days", "method", "amount", "time"])
            for entry in rows:
                writer.writerow(
                    [
                        entry.get("user_id", ""),
                        entry.get("plan", ""),
                        entry.get("days", ""),
                        entry.get("method", ""),
                        payment_amount_text(entry),
                        entry.get("at", ""),
                    ]
                )
        await send_with_flood_wait(
            bot.send_document,
            message.chat.id,
            FSInputFile(path, filename="payments.csv"),
            caption=i18n.t(lang, "subhistory_export_caption", count=len(rows)),
        )
    except TelegramAPIError:
        log.exception("sending payments CSV failed")
        await message.reply(i18n.t(lang, "export_error"))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def payment_time_text(raw: object) -> str:
    """A payment's UTC time shown in Myanmar time, the way the panel shows it."""
    text = str(raw or "")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return text[:16].replace("T", " ")
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(MYANMAR_TZ).strftime("%Y-%m-%d %H:%M")


def myanmar_date_text(raw: object) -> str:
    """A UTC timestamp's date shown in Myanmar time, the way the panel shows it."""
    text = str(raw or "")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return text[:10]
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(MYANMAR_TZ).strftime("%Y-%m-%d")


def payment_lines_text(
    lang: str, entries: list[dict], own: bool
) -> tuple[str, int]:
    """One line per payment, newest first, and how many rows fitted."""
    key = "mypayments_line" if own else "payment_line"
    rejected_key = "mypayments_rejected_line" if own else "payment_rejected_line"
    lines: list[str] = []
    used = 0
    shown = 0
    for index, entry in enumerate(entries, 1):
        at = payment_time_text(entry.get("at", ""))
        fields: dict[str, object] = {
            "index": index,
            "plan": html.escape(str(entry.get("plan", ""))),
            "days": entry.get("days", ""),
            "method": html.escape(str(entry.get("method", ""))),
            "at": at,
        }
        if not own:
            fields["user_id"] = entry.get("user_id", "")
        if entry.get("status") == "rejected":
            fields["reason"] = html.escape(str(entry.get("reason", ""))[:200] or "-")
            line = i18n.t(lang, rejected_key, **fields)
        else:
            line = i18n.t(lang, key, **fields)
        if used + len(line) + 1 > 3500:
            break
        lines.append(line)
        used += len(line) + 1
        shown = index
    if shown < len(entries):
        lines.append(i18n.t(lang, "summary_more", count=len(entries) - shown))
    return "\n".join(lines), shown


def payment_slip_token(file_id: str) -> str:
    """A short, stable button id for one receipt file id."""
    return hashlib.sha1(file_id.encode("utf-8")).hexdigest()[:12]


def known_payment_slips() -> list[str]:
    """Every receipt file id the bot can still resend, newest first."""
    slips: list[str] = []
    if _payments is not None:
        slips += [
            str(entry.get("slip", ""))
            for entry in _payments.recent(500)
            if entry.get("slip")
        ]
    if _premium_requests is not None:
        slips += [
            str(request.get("slip", ""))
            for request in _premium_requests.values()
            if request.get("slip")
        ]
    return [slip for slip in slips if slip]


def payment_slip_keyboard(lang: str, entries: list[dict]) -> InlineKeyboardMarkup | None:
    """A receipt button for each /subhistory record that has a slip."""
    label = i18n.t(lang, "payment_slip_button")
    rows: list[list[InlineKeyboardButton]] = []
    for entry in entries:
        file_id = str(entry.get("slip", "") or "")
        if not file_id:
            continue
        token = payment_slip_token(file_id)
        rows.append([button(label, f"slip:{token}")])
    if not rows:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


def money_text(ks: int, usdt: float) -> str:
    """A Ks / USDT total as one line, for the revenue summary."""
    parts: list[str] = []
    if ks:
        parts.append(f"{ks:,} Ks")
    if usdt:
        text = f"{usdt:.2f}".rstrip("0").rstrip(".")
        parts.append(f"{text} USDT")
    return " + ".join(parts) if parts else "0 Ks"


def substats_text(lang: str, payments: PaymentLog) -> str:
    """The owner's revenue summary: totals, this month, by plan and method."""
    stats = payments.summary()
    total = stats["total"]
    if not total["count"]:
        return i18n.t(lang, "substats_empty")
    lines = [
        i18n.t(lang, "substats_header"),
        "",
        i18n.t(
            lang,
            "substats_total_line",
            count=total["count"],
            money=money_text(total["Ks"], total["USDT"]),
        ),
        i18n.t(
            lang,
            "substats_today_line",
            count=stats["today"]["count"],
            money=money_text(stats["today"]["Ks"], stats["today"]["USDT"]),
        ),
        i18n.t(
            lang,
            "substats_month_line",
            count=stats["month"]["count"],
            money=money_text(stats["month"]["Ks"], stats["month"]["USDT"]),
        ),
    ]
    for header_key, rows in (
        ("substats_plan_header", stats["by_plan"]),
        ("substats_method_header", stats["by_method"]),
    ):
        if not rows:
            continue
        lines += ["", i18n.t(lang, header_key)]
        for row in rows:
            lines.append(
                i18n.t(
                    lang,
                    "substats_line",
                    name=html.escape(str(row["name"])),
                    count=row["count"],
                    money=money_text(row["Ks"], row["USDT"]),
                )
            )
    return "\n".join(lines)


def top_text(lang: str) -> str:
    """The owner's top five inviters and top five spending users."""
    inviters = _referrals.top(5) if _referrals is not None else []
    spenders = _payments.top_spenders(5) if _payments is not None else []
    lines = [i18n.t(lang, "top_header"), ""]
    lines.append(i18n.t(lang, "top_inviters_header"))
    if inviters:
        for index, (user_id, count) in enumerate(inviters, 1):
            lines.append(
                i18n.t(
                    lang,
                    "top_inviter_line",
                    index=index,
                    user_id=user_id,
                    count=count,
                )
            )
    else:
        lines.append(i18n.t(lang, "top_empty"))
    lines += ["", i18n.t(lang, "top_spenders_header")]
    if spenders:
        for index, row in enumerate(spenders, 1):
            lines.append(
                i18n.t(
                    lang,
                    "top_spender_line",
                    index=index,
                    user_id=row["user_id"],
                    money=money_text(row["Ks"], row["USDT"]),
                )
            )
    else:
        lines.append(i18n.t(lang, "top_empty"))
    return "\n".join(lines)


def promocode_stats_text(lang: str, payments: PaymentLog) -> str:
    """The owner's promo code usage report: uses and total discount per code."""
    rows = payments.promo_stats()
    if not rows:
        return i18n.t(lang, "promostats_empty")
    lines = [i18n.t(lang, "promostats_header")]
    for row in rows:
        lines.append(
            i18n.t(
                lang,
                "promostats_line",
                code=html.escape(row["code"]),
                count=row["count"],
                money=money_text(row["Ks"], row["USDT"]),
            )
        )
    return "\n".join(lines)


def promocode_state_text(lang: str, entry: dict) -> str:
    """The uses, expiry and used-up note shown after one promo code."""
    parts: list[str] = []
    max_uses = entry.get("max_uses")
    if max_uses is not None:
        parts.append(
            i18n.t(
                lang,
                "promocode_uses_part",
                remaining=entry.get("remaining", 0),
                max_uses=max_uses,
            )
        )
    expires = str(entry.get("expires", "") or "")
    if expires:
        parts.append(i18n.t(lang, "promocode_expires_part", date=expires))
    if not entry.get("active", True):
        parts.append(i18n.t(lang, "promocode_over_part"))
    return "".join(parts)


async def redeem_gift(message: Message, lang: str, raw_code: str) -> None:
    """Redeem one gift subscription code for the user who sent /redeem."""
    raw_code = raw_code.strip()
    code = raw_code.split()[0] if raw_code else ""
    if not code:
        await message.reply(i18n.t(lang, "redeem_usage"))
        return
    if _gifts is None or _subs is None:
        await message.reply(i18n.t(lang, "redeem_invalid"))
        return
    detail = _gifts.lookup(code)
    if detail is None:
        await message.reply(i18n.t(lang, "redeem_invalid"))
        return
    if detail["expired"]:
        await message.reply(i18n.t(lang, "redeem_expired"))
        return
    if detail["exhausted"]:
        await message.reply(i18n.t(lang, "redeem_used_up"))
        return
    plan = PLANS.get(detail["plan"])
    if plan is None:
        await message.reply(i18n.t(lang, "redeem_bad_plan"))
        return
    status, entry = _gifts.claim(code)
    if status == "expired":
        await message.reply(i18n.t(lang, "redeem_expired"))
        return
    if status == "used_up":
        await message.reply(i18n.t(lang, "redeem_used_up"))
        return
    if status != "ok" or entry is None:
        await message.reply(i18n.t(lang, "redeem_invalid"))
        return
    until = _subs.grant(message.from_user.id, plan.key, int(entry["days"]))
    await message.reply(
        i18n.t(
            lang,
            "redeem_success",
            plan=html.escape(plan.name),
            days=entry["days"],
            until=myanmar_date_text(until),
        )
    )


def setpremium_text(lang: str) -> str:
    """What the owner sees for /setpremium with no arguments."""
    lines = [
        i18n.t(lang, "setpremium_header"),
        "",
        i18n.t(lang, "setpremium_free_line", limit=free_limit_text(lang)),
        i18n.t(
            lang,
            "premium_plan_platforms",
            platforms=plan_platforms_text("free", lang),
        ),
    ]
    for plan in PLANS.values():
        lines.append(
            i18n.t(
                lang,
                "premium_plan_line",
                name=plan.name,
                days=plan.days,
                limit=plan_limit_text(plan, lang),
                ks=f"{plan.price_ks:,}",
                usdt=plan.price_usdt,
            )
        )
        lines.append(
            i18n.t(
                lang,
                "premium_plan_platforms",
                platforms=plan_platforms_text(plan.key, lang),
            )
        )
        if not plan.enabled:
            lines.append(i18n.t(lang, "setpremium_plan_off"))
    lines += ["", i18n.t(lang, "premium_pay_header")]
    for method in PAYMENT_METHODS.values():
        lines.append(
            i18n.t(
                lang,
                "premium_pay_line",
                method=method["label"],
                account=html.escape(method["account"]),
            )
        )
    lines += ["", i18n.t(lang, "setpremium_usage")]
    return "\n".join(lines)


def trial_plan_key() -> str | None:
    """The plan the free trial uses: the first enabled paid plan."""
    for plan in PLANS.values():
        if plan.enabled:
            return plan.key
    for plan in PLANS.values():
        return plan.key
    return None


def trial_available(user_id: int) -> bool:
    """True when this user may still take the free trial."""
    if _trials is None or _subs is None or trial_days() <= 0:
        return False
    if trial_plan_key() is None:
        return False
    if _trials.claimed(user_id):
        return False
    return active_subscription(user_id) is None


def premium_keyboard(user_id: int, lang: str) -> InlineKeyboardMarkup:
    promo = promo_percent(user_id)
    percent = promo[1] if promo else None
    rows: list[list[InlineKeyboardButton]] = []
    for plan in premium_plans():
        ks, usdt = plan_prices(plan, percent)
        rows.append(
            [
                button(
                    i18n.t(
                        lang,
                        "premium_buy_button",
                        name=plan.name,
                        ks=ks,
                        usdt=usdt,
                    ),
                    f"pr:plan:{plan.key}",
                    "success",
                )
            ]
        )
    if trial_available(user_id):
        rows.append(
            [
                button(
                    i18n.t(lang, "premium_trial_button", days=trial_days()),
                    "pr:trial",
                    "primary",
                )
            ]
        )
    rows.append([button(i18n.t(lang, "premium_promo_button"), "pr:promo", "primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def premium_methods_keyboard(plan: Plan, lang: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, method in PAYMENT_METHODS.items():
        rows.append(
            [button(f"💳 {method['label']}", f"pr:pay:{plan.key}:{key}", "primary")]
        )
    rows.append([button(i18n.t(lang, "premium_back"), "pr:open", "primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def premium_price(plan: Plan, method_key: str, percent: int | None = None) -> str:
    ks, usdt = plan_prices(plan, percent)
    if method_key == "binance":
        return f"{usdt} USDT"
    return f"{ks} Ks"


def quote_payment(
    plan: Plan, method_key: str, percent: int | None
) -> dict[str, object]:
    """The days, shown price and logged amount a payment is agreed at."""
    if method_key == "binance":
        try:
            base_usdt = float(plan.price_usdt)
        except ValueError:
            base_usdt = 0.0
        amount: int | float = float(plan_prices(plan, percent)[1])
        currency = "USDT"
        discount: int | float = round(base_usdt - amount, 2)
    else:
        amount = discounted_ks(plan, percent) if percent else plan.price_ks
        currency = "Ks"
        discount = plan.price_ks - int(amount)
    return {
        "plan_name": plan.name,
        "days": plan.days,
        "price": premium_price(plan, method_key, percent),
        "amount": amount,
        "currency": currency,
        "discount": discount if percent else 0,
    }


def agreed_quote(
    request: dict, plan: Plan, percent: int | None
) -> dict[str, object]:
    """The payment terms stored on a request, or a fresh quote for older ones."""
    quote = quote_payment(plan, str(request.get("method", "")), percent)
    for name in ("plan_name", "days", "price", "amount", "currency", "discount"):
        if name in request:
            quote[name] = request[name]
    return quote


async def handle_premium_receipt(bot: Bot, message: Message, lang: str) -> None:
    """Send a payment receipt to the owner for approval."""
    user_id = message.from_user.id if message.from_user else message.chat.id
    pending = _premium_pending.pop(user_id, None)
    if pending is None:
        return
    plan = PLANS.get(pending.get("plan", ""))
    method_key = pending.get("method", "")
    method = PAYMENT_METHODS.get(method_key)
    if plan is None or method is None:
        await message.reply(i18n.t(lang, "premium_expired"))
        return
    promo_code = str(pending.get("promo", ""))
    try:
        percent = int(pending.get("percent", "") or "0")
    except ValueError:
        percent = 0
    if percent <= 0:
        percent = 0
        promo_code = ""
    slip = ""
    if message.photo:
        slip = message.photo[-1].file_id
    elif message.video:
        slip = message.video.file_id
    elif message.animation:
        slip = message.animation.file_id
    elif message.document:
        slip = message.document.file_id
    quote = quote_payment(plan, method_key, percent or None)
    for name in ("plan_name", "days", "price", "amount", "currency", "discount"):
        if name in pending:
            quote[name] = pending[name]
    token = secrets.token_hex(6)
    _premium_requests[token] = {
        "user_id": user_id,
        "plan": plan.key,
        "method": method_key,
        "lang": lang,
        "promo": promo_code,
        "percent": percent,
        "slip": slip,
        **quote,
    }
    await message.reply(i18n.t(lang, "premium_receipt_sent"))
    if _owner_id is None:
        return
    await ensure_user_notes(_owner_id)
    owner_lang = user_lang(_owner_id)
    name = (message.from_user.full_name if message.from_user else "") or str(user_id)
    caption = i18n.t(
        owner_lang,
        "premium_request_caption",
        name=html.escape(name),
        user_id=user_id,
        plan=html.escape(str(quote["plan_name"])),
        method=method["label"],
        price=html.escape(str(quote["price"])),
    )
    if promo_code:
        caption += "\n" + i18n.t(
            owner_lang,
            "premium_request_promo_line",
            code=html.escape(promo_code),
            percent=percent,
        )
    user_caption = (message.caption or "").strip()
    if user_caption and not user_caption.startswith("/"):
        caption += "\n\n<code>" + html.escape(user_caption[:300]) + "</code>"
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(i18n.t(owner_lang, "premium_approve"), f"pa:ok:{token}", "success"),
                button(i18n.t(owner_lang, "premium_reject"), f"pa:no:{token}", "danger"),
            ]
        ]
    )
    sent = None
    try:
        if message.photo:
            sent = await send_with_flood_wait(
                bot.send_photo,
                _owner_id,
                message.photo[-1].file_id,
                caption=caption,
                reply_markup=markup,
            )
        elif message.video:
            sent = await send_with_flood_wait(
                bot.send_video,
                _owner_id,
                message.video.file_id,
                caption=caption,
                reply_markup=markup,
            )
        elif message.animation:
            sent = await send_with_flood_wait(
                bot.send_animation,
                _owner_id,
                message.animation.file_id,
                caption=caption,
                reply_markup=markup,
            )
        elif message.document:
            sent = await send_with_flood_wait(
                bot.send_document,
                _owner_id,
                message.document.file_id,
                caption=caption,
                reply_markup=markup,
            )
        else:
            text = caption
            if message.text:
                text += "\n\n<code>" + html.escape(message.text[:300]) + "</code>"
            sent = await send_with_flood_wait(
                bot.send_message, _owner_id, text, reply_markup=markup
            )
    except TelegramAPIError:
        log.exception("premium receipt to owner failed")
    if sent is not None:
        request = _premium_requests.get(token)
        if request is not None:
            request["owner_chat"] = _owner_id
            request["owner_message"] = sent.message_id
            _premium_requests.save()


async def clear_request_markup(bot: Bot, request: dict) -> None:
    """Remove the ✅/❌ buttons once a payment request has been decided."""
    chat_id = request.get("owner_chat")
    message_id = request.get("owner_message")
    if not isinstance(chat_id, int) or not isinstance(message_id, int):
        return
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_reply_markup(
            chat_id=chat_id, message_id=message_id, reply_markup=None
        )


async def mark_premium_request(message: Message, note: str) -> None:
    with contextlib.suppress(TelegramAPIError):
        if message.caption is not None:
            await message.edit_caption(
                caption=(message.caption or "") + "\n\n" + note, reply_markup=None
            )
        else:
            await message.edit_text(
                (message.text or "") + "\n\n" + note, reply_markup=None
            )


@router.callback_query(F.data == "pr:open")
async def on_premium_open(callback: CallbackQuery) -> None:
    assert callback.message is not None
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    await callback.message.answer(
        premium_text(callback.from_user.id, lang),
        reply_markup=premium_keyboard(callback.from_user.id, lang),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data == "pr:promo")
async def on_premium_promo(callback: CallbackQuery) -> None:
    assert callback.message is not None
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    _promo_waiting[callback.from_user.id] = time.time()
    await callback.message.answer(i18n.t(lang, "premium_promo_prompt"))


@router.callback_query(F.data == "pr:trial")
async def on_premium_trial(callback: CallbackQuery) -> None:
    assert callback.message is not None
    lang = user_lang(callback.from_user.id)
    user_id = callback.from_user.id
    days = trial_days()
    if _subs is None or _trials is None or days <= 0:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    if _trials.claimed(user_id):
        await callback.answer(i18n.t(lang, "premium_trial_used"), show_alert=True)
        return
    if active_subscription(user_id) is not None:
        await callback.answer(
            i18n.t(lang, "premium_trial_has_plan"), show_alert=True
        )
        return
    plan_key = trial_plan_key()
    if plan_key is None:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    if not _trials.claim(user_id):
        await callback.answer(i18n.t(lang, "premium_trial_used"), show_alert=True)
        return
    until = _subs.grant(user_id, plan_key, days)
    await callback.answer()
    await callback.message.answer(
        i18n.t(
            lang,
            "premium_trial_started",
            plan=PLANS[plan_key].name,
            until=myanmar_date_text(until),
        )
    )
    await callback.message.answer(
        premium_text(user_id, lang),
        reply_markup=premium_keyboard(user_id, lang),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data.startswith("pr:plan:"))
async def on_premium_plan(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    plan = PLANS.get(parts[2]) if len(parts) == 3 else None
    if plan is None or not plan.enabled:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    await callback.answer()
    promo = promo_percent(callback.from_user.id)
    ks, usdt = plan_prices(plan, promo[1] if promo else None)
    text = i18n.t(
        lang,
        "premium_plan_summary",
        name=plan.name,
        days=plan.days,
        limit=plan_limit_text(plan, lang),
        ks=ks,
        usdt=usdt,
    )
    if promo:
        text += "\n" + i18n.t(
            lang,
            "premium_promo_active",
            code=html.escape(promo[0]),
            percent=promo[1],
        )
    await callback.message.answer(
        text + "\n\n" + i18n.t(lang, "premium_choose_method"),
        reply_markup=premium_methods_keyboard(plan, lang),
    )


@router.callback_query(F.data.startswith("pr:pay:"))
async def on_premium_pay(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    plan = PLANS.get(parts[2]) if len(parts) == 4 else None
    method = PAYMENT_METHODS.get(parts[3]) if len(parts) == 4 else None
    if plan is None or method is None or not plan.enabled:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    await callback.answer()
    promo = promo_percent(callback.from_user.id)
    percent = promo[1] if promo else None
    quote = quote_payment(plan, parts[3], percent)
    _premium_pending[callback.from_user.id] = {
        "plan": plan.key,
        "method": parts[3],
        "promo": promo[0] if promo else "",
        "percent": str(percent) if percent else "",
        "at": time.time(),
        **quote,
    }
    instructions = i18n.t(
        lang,
        "premium_pay_instructions",
        plan=html.escape(str(quote["plan_name"])),
        method=method["label"],
        price=html.escape(str(quote["price"])),
        account=html.escape(method["account"]),
    )
    qr_file = (
        _premium_settings.qr(parts[3]) if _premium_settings is not None else None
    )
    if qr_file:
        try:
            await callback.message.answer_photo(
                qr_file, caption=instructions, reply_markup=None
            )
            return
        except TelegramAPIError:
            log.info("QR photo failed for %s, sending text only", parts[3])
    await callback.message.answer(instructions, reply_markup=None)


async def apply_payment_decision(
    bot: Bot, token: str, action: str, reason: str = ""
) -> tuple[str, str]:
    """Approve or reject one pending payment request.

    Returns ("ok", until), ("no", "") or ("expired", ""). The buyer is told the
    result; an approved payment goes into the log and the day's totals, while a
    rejection is logged with its reason and grants nothing. The request's quoted
    days and price are used even if the plan was edited while it was waiting.
    """
    reason = str(reason or "").strip()[:500]
    request = _premium_requests.get(token)
    plan = PLANS.get(str(request.get("plan", ""))) if request is not None else None
    if request is None or action not in ("ok", "no") or _subs is None or plan is None:
        return "expired", ""
    _premium_requests.pop(token, None)
    try:
        buyer_id = int(request.get("user_id", 0))
    except (TypeError, ValueError):
        buyer_id = 0
    if buyer_id <= 0:
        return "expired", ""
    buyer_lang = request.get("lang", "")
    if not isinstance(buyer_lang, str) or buyer_lang not in i18n.LANGS:
        buyer_lang = i18n.DEFAULT
    method_key = str(request.get("method", ""))
    method = PAYMENT_METHODS.get(method_key)
    try:
        percent = int(request.get("percent", 0) or 0)
    except (TypeError, ValueError):
        percent = 0
    if percent <= 0:
        percent = 0
    quote = agreed_quote(request, plan, percent or None)
    days = quote.get("days")
    if isinstance(days, bool) or not isinstance(days, int) or days <= 0:
        days = plan.days
    plan_name = str(quote.get("plan_name") or plan.name)
    amount = quote.get("amount")
    currency = quote.get("currency")
    if (
        isinstance(amount, bool)
        or not isinstance(amount, (int, float))
        or amount <= 0
    ):
        fallback = quote_payment(plan, method_key, percent or None)
        amount = fallback["amount"]
        currency = fallback["currency"]
    if currency not in ("Ks", "USDT"):
        currency = "USDT" if method_key == "binance" else "Ks"
    discount = quote.get("discount")
    if (
        isinstance(discount, bool)
        or not isinstance(discount, (int, float))
        or discount < 0
        or not percent
    ):
        discount = 0
    if action == "ok":
        until = _subs.grant(buyer_id, plan.key, days)
        _promo_codes.pop(buyer_id, None)
        if _payments is not None:
            promo_code = str(request.get("promo", ""))
            _payments.record(
                buyer_id,
                plan_name,
                days,
                method["label"] if method else method_key,
                amount,
                currency,
                promo=promo_code,
                discount=discount,
                slip=str(request.get("slip", "")),
            )
            if promo_code and percent and _promos is not None:
                _promos.consume(promo_code)
            if _growth is not None:
                _growth.add_money(amount, currency)
        with contextlib.suppress(TelegramAPIError):
            await send_with_flood_wait(
                bot.send_message,
                buyer_id,
                i18n.t(
                    buyer_lang,
                    "premium_activated",
                    plan=html.escape(plan_name),
                    until=myanmar_date_text(until),
                ),
            )
        await clear_request_markup(bot, request)
        return "ok", until
    if _payments is not None:
        _payments.record_rejected(
            buyer_id,
            plan_name,
            days,
            method["label"] if method else method_key,
            reason,
            amount=amount,
            currency=currency,
            promo=str(request.get("promo", "")),
            discount=discount,
            slip=str(request.get("slip", "")),
        )
    text = i18n.t(buyer_lang, "premium_rejected")
    if reason:
        text += i18n.t(
            buyer_lang,
            "premium_rejected_reason_line",
            reason=html.escape(reason),
        )
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(
            bot.send_message, buyer_id, text
        )
    await clear_request_markup(bot, request)
    return "no", ""


@router.callback_query(F.data.startswith("pa:"))
async def on_premium_decide(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    if _owner_id is None or callback.from_user.id != _owner_id:
        await callback.answer(i18n.t(lang, "admin_denied"), show_alert=True)
        return
    parts = callback.data.split(":")
    action = parts[1] if len(parts) == 3 else ""
    token = parts[2] if len(parts) == 3 else ""
    request = _premium_requests.get(token)
    if request is None or action not in ("ok", "no") or _subs is None:
        await callback.answer(i18n.t(lang, "premium_expired"), show_alert=True)
        return
    if action == "no":
        _reject_waiting[callback.from_user.id] = (token, time.time())
        await callback.answer()
        await callback.message.answer(i18n.t(lang, "premium_reject_reason_ask"))
        return
    _reject_waiting.pop(callback.from_user.id, None)
    kind, until = await apply_payment_decision(bot, token, action)
    if kind == "expired":
        await callback.answer(i18n.t(lang, "premium_expired"), show_alert=True)
        return
    await callback.answer(
        i18n.t(lang, "premium_approved_note", until=myanmar_date_text(until))
    )
    await mark_premium_request(
        callback.message,
        i18n.t(lang, "premium_approved_note", until=myanmar_date_text(until)),
    )


SLIP_SUFFIXES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "video/mp4": ".mp4",
    "application/pdf": ".pdf",
}


async def resend_payment_slip(bot: Bot, chat_id: int, file_id: str) -> bool:
    """Send one payment slip again: photo or video when it is one, else a file."""
    try:
        remote = await bot.get_file(file_id)
    except TelegramAPIError:
        remote = None
    if remote is not None and remote.file_path:
        mime = _slip_mime(remote.file_path)
        try:
            if mime.startswith("image/"):
                await send_with_flood_wait(bot.send_photo, chat_id, file_id)
            elif mime.startswith("video/"):
                await send_with_flood_wait(bot.send_video, chat_id, file_id)
            else:
                await send_with_flood_wait(bot.send_document, chat_id, file_id)
            return True
        except TelegramAPIError:
            log.info("sending payment slip %s by id failed, downloading it", file_id)
    slip = await web_payment_slip(file_id)
    if slip is None:
        return False
    data, mime = slip
    upload = BufferedInputFile(data, filename="slip" + SLIP_SUFFIXES.get(mime, ".bin"))
    try:
        if mime.startswith("image/"):
            await send_with_flood_wait(bot.send_photo, chat_id, upload)
        elif mime.startswith("video/"):
            await send_with_flood_wait(bot.send_video, chat_id, upload)
        else:
            await send_with_flood_wait(bot.send_document, chat_id, upload)
    except TelegramAPIError:
        log.exception("resending payment slip failed")
        return False
    return True


@router.callback_query(F.data.startswith("slip:"))
async def on_payment_slip(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    if _owner_id is None or callback.from_user.id != _owner_id:
        await callback.answer(i18n.t(lang, "admin_denied"), show_alert=True)
        return
    token = callback.data.split(":", 1)[1]
    file_id = next(
        (slip for slip in known_payment_slips() if payment_slip_token(slip) == token),
        "",
    )
    if not file_id:
        await callback.answer(i18n.t(lang, "payment_slip_missing"), show_alert=True)
        return
    await callback.answer()
    if await resend_payment_slip(bot, callback.message.chat.id, file_id):
        return
    await callback.message.answer(i18n.t(lang, "payment_slip_failed"))


CLEAR_TARGETS = ("history", "follows", "all")


async def clear_saved(message: Message, lang: str, text: str) -> None:
    """Delete the records kept in this user's chat note."""
    assert _notes is not None
    pieces = text.split()
    what = pieces[1].strip().lower() if len(pieces) > 1 else ""
    if what not in CLEAR_TARGETS:
        await message.reply(i18n.t(lang, "clear_usage"))
        return
    removed = _notes.clear(message.from_user.id, what)
    if not any(removed.values()):
        await message.reply(i18n.t(lang, "clear_nothing"))
        return
    if what == "all":
        await message.reply(
            i18n.t(
                lang,
                "clear_all",
                history=removed.get("history", 0),
                follows=removed.get("follows", 0),
            )
        )
        return
    await message.reply(
        i18n.t(lang, f"clear_{what}", count=removed.get(what, 0))
    )


async def handle_feedback(
    bot: Bot, message: Message, lang: str, text: str
) -> None:
    """Forward a user's message to the owner with their name and id."""
    pieces = text.split(None, 1)
    body = pieces[1].strip() if len(pieces) > 1 else ""
    if not body:
        await message.reply(i18n.t(lang, "feedback_usage"))
        return
    if _owner_id is None:
        await message.reply(i18n.t(lang, "feedback_failed"))
        return
    user = message.from_user
    sender = (
        f"@{user.username}" if user.username else (user.full_name or str(user.id))
    )
    if _feedback is not None:
        _feedback.add(user.id, sender, body)
    await ensure_user_notes(_owner_id)
    owner_lang = user_lang(_owner_id)
    try:
        await send_with_flood_wait(
            bot.send_message,
            _owner_id,
            i18n.t(
                owner_lang,
                "feedback_to_owner",
                name=html.escape(sender[:100]),
                user_id=user.id,
                text=html.escape(body[:3000]),
            ),
        )
    except TelegramAPIError:
        await message.reply(i18n.t(lang, "feedback_failed"))
        return
    await message.reply(i18n.t(lang, "feedback_sent"))


async def handle_reply(
    bot: Bot, message: Message, lang: str, text: str
) -> None:
    """Let the owner answer a user with /reply <user_id> <message>."""
    if _owner_id is None or message.from_user.id != _owner_id:
        await message.answer(i18n.t(lang, "admin_denied"))
        return
    pieces = text.split(None, 2)
    target: int | None = None
    if len(pieces) >= 3:
        try:
            target = int(pieces[1])
        except ValueError:
            target = None
    body = pieces[2].strip() if len(pieces) >= 3 else ""
    if target is None or target <= 0 or not body:
        await message.reply(i18n.t(lang, "reply_usage"))
        return
    await ensure_user_notes(target)
    try:
        await send_with_flood_wait(
            bot.send_message,
            target,
            i18n.t(
                user_lang(target),
                "reply_to_user",
                text=html.escape(body[:3000]),
            ),
        )
    except TelegramAPIError:
        await message.reply(i18n.t(lang, "reply_failed", user_id=target))
        return
    await message.reply(i18n.t(lang, "reply_sent", user_id=target))


def queue_detail(progress: Progress, lang: str) -> str:
    if progress.stage == "downloading":
        parts = [i18n.t(lang, "queue_stage_downloading")]
        percent = progress.percent
        if percent is not None:
            parts.append(f"{percent:.0f}%")
        parts.append(
            f"{human_bytes(progress.downloaded)} / {human_bytes(progress.total)}"
        )
        if progress.speed:
            parts.append(f"{human_bytes(progress.speed)}/s")
        return " • ".join(parts)
    if progress.stage == "converting":
        return i18n.t(lang, "queue_stage_converting")
    if progress.stage == "uploading":
        return i18n.t(lang, "queue_stage_uploading")
    return i18n.t(lang, "queue_stage_starting")


def queue_item_title(progress: Progress, title: str) -> str:
    if progress.label:
        return progress.label.split("\n")[0][:120]
    clean = (title or "").strip() or "…"
    short = clean[:80] + ("…" if len(clean) > 80 else "")
    return html.escape(short)


def queue_stop_button(entry: QueueEntry, lang: str) -> InlineKeyboardButton:
    plain = html.unescape(
        re.sub(r"<[^>]+>", "", entry.progress.label or entry.title or "")
    )
    plain = plain.split("\n")[0].strip()[:28] or "download"
    return button(
        i18n.t(lang, "queue_stop_button", title=plain),
        f"qs:{entry.token}",
        "danger",
    )


async def show_queue(message: Message, lang: str, user_id: int) -> None:
    """List the downloads running now and those waiting in line."""
    assert _slots is not None
    running, waiting = _slots.snapshot()
    is_owner = _owner_id is not None and user_id == _owner_id
    queue_positions = {id(entry): pos for pos, entry in enumerate(waiting, 1)}
    if not is_owner:
        running = [entry for entry in running if entry.owner == user_id]
        waiting = [entry for entry in waiting if entry.owner == user_id]
    if not running and not waiting:
        await message.reply(i18n.t(lang, "queue_empty"))
        return
    lines = [i18n.t(lang, "queue_title")]
    rows: list[list[InlineKeyboardButton]] = []
    used = len(lines[0])
    if running:
        header = i18n.t(lang, "queue_running_header", count=len(running))
        lines += ["", header]
        used += len(header) + 1
        for entry in running:
            name = queue_item_title(entry.progress, entry.title)
            shown = name
            if is_owner:
                shown += i18n.t(lang, "queue_owner", user_id=entry.owner)
            line = i18n.t(
                lang,
                "queue_running_line",
                title=shown,
                detail=queue_detail(entry.progress, lang),
            )
            if used + len(line) + 1 > 3500:
                break
            lines.append(line)
            rows.append([queue_stop_button(entry, lang)])
            used += len(line) + 1
    if waiting:
        header = i18n.t(lang, "queue_waiting_header", count=len(waiting))
        if used + len(header) + 1 <= 3500:
            lines += ["", header]
            used += len(header) + 1
            for entry in waiting:
                name = queue_item_title(entry.progress, entry.title)
                shown = name
                if is_owner:
                    shown += i18n.t(lang, "queue_owner", user_id=entry.owner)
                position = entry.progress.queue or queue_positions.get(id(entry), 0)
                line = i18n.t(
                    lang, "queue_waiting_line", position=position, title=shown
                )
                if used + len(line) + 1 > 3500:
                    break
                lines.append(line)
                rows.append([queue_stop_button(entry, lang)])
                used += len(line) + 1
    await message.reply(
        "\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )


def remember_failed(user_id: int, url: str) -> None:
    items = _failed_links.setdefault(user_id, [])
    if url in items:
        items.remove(url)
    items.append(url)
    while len(items) > 5:
        items.pop(0)


_today_done: dict[int, tuple[str, set[str]]] = {}


def today_key() -> str:
    return myanmar_now().strftime("%Y-%m-%d")


def mark_downloaded_today(user_id: int, url: str) -> None:
    """Remember a link delivered today so a batch can skip it."""
    day = today_key()
    entry = _today_done.get(user_id)
    if entry is None or entry[0] != day:
        entry = (day, set())
        _today_done[user_id] = entry
    entry[1].add(url)
    while len(_today_done) > 5000:
        _today_done.pop(next(iter(_today_done)), None)


def downloaded_today(user_id: int, url: str) -> bool:
    entry = _today_done.get(user_id)
    return bool(entry and entry[0] == today_key() and url in entry[1])


def record_download(user_id: int, url: str, title: str) -> None:
    """Note a link that finished downloading, for history and today's skips."""
    mark_downloaded_today(user_id, url)
    if _notes is not None:
        _notes.add_history(user_id, url, title)


def admin_panel_text(lang: str) -> str:
    assert _stats is not None
    counts = _stats.read()
    memory = memory_free()
    memory_text = f"{memory[0]:.0f} MB / {memory[1]:.0f} MB" if memory else "?"
    return i18n.t(
        lang,
        "admin_panel",
        downloads=counts.downloads,
        users=counts.users,
        failed=counts.failed_links,
        memory=memory_text,
    )


def yt_signin_problem(exc: Exception) -> bool:
    """YouTube sometimes asks a datacenter IP to confirm it is not a bot."""
    text = str(exc).lower()
    return "not a bot" in text or "sign in to confirm" in text


def probe_error_text(lang: str, exc: Exception) -> str:
    key = "probe_youtube_signin" if yt_signin_problem(exc) else "probe_failed"
    return i18n.t(lang, key)


def extract_urls(text: str) -> list[str]:
    """Every link in the message, in order and without duplicates."""
    source = text or ""
    found: list[tuple[int, str]] = [
        (match.start(), match.group(0)) for match in URL_RE.finditer(source)
    ]
    for pattern in (BARE_URL_RE, BARE_FILE_RE):
        found += [
            (match.start(), "https://" + match.group(0))
            for match in pattern.finditer(source)
        ]
    urls: list[str] = []
    for _pos, raw in sorted(found, key=lambda item: item[0]):
        url = rewrite_link(raw.rstrip(URL_TRAILING))
        if len(url) <= MAX_URL_LEN and url not in urls:
            urls.append(url)
    return urls


TELEGRAM_LINK_HOSTS = {"t.me", "telegram.me", "telegram.dog"}


def looks_like_download_link(text: str) -> bool:
    """Whether a typed message is a link to download, not a forward target."""
    return any(
        (urlparse(url).hostname or "").lower() not in TELEGRAM_LINK_HOSTS
        for url in extract_urls(text)
    )


def parse_telegram_post_link(url: str) -> tuple[str, int] | None:
    """A t.me post link as (chat id for the Bot API, message id), or None."""
    match = TG_POST_RE.match((url or "").strip())
    if not match:
        return None
    message_id = int(match.group("path").split("/")[-1])
    if match.group("private"):
        private = match.group("private")
        if private.startswith("-"):
            return private, message_id
        return f"-100{private}", message_id
    name = match.group("public")
    if name.lower() in TG_RESERVED_NAMES:
        return None
    return f"@{name}", message_id


def progress_text(progress: Progress, lang: str) -> str:
    prefix = f"{progress.label}\n" if progress.label else ""
    if progress.attempt >= 2:
        prefix += (
            i18n.t(
                lang,
                "retrying",
                attempt=progress.attempt,
                total=progress.max_attempts,
            )
            + "\n"
        )
    if progress.queue > 0:
        return prefix + i18n.t(lang, "queue_waiting", position=progress.queue)
    if progress.stage == "downloading":
        lines = [i18n.t(lang, "progress_downloading")]
        percent = progress.percent
        if percent is not None:
            filled = int(percent // 10)
            lines.append(f"{percent:.0f}% {'█' * filled}{'░' * (10 - filled)}")
        parts = [f"{human_bytes(progress.downloaded)} / {human_bytes(progress.total)}"]
        if progress.speed:
            parts.append(f"{human_bytes(progress.speed)}/s")
        if progress.eta:
            parts.append(i18n.t(lang, "eta_left", eta=progress.eta))
        lines.append(" • ".join(parts))
        return prefix + "\n".join(lines)
    if progress.stage == "converting":
        return prefix + i18n.t(lang, "progress_converting")
    if progress.stage == "uploading":
        return prefix + i18n.t(lang, "progress_uploading")
    return prefix + i18n.t(lang, "status_checking")


async def pump_progress(
    bot: Bot,
    chat_id: int,
    message_id: int,
    progress: Progress,
    lang: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Keep the status message alive; edit at most every 3 seconds."""
    last = ""
    while True:
        text = progress_text(progress, lang)
        if text != last:
            last = text
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=text,
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=reply_markup,
                )
        await asyncio.sleep(3)


async def keep_uploading(bot: Bot, chat_id: int) -> None:
    """Tell Telegram the chat is busy while the download runs."""
    while True:
        with contextlib.suppress(TelegramAPIError):
            await bot.send_chat_action(chat_id, "upload_video")
        await asyncio.sleep(4)


class QueueEntry:
    """One download holding or waiting for a slot."""

    __slots__ = (
        "token",
        "owner",
        "title",
        "progress",
        "cancel",
        "ticket",
        "started",
        "stopped",
        "priority",
    )

    def __init__(
        self,
        owner: int,
        title: str,
        progress: Progress,
        cancel: threading.Event | None,
        priority: bool = False,
    ) -> None:
        self.token = secrets.token_hex(4)
        self.owner = owner
        self.title = title
        self.progress = progress
        self.cancel = cancel
        self.ticket: asyncio.Future[None] | None = None
        self.started = False
        self.stopped = False
        self.priority = priority


SLOT_RESERVE_MB = 150.0
SLOT_MEMORY_WAIT_SECONDS = 60.0
DOWNLOAD_MEMORY_RESERVE_MB = 250.0
DOWNLOAD_MEMORY_PER_JOB_MB = 300.0
MAX_AUTO_CONCURRENT = 6


def effective_download_limit() -> int:
    """Bound simultaneous downloads by container RAM when not configured."""
    if _slots is not None and _slots.limit > 0:
        return _slots.limit
    memory = memory_free()
    if memory is None:
        return 1
    free_mb, total_mb = memory
    usable_mb = max(0.0, min(free_mb, total_mb - DOWNLOAD_MEMORY_RESERVE_MB))
    return max(1, min(MAX_AUTO_CONCURRENT, int(usable_mb // DOWNLOAD_MEMORY_PER_JOB_MB)))


async def send_with_flood_wait(call, *args, **kwargs):
    """Call a Telegram send method, waiting out a flood limit if it asks."""
    for _ in range(5):
        try:
            return await call(*args, **kwargs)
        except TelegramRetryAfter as exc:
            wait = min(max(float(exc.retry_after), 1.0), 90.0)
            log.info("flood wait %ss before sending again", wait)
            await asyncio.sleep(wait)
    return await call(*args, **kwargs)


async def send_audio_or_file(
    bot: Bot,
    chat_id: int,
    file,
    caption: str,
    title: str = "",
    request_timeout: float | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    """Send audio as a music file; send it as a document if Telegram refuses it."""
    common: dict = {"caption": caption}
    if request_timeout is not None:
        common["request_timeout"] = request_timeout
    if reply_markup is not None:
        common["reply_markup"] = reply_markup
    audio_args = dict(common)
    if title:
        audio_args["title"] = title
    try:
        return await send_with_flood_wait(bot.send_audio, chat_id, file, **audio_args)
    except TelegramAPIError:
        log.info("Telegram refused audio %r; sending it as a document", title or "file")
        return await send_with_flood_wait(bot.send_document, chat_id, file, **common)


async def _wait_for_memory(cancel: threading.Event | None) -> None:
    """Pause a starting download while the server is nearly out of free RAM."""
    deadline = asyncio.get_running_loop().time() + SLOT_MEMORY_WAIT_SECONDS
    while True:
        memory = memory_free()
        if memory is None or memory[0] >= SLOT_RESERVE_MB:
            return
        if cancel is not None and cancel.is_set():
            return
        if asyncio.get_running_loop().time() >= deadline:
            return
        await asyncio.sleep(1.0)


class DownloadSlots:
    """Limits concurrent downloads and numbers those waiting in line."""

    def __init__(self, size: int) -> None:
        self.limit = size if size > 0 else effective_download_limit()
        self._free = self.limit
        self._waiters: list[asyncio.Future[None]] = []
        self._waiting: dict[int, QueueEntry] = {}
        self._running: dict[int, QueueEntry] = {}

    def snapshot(self) -> tuple[list[QueueEntry], list[QueueEntry]]:
        """Downloads holding a slot, then those still waiting in line."""
        waiting = [
            self._waiting[id(ticket)]
            for ticket in list(self._waiters)
            if not ticket.done()
            and id(ticket) in self._waiting
            and not self._waiting[id(ticket)].stopped
        ]
        return list(self._running.values()), waiting

    def find(self, token: str) -> QueueEntry | None:
        for entry in list(self._running.values()) + list(self._waiting.values()):
            if entry.token == token:
                return entry
        return None

    def stop(self, token: str) -> QueueEntry | None:
        """Mark an entry stopped and tell its download to stop."""
        entry = self.find(token)
        if entry is None:
            return None
        entry.stopped = True
        if entry.cancel is not None:
            entry.cancel.set()
        return entry

    def _renumber(self) -> None:
        """Keep every waiting download's shown queue position current."""
        for index, ticket in enumerate(self._waiters, 1):
            entry = self._waiting.get(id(ticket))
            if entry is not None and not entry.stopped:
                entry.progress.queue = index

    def _release(self) -> None:
        if self.limit == 0:
            return
        while self._waiters:
            waiter = self._waiters.pop(0)
            if not waiter.done():
                self._renumber()
                waiter.set_result(None)
                return
        self._free += 1

    @contextlib.asynccontextmanager
    async def hold(
        self,
        progress: Progress,
        owner: int = 0,
        title: str = "",
        cancel: threading.Event | None = None,
        priority: bool = False,
    ):
        entry = QueueEntry(owner, title, progress, cancel, priority)
        unlimited = self.limit == 0
        if not unlimited and self._free > 0:
            self._free -= 1
        elif not unlimited:
            ticket: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            entry.ticket = ticket
            if entry.priority:
                pos = 0
                for index, queued in enumerate(self._waiters):
                    queued_entry = self._waiting.get(id(queued))
                    if queued_entry is not None and queued_entry.priority:
                        pos = index + 1
                self._waiters.insert(pos, ticket)
            else:
                self._waiters.append(ticket)
            self._waiting[id(ticket)] = entry
            self._renumber()
            try:
                while True:
                    progress.queue = self._waiters.index(ticket) + 1
                    try:
                        await asyncio.wait_for(asyncio.shield(ticket), 1.0)
                        break
                    except asyncio.TimeoutError:
                        if entry.stopped or (cancel is not None and cancel.is_set()):
                            raise Stopped("stopped by queue")
                        if ticket.done():
                            break
                if entry.stopped or (cancel is not None and cancel.is_set()):
                    raise Stopped("stopped by queue")
            except BaseException:
                with contextlib.suppress(ValueError):
                    self._waiters.remove(ticket)
                self._waiting.pop(id(ticket), None)
                self._renumber()
                if ticket.done() and not ticket.cancelled():
                    self._release()
                progress.queue = 0
                raise
            with contextlib.suppress(ValueError):
                self._waiters.remove(ticket)
            self._waiting.pop(id(ticket), None)
            self._renumber()
            progress.queue = 0
        entry.started = True
        self._running[id(progress)] = entry
        try:
            if not unlimited:
                await _wait_for_memory(cancel)
            yield
        finally:
            self._running.pop(id(progress), None)
            self._release()


async def stop_task(task: asyncio.Task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await task


async def start_progress(bot: Bot, status: Message, text: str) -> int:
    """Turn the choice message into an editable progress message; returns its id.

    A photo message has no text to edit, so it is replaced by a new text one.
    """
    if status.text is not None:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(text, reply_markup=None)
        return status.message_id

    sent = await send_with_flood_wait(bot.send_message, status.chat.id, text)
    with contextlib.suppress(TelegramAPIError):
        await status.delete()
    return sent.message_id


async def replace_with_text(bot: Bot, message: Message, text: str) -> None:
    """Show a short notice instead of the choice message (text or photo)."""
    if message.text is not None:
        with contextlib.suppress(TelegramAPIError):
            await message.edit_text(text, reply_markup=None)
        return
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(bot.send_message, message.chat.id, text)
        await message.delete()


def media_from(message: Message) -> tuple[str, int | None, str, str] | None:
    """(file_id, file_size, file_name, kind) of the media in a message, if any."""
    if message.video is not None:
        return (
            message.video.file_id,
            message.video.file_size,
            message.video.file_name or "",
            "video",
        )
    if message.animation is not None:
        return (
            message.animation.file_id,
            message.animation.file_size,
            message.animation.file_name or "",
            "animation",
        )
    if message.video_note is not None:
        return (
            message.video_note.file_id,
            message.video_note.file_size,
            "",
            "video_note",
        )
    if message.audio is not None:
        name = message.audio.file_name or (
            f"{message.audio.title}.mp3" if message.audio.title else ""
        )
        return message.audio.file_id, message.audio.file_size, name, "audio"
    if message.voice is not None:
        return message.voice.file_id, message.voice.file_size, "", "voice"
    if message.document is not None:
        return (
            message.document.file_id,
            message.document.file_size,
            message.document.file_name or "",
            "document",
        )
    if message.photo:
        return message.photo[-1].file_id, message.photo[-1].file_size, "", "photo"
    return None


MEDIA_SUFFIX = {
    "video": ".mp4",
    "animation": ".mp4",
    "video_note": ".mp4",
    "audio": ".mp3",
    "voice": ".ogg",
    "photo": ".jpg",
}


def media_filename(file_name: str, kind: str) -> str:
    """A safe file name with the right suffix for a Telegram media file."""
    name = Path(file_name).name if file_name else ""
    suffix = Path(name).suffix or MEDIA_SUFFIX.get(kind, ".bin")
    stem = Path(name).stem if name else ""
    safe = re.sub(r"[^\w.\- ]+", "_", stem).strip() or f"{kind}-{secrets.token_hex(3)}"
    return f"{safe[:80]}{suffix}"


async def save_cookies(bot: Bot, request: Message, source: Message, lang: str) -> None:
    """Store the cookies.txt document sent (or replied to) by the owner."""
    document = source.document
    if document is None:
        await request.reply(i18n.t(lang, "cookies_usage"))
        return
    workdir = Path(tempfile.mkdtemp(prefix="tgcookie-"))
    try:
        target = workdir / "cookies.txt"
        await bot.download(document.file_id, destination=str(target), timeout=120)
        content = target.read_text(encoding="utf-8", errors="replace")
        if not content.strip():
            await request.reply(i18n.t(lang, "cookies_empty"))
            return
        _cookies_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = _cookies_path.with_suffix(_cookies_path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(_cookies_path)
    except (TelegramAPIError, OSError):
        log.exception("saving cookies failed")
        await request.reply(i18n.t(lang, "cookies_error"))
        return
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    if _downloader is not None:
        _downloader.set_cookies_file(str(_cookies_path))
    if _gallery is not None:
        _gallery.set_cookies_file(str(_cookies_path))
    await request.reply(i18n.t(lang, "cookies_saved"))


async def delete_cookies(request: Message, lang: str) -> None:
    if not _cookies_path.exists():
        await request.reply(i18n.t(lang, "cookies_none"))
        return
    with contextlib.suppress(OSError):
        _cookies_path.unlink()
    if _downloader is not None:
        _downloader.set_cookies_file(None)
    if _gallery is not None:
        _gallery.set_cookies_file(None)
    await request.reply(i18n.t(lang, "cookies_deleted"))


def schedule_auto_delete(bot: Bot, chat_id: int, message_id: int, lang: str) -> None:
    """Delete a delivered file after the owner's delay, if one is set."""
    minutes = _autodelete_minutes
    if minutes <= 0:
        return
    asyncio.create_task(_auto_delete(bot, chat_id, message_id, lang, minutes))


async def _auto_delete(
    bot: Bot, chat_id: int, message_id: int, lang: str, minutes: int
) -> None:
    await asyncio.sleep(minutes * 60)
    try:
        await bot.delete_message(chat_id, message_id)
    except TelegramAPIError:
        log.info("could not auto-delete message %s in chat %s", message_id, chat_id)
        return
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(
            bot.send_message, chat_id, i18n.t(lang, "autodelete_notice")
        )


async def start_media_announce(bot: Bot, request: Message, lang: str) -> None:
    """Broadcast a photo or video sent by the owner to every known user."""
    user_ids = _stats.user_ids() if _stats is not None else []
    if not user_ids:
        await request.reply(i18n.t(lang, "announce_no_users"))
        return
    if request.photo:
        kind, file_id = "photo", request.photo[-1].file_id
    elif request.video:
        kind, file_id = "video", request.video.file_id
    else:
        await request.reply(i18n.t(lang, "announce_media_usage"))
        return
    caption = (request.caption or "").strip()
    text = re.sub(r"^\s*\S+", "", caption, count=1).strip()
    status = await request.reply(
        i18n.t(lang, "announce_progress", done=0, total=len(user_ids))
    )
    asyncio.create_task(
        _announce_media_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_ids=user_ids,
            kind=kind,
            file_id=file_id,
            caption=text,
            lang=lang,
        )
    )


async def start_announce(bot: Bot, request: Message, text: str, lang: str) -> None:
    """Broadcast the owner's text to everyone who has used the bot."""
    user_ids = _stats.user_ids() if _stats is not None else []
    if not user_ids:
        await request.reply(i18n.t(lang, "announce_no_users"))
        return
    status = await request.reply(
        i18n.t(lang, "announce_progress", done=0, total=len(user_ids))
    )
    asyncio.create_task(
        _announce_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_ids=user_ids,
            text=text,
            lang=lang,
        )
    )


async def start_media_save(
    bot: Bot, request: Message, source: Message, lang: str, user_id: int
) -> None:
    """Save the media of source (a Telegram video, file or audio) and send it back."""
    found = media_from(source)
    if found is None:
        await request.reply(i18n.t(lang, "media_usage"))
        return
    if _maintenance:
        await request.reply(i18n.t(lang, "maintenance_text"))
        return
    if _bans is not None and _bans.is_banned(user_id):
        await request.reply(i18n.t(lang, "banned_text"))
        return
    blocked = platform_block_message(user_id, lang, "telegram")
    if blocked:
        await request.reply(blocked)
        return
    blocked = quota_exhausted(user_id, lang)
    if blocked:
        await request.reply(blocked)
        return
    file_id, file_size, file_name, kind = found
    if file_size and file_size > _media_download_limit:
        await request.reply(
            i18n.t(lang, "media_too_big", limit=human_bytes(_media_download_limit))
        )
        return
    status = await request.reply(
        i18n.t(lang, "media_downloading"), reply_markup=stop_keyboard(lang)
    )
    asyncio.create_task(
        _media_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=user_id,
            lang=lang,
            file_id=file_id,
            file_name=file_name,
            kind=kind,
        )
    )


def is_link_file(file_name: str) -> bool:
    """A plain text file that may hold a list of links."""
    return Path(file_name).suffix.lower() == ".txt"


async def start_link_file(bot: Bot, message: Message, lang: str) -> None:
    """Read the links in a .txt document and download them one by one."""
    assert _downloader is not None
    document = message.document
    if document is None or message.from_user is None:
        return
    user_id = message.from_user.id
    if _maintenance:
        await message.reply(i18n.t(lang, "maintenance_text"))
        return
    if _bans is not None and _bans.is_banned(user_id):
        await message.reply(i18n.t(lang, "banned_text"))
        return
    status = await message.reply(i18n.t(lang, "link_file_reading"))
    workdir = Path(tempfile.mkdtemp(prefix="tgtxt-"))
    try:
        target = workdir / "links.txt"
        await bot.download(document.file_id, destination=str(target), timeout=120)
        content = target.read_text(encoding="utf-8", errors="replace")
    except (TelegramAPIError, OSError):
        log.exception("reading link file failed")
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "link_file_error"))
        return
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    urls = extract_urls(content)
    if not urls:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "link_file_empty"))
        return
    blocked = urls_blocked_message(user_id, lang, urls)
    if blocked:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked)
        return
    blocked = quota_exhausted(user_id, lang)
    if blocked:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked)
        return
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            progress_text(
                Progress(label=i18n.t(lang, "progress_label_initial", total=len(urls))),
                lang,
            ),
            reply_markup=stop_keyboard(lang),
        )
    asyncio.create_task(
        _queue_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=user_id,
            lang=lang,
            urls=urls,
        )
    )


# -------------------------------------------------------------------- handlers

LOGIN_STATE_TTL = 30 * 60
LOGIN_ERROR_KEYS = {
    "phone": "tglogin_error_phone",
    "code": "tglogin_error_code",
    "password": "tglogin_error_password",
    "flood": "tglogin_error_flood",
    "expired": "tglogin_error_expired",
    "login": "tglogin_error_login",
}
ACCOUNT_ERROR_KEYS = {
    "no_media": "tg_account_no_media",
    "not_found": "tg_account_not_found",
    "no_access": "tg_account_no_access",
    "login_again": "tg_account_login_again",
    "flood": "tg_account_flood",
    "download": "tg_account_download_failed",
    "dialogs": "tgchats_failed",
}


def login_error_text(lang: str, exc: AccountError) -> str:
    return i18n.t(lang, LOGIN_ERROR_KEYS.get(exc.reason, "tglogin_error_login"))


def account_error_text(lang: str, exc: AccountError) -> str:
    key = ACCOUNT_ERROR_KEYS.get(exc.reason)
    if key is None:
        key = LOGIN_ERROR_KEYS.get(exc.reason, "tg_account_download_failed")
    return i18n.t(lang, key)


async def hide_message(message: Message) -> None:
    """Remove a message that held a code or password once it has been read."""
    with contextlib.suppress(TelegramAPIError):
        await message.delete()


def login_state_stale(state: dict[str, str]) -> bool:
    """Whether an unfinished /tglogin flow has waited too long."""
    try:
        started = float(state.get("at", ""))
    except (TypeError, ValueError):
        return True
    return time.time() - started > LOGIN_STATE_TTL


async def start_login(message: Message, lang: str) -> None:
    user_id = message.from_user.id
    state: dict[str, str] = {"step": "api_id", "at": str(time.time())}
    if _tg_api_id is not None and _tg_api_hash:
        state["api_id"] = str(_tg_api_id)
        state["api_hash"] = _tg_api_hash
        state["step"] = "phone"
    _login_state[user_id] = state
    await message.reply(i18n.t(lang, f"tglogin_ask_{state['step']}"))


async def logout_account(message: Message, lang: str) -> None:
    user_id = message.from_user.id
    account = _accounts.get(user_id) if _accounts is not None else None
    if account is None or _accounts is None:
        await message.reply(i18n.t(lang, "tglogout_none"))
        return
    _accounts.remove(user_id)
    with contextlib.suppress(Exception):
        await telegram_user.revoke(account)
    await message.reply(i18n.t(lang, "tglogout_done"))


async def continue_login(message: Message, text: str, lang: str) -> None:
    """One step of the /tglogin conversation."""
    user_id = message.from_user.id
    state = _login_state.get(user_id)
    if state is None:
        return
    step = state.get("step", "api_id")
    value = text.strip()

    if step == "api_id":
        if not value.isdigit():
            await message.reply(i18n.t(lang, "tglogin_bad_api_id"))
            return
        state["api_id"] = value
        state["step"] = "api_hash"
        await message.reply(i18n.t(lang, "tglogin_ask_api_hash"))
        return

    if step == "api_hash":
        if len(value) < 16 or not re.fullmatch(r"[0-9a-fA-F]+", value):
            await message.reply(i18n.t(lang, "tglogin_bad_api_hash"))
            return
        state["api_hash"] = value
        state["step"] = "phone"
        await hide_message(message)
        await message.reply(i18n.t(lang, "tglogin_ask_phone"))
        return

    if step == "phone":
        phone = re.sub(r"[^\d+]", "", value)
        if not phone.startswith("+") or len(phone) < 8:
            await message.reply(i18n.t(lang, "tglogin_bad_phone"))
            return
        try:
            await telegram_user.request_code(
                user_id, int(state["api_id"]), state["api_hash"], phone
            )
        except AccountError as exc:
            await message.reply(i18n.t(lang, "tglogin_bad_phone"))
            log.info("login code request failed: %s", exc)
            return
        state["phone"] = phone
        state["step"] = "code"
        await message.reply(i18n.t(lang, "tglogin_ask_code"))
        await hide_message(message)
        return

    if step == "code":
        code = re.sub(r"\D", "", value)
        if not code:
            await message.reply(i18n.t(lang, "tglogin_ask_code"))
            await hide_message(message)
            return
        try:
            account = await telegram_user.submit_code(user_id, code)
        except PasswordNeeded:
            state["step"] = "password"
            await message.reply(i18n.t(lang, "tglogin_ask_password"))
            await hide_message(message)
            return
        except AccountError as exc:
            await message.reply(login_error_text(lang, exc))
            await hide_message(message)
            return
        _login_state.pop(user_id, None)
        if _accounts is not None:
            _accounts.save(user_id, account)
        await hide_message(message)
        await message.answer(i18n.t(lang, "tglogin_done"))
        return

    if step == "password":
        if not value:
            await message.reply(i18n.t(lang, "tglogin_ask_password"))
            return
        try:
            account = await telegram_user.submit_password(user_id, value)
        except AccountError as exc:
            await message.reply(login_error_text(lang, exc))
            await hide_message(message)
            return
        _login_state.pop(user_id, None)
        if _accounts is not None:
            _accounts.save(user_id, account)
        await hide_message(message)
        await message.answer(i18n.t(lang, "tglogin_done"))


async def _send_account_post(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    post: telegram_user.Post,
    workdir: Path,
    progress: Progress,
    cancel: threading.Event,
) -> int:
    """Send a file the linked account downloaded; split videos that are too big."""
    title = post.title or post.path.name
    safe_title = html.escape(title[:120])
    caption = f"<b>{safe_title}</b>"
    forward_key = new_forward_token()
    file_markup = delivery_keyboard(
        url, lang, options=False, forward_key=forward_key
    )

    if post.size > _upload_limit:
        if post.kind not in ("video", "video_note", "animation"):
            progress.stage = "converting"
            parts = await asyncio.to_thread(
                split_file, post.path, workdir, split_part_bytes(), cancel
            )
            await _send_split_documents(
                bot, chat_id, lang, parts, post.path.name, progress, cancel
            )
            return len(parts)
        part_bytes = min(SPLIT_PART_BYTES, max(1024 * 1024, _upload_limit // 2))
        progress.stage = "converting"
        parts = await asyncio.to_thread(
            split_video, post.path, workdir, part_bytes, cancel
        )
        total = len(parts)
        for index, part in enumerate(parts, 1):
            if cancel.is_set():
                raise telegram_user.Cancelled()
            progress.label = i18n.t(lang, "part_progress", index=index, total=total)
            progress.stage = "uploading"
            size = part.stat().st_size
            part_caption = (
                f"<b>{html.escape(title[:100])}</b>\n"
                + i18n.t(lang, "part_caption", index=index, total=total)
            )
            part_key = new_forward_token()
            sent = await send_with_flood_wait(
                bot.send_video,
                chat_id,
                FSInputFile(part, filename=part.name),
                caption=part_caption,
                supports_streaming=True,
                request_timeout=upload_timeout(size),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[forward_button(part_key, lang)]]
                ),
            )
            register_forward(part_key, sent, part_caption)
            schedule_auto_delete(bot, chat_id, sent.message_id, lang)
        return total

    file = FSInputFile(post.path, filename=post.path.name)
    timeout = upload_timeout(post.size)
    if post.kind in ("video", "video_note", "animation"):
        sent = await send_with_flood_wait(
            bot.send_video,
            chat_id,
            file,
            caption=caption,
            supports_streaming=True,
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    elif post.kind == "photo":
        sent = await send_with_flood_wait(
            bot.send_photo,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    elif post.kind in ("audio", "voice"):
        sent = await send_audio_or_file(
            bot,
            chat_id,
            file,
            caption,
            title=post.path.stem[:64],
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    else:
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    register_forward(forward_key, sent, caption)
    schedule_auto_delete(bot, chat_id, sent.message_id, lang)
    return 1


async def _session_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    url: str,
    chat_ref: str | int,
    message_id: int,
    account: Account,
) -> None:
    """Download a post (or its whole album) with the user's account and send it."""
    assert _slots is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    workdir = Path(tempfile.mkdtemp(prefix="tgacct-"))
    pumper = asyncio.create_task(
        pump_progress(bot, chat_id, status_id, progress, lang, stop_keyboard(lang))
    )
    typer = asyncio.create_task(keep_uploading(bot, chat_id))
    final_text = ""
    total_files = 1
    total_bytes = 0
    sent_files = 0
    split_parts = 0

    try:
        async with _slots.hold(
            progress, user_id, url, cancel, priority=queue_priority(user_id)
        ):
            ids = await telegram_user.resolve_post(account, chat_ref, message_id)
            total_files = len(ids)
            for index, mid in enumerate(ids, 1):
                if cancel.is_set():
                    raise telegram_user.Cancelled()
                if total_files > 1:
                    progress.label = i18n.t(
                        lang, "album_progress", index=index, total=total_files
                    )
                blocked = quota_exhausted(user_id, lang)
                if blocked:
                    final_text = blocked
                    break
                post = await telegram_user.download_post(
                    account, chat_ref, mid, workdir, progress, cancel
                )
                if cancel.is_set():
                    raise telegram_user.Cancelled()
                progress.stage = "uploading"
                progress.downloaded = post.size
                progress.total = post.size
                parts = await _send_account_post(
                    bot, chat_id, lang, url, post, workdir, progress, cancel
                )
                if _quota is not None:
                    _quota.add(user_id, post.size)
                if _stats is not None:
                    _stats.add_download()
                count_platform_download("telegram")
                count_daily_download()
                record_download(user_id, url, post.title)
                await notify_low_quota(bot, chat_id, user_id, lang)
                total_bytes += post.size
                sent_files += 1
                split_parts = max(split_parts, parts)
                with contextlib.suppress(OSError):
                    post.path.unlink(missing_ok=True)

        if not final_text:
            if total_files > 1:
                final_text = i18n.t(
                    lang,
                    "album_done",
                    count=sent_files,
                    size=human_bytes(total_bytes),
                )
            elif split_parts > 1:
                final_text = i18n.t(
                    lang,
                    "done_split",
                    size=human_bytes(total_bytes),
                    parts=split_parts,
                )
            else:
                final_text = i18n.t(lang, "done", size=human_bytes(total_bytes))
    except (telegram_user.Cancelled, Stopped):
        final_text = i18n.t(lang, "stopped_text")
    except TooLarge as exc:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        final_text = i18n.t(
            lang,
            "too_large",
            best=human_bytes(exc.best_bytes),
            limit=human_bytes(exc.limit_bytes),
        )
    except AccountError as exc:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        log.info("account download failed for %s: %s", url, exc)
        final_text = account_error_text(lang, exc)
    except Exception:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        log.exception("account download error for %s", url)
        final_text = i18n.t(lang, "error_generic")
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        await stop_task(typer)
        shutil.rmtree(workdir, ignore_errors=True)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=final_text, chat_id=chat_id, message_id=status_id
                )


async def _reupload_copy(bot: Bot, chat_id: int, copied: Message) -> Message:
    """Send a copied post again as a fresh upload so it can be forwarded."""
    workdir = Path(tempfile.mkdtemp(prefix="tgcopy-"))
    try:
        caption = html.escape((copied.caption or copied.text or "")[:1000])
        if copied.audio is not None:
            name = media_filename(copied.audio.file_name or "audio.mp3", "audio")
            target = workdir / name
            await bot.download(
                copied.audio.file_id, destination=str(target), timeout=7200
            )
            return await send_audio_or_file(
                bot,
                chat_id,
                FSInputFile(target, filename=name),
                caption,
            )
        if copied.video is not None or copied.animation is not None:
            media = copied.video or copied.animation
            name = media_filename(media.file_name or "video.mp4", "video")
            target = workdir / name
            await bot.download(media.file_id, destination=str(target), timeout=7200)
            return await send_with_flood_wait(
                bot.send_video,
                chat_id,
                FSInputFile(target, filename=name),
                caption=caption,
                supports_streaming=True,
            )
        if copied.document is not None:
            document = copied.document
            name = (
                media_filename(document.file_name, "document")
                if document.file_name
                else "file"
            )
            target = workdir / name
            await bot.download(document.file_id, destination=str(target), timeout=7200)
            return await send_with_flood_wait(
                bot.send_document,
                chat_id,
                FSInputFile(target, filename=name),
                caption=caption,
            )
        if copied.photo:
            target = workdir / "photo.jpg"
            await bot.download(
                copied.photo[-1].file_id, destination=str(target), timeout=600
            )
            return await send_with_flood_wait(
                bot.send_photo,
                chat_id,
                FSInputFile(target, filename="photo.jpg"),
                caption=caption,
            )
        return copied
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def copied_media_size(message: Message) -> int:
    """The bytes of a copied Telegram post's media, for quota accounting."""
    for name in (
        "document",
        "video",
        "audio",
        "animation",
        "voice",
        "video_note",
        "sticker",
    ):
        media = getattr(message, name, None)
        size = getattr(media, "file_size", None)
        if isinstance(size, int) and size > 0:
            return size
    photo = getattr(message, "photo", None)
    if photo:
        size = getattr(photo[-1], "file_size", None)
        if isinstance(size, int) and size > 0:
            return size
    return 0


def copied_post_title(message: Message, url: str) -> str:
    """A short title for /history from a copied post's caption or text."""
    raw = (message.caption or message.text or "").strip()
    first = re.sub(r"\s+", " ", raw.splitlines()[0]).strip() if raw else ""
    return (first or url)[:120]


async def _copy_posts_task(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    urls: list[str],
    posts: list[tuple[str, int]],
) -> None:
    """Copy Telegram posts with the Bot API when the bot itself can read them."""
    sent = 0
    error_text = ""
    for url, (source, message_id) in zip(urls, posts):
        blocked = quota_exhausted(user_id, lang)
        if blocked:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=blocked, chat_id=chat_id, message_id=status_id
                )
            return
        try:
            copied = await bot.copy_message(
                chat_id=chat_id,
                from_chat_id=source,
                message_id=message_id,
            )
        except TelegramAPIError as exc:
            log.info("copy %s from %s/%s failed: %s", url, source, message_id, exc)
            error_text = str(exc)
            remember_failed(user_id, url)
            if _stats is not None:
                _stats.add_failed_link()
            continue
        if copied.has_protected_content:
            try:
                fresh = await _reupload_copy(bot, chat_id, copied)
            except Exception:
                log.exception("re-upload of protected post failed: %s", url)
            else:
                if fresh is not copied:
                    with contextlib.suppress(TelegramAPIError):
                        await bot.delete_message(chat_id, copied.message_id)
                    copied = fresh
        sent += 1
        schedule_auto_delete(bot, chat_id, copied.message_id, lang)
        if _quota is not None:
            _quota.add(user_id, copied_media_size(copied))
        if _stats is not None:
            _stats.add_download()
        count_platform_download(url_platform(url))
        count_daily_download()
        record_download(user_id, url, copied_post_title(copied, url))
        await notify_low_quota(bot, chat_id, user_id, lang)
    if sent:
        with contextlib.suppress(TelegramAPIError):
            await bot.edit_message_text(
                text=i18n.t(lang, "tg_post_sent"), chat_id=chat_id, message_id=status_id
            )
        return
    if error_text:
        log.info("no Telegram post could be copied: %s", error_text)
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text=i18n.t(lang, "tg_post_failed"),
            chat_id=chat_id,
            message_id=status_id,
            disable_web_page_preview=True,
        )


async def _start_telegram_posts(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    urls: list[str],
    posts: list[tuple[str, int]],
) -> None:
    """Download the requested Telegram posts with the linked account, else copy them."""
    account = _accounts.get(user_id) if _accounts is not None else None
    if account is None:
        await _copy_posts_task(bot, chat_id, status_id, user_id, lang, urls, posts)
        return
    for url, (source, message_id) in zip(urls, posts):
        blocked = quota_exhausted(user_id, lang)
        if blocked:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=blocked,
                    chat_id=chat_id,
                    message_id=status_id,
                    reply_markup=None,
                )
            return
        chat_ref: str | int = (
            int(source) if re.fullmatch(r"-\d+", source) else source.lstrip("@")
        )
        await _session_flow(
            bot=bot,
            chat_id=chat_id,
            status_id=status_id,
            user_id=user_id,
            lang=lang,
            url=url,
            chat_ref=chat_ref,
            message_id=message_id,
            account=account,
        )


async def handle_telegram_posts(
    bot: Bot,
    message: Message,
    lang: str,
    urls: list[str],
    posts: list[tuple[str, int]],
) -> None:
    """Download or copy Telegram posts the requester is allowed to read."""
    blocked = platform_block_message(message.from_user.id, lang, "telegram")
    if blocked:
        await message.reply(blocked)
        return
    status = await message.reply(i18n.t(lang, "status_checking"))
    await _start_telegram_posts(
        bot=bot,
        chat_id=status.chat.id,
        status_id=status.message_id,
        user_id=message.from_user.id,
        lang=lang,
        urls=urls,
        posts=posts,
    )


GALLERY_PHOTO_EXT = {".jpg", ".jpeg", ".png"}
GALLERY_VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".ts", ".3gp"}
GALLERY_AUDIO_EXT = {".mp3", ".m4a", ".ogg", ".opus", ".wav", ".flac", ".aac"}
GALLERY_PHOTO_LIMIT = 9 * 1024 * 1024
TGCHATS_PAGE = 10
# Post and picture sites gallery-dl reads better than yt-dlp.
GALLERY_FIRST_DOMAINS = (
    "pinterest.com",
    "pin.it",
    "threads.net",
    "threads.com",
    "bsky.app",
    "tumblr.com",
    "pixiv.net",
    "deviantart.com",
    "flickr.com",
    "imgur.com",
    "artstation.com",
    "danbooru.donmai.us",
    "gelbooru.com",
)


def prefers_gallery(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(
        host == domain or host.endswith("." + domain)
        for domain in GALLERY_FIRST_DOMAINS
    )


async def gallery_can_read(url: str) -> bool:
    """Whether gallery-dl can read this link's media."""
    if _gallery is None or not _gallery.available:
        return False
    try:
        await asyncio.to_thread(_gallery.probe, url)
    except gallery.GalleryError as exc:
        log.info("gallery-dl probe failed for %s: %s", url, exc)
    except Exception:
        log.exception("gallery-dl probe error for %s", url)
    else:
        return True
    return False


async def _send_gallery_file(
    bot: Bot,
    chat_id: int,
    lang: str,
    title: str,
    index: int,
    total: int,
    path: Path,
    workdir: Path,
    progress: Progress,
    cancel: threading.Event,
) -> None:
    """Send one file downloaded by gallery-dl, as the kind of media it is."""
    size = path.stat().st_size
    caption = (
        f"<b>{html.escape(title[:100])}</b>\n"
        + i18n.t(lang, "gallery_caption", index=index, total=total)
    )
    suffix = path.suffix.lower()

    if size > _upload_limit:
        if suffix not in GALLERY_VIDEO_EXT:
            progress.stage = "converting"
            parts = await asyncio.to_thread(
                split_file, path, workdir, split_part_bytes(), cancel
            )
            await _send_split_documents(
                bot, chat_id, lang, parts, path.name, progress, cancel
            )
            return
        part_bytes = min(SPLIT_PART_BYTES, max(1024 * 1024, _upload_limit // 2))
        progress.stage = "converting"
        parts = await asyncio.to_thread(split_video, path, workdir, part_bytes, cancel)
        total_parts = len(parts)
        for number, part in enumerate(parts, 1):
            if cancel.is_set():
                raise Stopped("stopped by user")
            part_size = part.stat().st_size
            part_caption = (
                f"<b>{html.escape(title[:100])}</b>\n"
                + i18n.t(lang, "part_caption", index=number, total=total_parts)
            )
            part_key = new_forward_token()
            sent = await send_with_flood_wait(
                bot.send_video,
                chat_id,
                FSInputFile(part, filename=part.name),
                caption=part_caption,
                supports_streaming=True,
                request_timeout=upload_timeout(part_size),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[forward_button(part_key, lang)]]
                ),
            )
            register_forward(part_key, sent, part_caption)
            schedule_auto_delete(bot, chat_id, sent.message_id, lang)
        for part in parts:
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)
        return

    file = FSInputFile(path, filename=path.name)
    timeout = upload_timeout(size)
    forward_key = new_forward_token()
    forward_markup = InlineKeyboardMarkup(
        inline_keyboard=[[forward_button(forward_key, lang)]]
    )
    if suffix in GALLERY_VIDEO_EXT:
        sent = await send_with_flood_wait(
            bot.send_video,
            chat_id,
            file,
            caption=caption,
            supports_streaming=True,
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    elif suffix in GALLERY_PHOTO_EXT and size <= GALLERY_PHOTO_LIMIT:
        sent = await send_with_flood_wait(
            bot.send_photo,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    elif suffix in GALLERY_AUDIO_EXT:
        sent = await send_audio_or_file(
            bot,
            chat_id,
            file,
            caption,
            title=path.stem[:64],
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    else:
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    register_forward(forward_key, sent, caption)
    schedule_auto_delete(bot, chat_id, sent.message_id, lang)


async def _gallery_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    url: str,
) -> None:
    """Download a post's media with gallery-dl and send every file."""
    assert _slots is not None and _gallery is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    workdir = Path(tempfile.mkdtemp(prefix="tggal-"))
    pumper = asyncio.create_task(
        pump_progress(bot, chat_id, status_id, progress, lang, stop_keyboard(lang))
    )
    typer = asyncio.create_task(keep_uploading(bot, chat_id))
    final_text = ""
    final_markup: InlineKeyboardMarkup | None = None
    total_bytes = 0

    try:
        async with _slots.hold(
            progress, user_id, url, cancel, priority=queue_priority(user_id)
        ):
            progress.stage = "downloading"
            progress.downloaded = 0
            progress.total = None
            files = await asyncio.to_thread(_gallery.download, url, workdir, cancel)
            if cancel.is_set():
                raise gallery.GalleryStopped()
            files = [path for path in files if path.exists()]
            if not files:
                raise gallery.GalleryError("nothing was downloaded")
            total = len(files)
            title = filename_from_url(url) or url
            sent_files = 0
            for index, path in enumerate(files, 1):
                if cancel.is_set():
                    raise gallery.GalleryStopped()
                blocked = quota_exhausted(user_id, lang)
                if blocked:
                    final_text = blocked
                    break
                progress.label = i18n.t(
                    lang, "gallery_progress", index=index, total=total
                )
                size = path.stat().st_size
                progress.stage = "uploading"
                progress.downloaded = size
                progress.total = size
                await _send_gallery_file(
                    bot, chat_id, lang, title, index, total, path,
                    workdir, progress, cancel,
                )
                if _quota is not None:
                    _quota.add(user_id, size)
                if _stats is not None:
                    _stats.add_download()
                count_platform_download(url_platform(url))
                count_daily_download()
                await notify_low_quota(bot, chat_id, user_id, lang)
                total_bytes += size
                sent_files += 1
                with contextlib.suppress(OSError):
                    path.unlink(missing_ok=True)
            if not final_text:
                record_download(user_id, url, title)
                final_text = i18n.t(
                    lang,
                    "gallery_done",
                    count=sent_files,
                    size=human_bytes(total_bytes),
                )
    except (Stopped, gallery.GalleryStopped):
        final_text = i18n.t(lang, "stopped_text")
    except TooLarge as exc:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        final_text = i18n.t(
            lang,
            "too_large",
            best=human_bytes(exc.best_bytes),
            limit=human_bytes(exc.limit_bytes),
        )
        final_markup = retry_keyboard(url, lang)
    except gallery.GalleryError as exc:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        log.info("gallery-dl failed for %s: %s", url, exc)
        final_text = i18n.t(lang, "gallery_failed")
        final_markup = retry_keyboard(url, lang)
    except Exception:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        log.exception("gallery flow error for %s", url)
        final_text = i18n.t(lang, "gallery_failed")
        final_markup = retry_keyboard(url, lang)
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        await stop_task(typer)
        shutil.rmtree(workdir, ignore_errors=True)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                if final_markup is None:
                    await bot.edit_message_text(
                        text=final_text, chat_id=chat_id, message_id=status_id
                    )
                else:
                    await bot.edit_message_text(
                        text=final_text,
                        chat_id=chat_id,
                        message_id=status_id,
                        reply_markup=final_markup,
                    )


def remember_tgchats(chats: list[telegram_user.ChatInfo]) -> str:
    key = secrets.token_hex(6)
    _tgchats[key] = chats
    while len(_tgchats) > 200:
        _tgchats.pop(next(iter(_tgchats)), None)
    return key


def remember_tgchat_media(
    items: list[tuple[str, telegram_user.MediaItem]],
) -> str:
    key = secrets.token_hex(6)
    _tgchat_media[key] = items
    while len(_tgchat_media) > 200:
        _tgchat_media.pop(next(iter(_tgchat_media)), None)
    return key


def tg_post_url(source: str, message_id: int) -> str:
    """A t.me link the bot can parse again for history."""
    if source.startswith("-100") and source[4:].isdigit():
        return f"https://t.me/c/{source[4:]}/{message_id}"
    if re.fullmatch(r"-\d+", source):
        return f"https://t.me/c/{source}/{message_id}"
    name = source.lstrip("@")
    if name:
        return f"https://t.me/{name}/{message_id}"
    return ""


def tgchats_page_slice(
    items: list[telegram_user.ChatInfo], page: int
) -> list[telegram_user.ChatInfo]:
    start = page * TGCHATS_PAGE
    return items[start : start + TGCHATS_PAGE]


def tgchats_page_count(items: list[telegram_user.ChatInfo]) -> int:
    return max(1, (len(items) + TGCHATS_PAGE - 1) // TGCHATS_PAGE)


def tgchats_text(
    items: list[telegram_user.ChatInfo], page: int, lang: str
) -> str:
    pages = tgchats_page_count(items)
    start = page * TGCHATS_PAGE
    lines = [
        i18n.t(lang, "tgchats_page", total=len(items), page=page + 1, pages=pages),
        "",
    ]
    for index in range(start, min(start + TGCHATS_PAGE, len(items))):
        chat = items[index]
        icon = "📢" if chat.kind == "channel" else "👥"
        title = re.sub(r"\s+", " ", chat.title).strip() or i18n.t(
            lang, "item_n", n=index + 1
        )
        lines.append(f"{index + 1}. {icon} {html.escape(title[:70])}")
    lines += ["", i18n.t(lang, "tgchats_pick")]
    return "\n".join(lines)


def tgchats_keyboard(
    token: str, items: list[telegram_user.ChatInfo], lang: str, page: int = 0
) -> InlineKeyboardMarkup:
    pages = tgchats_page_count(items)
    start = page * TGCHATS_PAGE
    shown = tgchats_page_slice(items, page)
    rows: list[list[InlineKeyboardButton]] = []
    for offset, chat in enumerate(shown):
        index = start + offset
        title = re.sub(r"\s+", " ", chat.title).strip()[:40] or i18n.t(
            lang, "item_n", n=index + 1
        )
        rows.append(
            [
                button(
                    f"{index + 1}. {title}",
                    f"tc:{token}:{page}:{index}",
                    "primary",
                )
            ]
        )
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            button(
                i18n.t(lang, "playlist_prev"),
                f"tcp:{token}:{page - 1}",
                "primary",
            )
        )
    if page + 1 < pages:
        nav.append(
            button(
                i18n.t(lang, "playlist_next"),
                f"tcp:{token}:{page + 1}",
                "primary",
            )
        )
    if nav:
        rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tgmedia_keyboard(
    token: str,
    items: list[tuple[str, telegram_user.MediaItem]],
    lang: str,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for index, (_, item) in enumerate(items):
        title = re.sub(r"\s+", " ", item.title).strip()[:40] or i18n.t(
            lang, "item_n", n=index + 1
        )
        rows.append(
            [
                button(
                    f"⬇️ {index + 1}. {title}",
                    f"tm:{token}:{index}",
                    "success",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_tgchats(message: Message, lang: str) -> None:
    """List the channels and groups the linked account is in."""
    user_id = message.from_user.id
    account = _accounts.get(user_id) if _accounts is not None else None
    if account is None:
        await message.reply(i18n.t(lang, "tgchats_need_login"))
        return
    status = await message.reply(i18n.t(lang, "status_checking"))
    try:
        chats = await telegram_user.list_chats(account)
    except AccountError as exc:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(account_error_text(lang, exc))
        return
    except Exception:
        log.exception("listing account chats failed")
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "tgchats_failed"))
        return
    if not chats:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "tgchats_empty"))
        return
    token = remember_tgchats(chats)
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            tgchats_text(chats, 0, lang),
            reply_markup=tgchats_keyboard(token, chats, lang, 0),
            disable_web_page_preview=True,
        )


@router.callback_query(F.data.startswith("tcp:"))
async def on_tgchats_page(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token = parts[1]
    try:
        page = int(parts[2])
    except ValueError:
        page = 0
    chats = _tgchats.get(token)
    if not chats:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    page = max(0, min(tgchats_page_count(chats) - 1, page))
    await callback.answer()
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(
            tgchats_text(chats, page, lang),
            reply_markup=tgchats_keyboard(token, chats, lang, page),
            disable_web_page_preview=True,
        )


@router.callback_query(F.data.startswith("tc:"))
async def on_tgchat_pick(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token = parts[1]
    try:
        index = int(parts[3])
    except ValueError:
        index = -1
    chats = _tgchats.get(token)
    if not chats or not 0 <= index < len(chats):
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    chat = chats[index]
    account = _accounts.get(callback.from_user.id) if _accounts is not None else None
    if account is None:
        await callback.answer(i18n.t(lang, "tgchats_need_login"), show_alert=True)
        return
    await callback.answer()
    status = callback.message
    chat_ref: str | int = (
        int(chat.source) if re.fullmatch(r"-\d+", chat.source) else chat.source.lstrip("@")
    )
    try:
        items = await telegram_user.list_media(account, chat_ref)
    except AccountError as exc:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(account_error_text(lang, exc))
        return
    except Exception:
        log.exception("listing media for chat %s failed", chat.source)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "tgchats_failed"))
        return
    safe_title = html.escape(chat.title[:70])
    if not items:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "tgchat_media_empty", title=safe_title))
        return
    entries = [(chat.source, item) for item in items]
    media_token = remember_tgchat_media(entries)
    lines = [
        i18n.t(lang, "tgchat_media_header", title=safe_title, count=len(items)),
        "",
    ]
    for number, item in enumerate(items, 1):
        clean = re.sub(r"\s+", " ", item.title).strip() or i18n.t(
            lang, "item_n", n=number
        )
        lines.append(f"{number}. {html.escape(clean[:70])}")
    lines += ["", i18n.t(lang, "playlist_pick")]
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            "\n".join(lines),
            reply_markup=tgmedia_keyboard(media_token, entries, lang),
            disable_web_page_preview=True,
        )


@router.callback_query(F.data.startswith("tm:"))
async def on_tgchat_media(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token = parts[1]
    try:
        index = int(parts[2])
    except ValueError:
        index = -1
    entries = _tgchat_media.get(token)
    if not entries or not 0 <= index < len(entries):
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    source, item = entries[index]
    status = callback.message
    user_id = callback.from_user.id
    blocked = download_blocked_message(user_id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    blocked = platform_block_message(user_id, lang, "telegram")
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return
    blocked = quota_exhausted(user_id, lang)
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return
    await callback.answer(i18n.t(lang, "started"))
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(progress_text(Progress(), lang), reply_markup=None)
    asyncio.create_task(
        _start_telegram_posts(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=user_id,
            lang=lang,
            urls=[tg_post_url(source, item.message_id)],
            posts=[(source, item.message_id)],
        )
    )


def remember_search(entries: list[PlaylistEntry], query: str = "") -> str:
    key = secrets.token_hex(6)
    _searches[key] = entries
    _search_queries[key] = query
    while len(_searches) > 1500:
        oldest = next(iter(_searches))
        _searches.pop(oldest, None)
        _search_queries.pop(oldest, None)
    return key


def search_keyboard(
    token: str, entries: list[PlaylistEntry], lang: str = "my", page: int = 0
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    start = page * SEARCH_PAGE_SIZE
    shown = entries[start : start + SEARCH_PAGE_SIZE]
    for offset, entry in enumerate(shown):
        index = start + offset
        label = f"⬇️ {index + 1}. {entry.title[:30]}"
        rows.append(
            [button(label, f"sr:{token}:{index}", "success")]
        )
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            button(i18n.t(lang, "search_prev"), f"sp:{token}:{page - 1}", "primary")
        )
    if start + SEARCH_PAGE_SIZE < len(entries):
        nav.append(
            button(i18n.t(lang, "search_next"), f"sp:{token}:{page + 1}", "primary")
        )
    if nav:
        rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def search_page_text(
    query: str, entries: list[PlaylistEntry], page: int, lang: str
) -> str:
    start = page * SEARCH_PAGE_SIZE
    shown = entries[start : start + SEARCH_PAGE_SIZE]
    pages = max(1, (len(entries) + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE)
    lines = [
        i18n.t(
            lang,
            "search_header_page",
            query=html.escape(query[:80]),
            page=page + 1,
            pages=pages,
        ),
        "",
    ]
    for offset, entry in enumerate(shown):
        index = start + offset + 1
        duration = ""
        if entry.duration:
            minutes, seconds = divmod(int(entry.duration), 60)
            duration = f" ({minutes}:{seconds:02d})"
        lines.append(f"{index}. {html.escape(entry.title[:70])}{duration}")
    lines += ["", i18n.t(lang, "search_pick")]
    return "\n".join(lines)


def views_text(count: int) -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}".rstrip("0").rstrip(".") + "K"
    return str(count)


def details_text(info: MediaInfo, lang: str) -> str:
    unknown = i18n.t(lang, "details_unknown")
    duration = format_duration(info.duration) if info.duration else unknown
    views = views_text(info.view_count) if info.view_count else unknown
    channel = html.escape((info.uploader or unknown)[:60])
    lines = [
        i18n.t(lang, "details_header"),
        "",
        i18n.t(lang, "details_title", title=html.escape(info.title[:120])),
        i18n.t(lang, "details_channel", channel=channel),
        i18n.t(lang, "details_duration", duration=duration),
        i18n.t(lang, "details_views", views=views),
        "",
        i18n.t(lang, "details_quality_header"),
    ]
    rows = []
    for height, size in info.video_formats[:8]:
        size_text = "~" + human_bytes(size) if size else unknown
        rows.append(
            i18n.t(lang, "details_quality_line", height=height, size=size_text)
        )
    if not rows and info.approx_bytes:
        rows.append(
            i18n.t(lang, "details_size_line", size="~" + human_bytes(info.approx_bytes))
        )
    if not rows:
        rows.append(i18n.t(lang, "details_no_quality"))
    lines += rows
    return "\n".join(lines)


async def show_link_choice(
    bot: Bot,
    status: Message,
    user_id: int,
    lang: str,
    url: str,
) -> None:
    """Probe one link and show its playlist list or its format choices."""
    assert _downloader is not None
    blocked = url_blocked_message(user_id, lang, url)
    if blocked:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return

    async def use_gallery() -> bool:
        if not await gallery_can_read(url):
            return False
        assert _gallery is not None
        log.info("using gallery-dl for %s", url)
        asyncio.create_task(
            _gallery_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status.message_id,
                user_id=user_id,
                lang=lang,
                url=url,
            )
        )
        return True

    if prefers_gallery(url) and await use_gallery():
        return

    try:
        info = await _downloader.probe(url)
    except Unsupported as exc:
        if await use_gallery():
            return
        log.info("probe failed for %s: %s", url, exc)
        if _stats is not None:
            _stats.add_failed_link()
        remember_failed(user_id, url)
        await status.edit_text(
            probe_error_text(lang, exc), reply_markup=retry_keyboard(url, lang)
        )
        return
    except Exception:
        log.exception("probe error for %s", url)
        if _stats is not None:
            _stats.add_failed_link()
        remember_failed(user_id, url)
        await status.edit_text(
            i18n.t(lang, "probe_error"), reply_markup=retry_keyboard(url, lang)
        )
        return

    if info.is_playlist:
        total = info.playlist_total or len(info.entries)
        all_items = [(entry.title, entry.url) for entry in info.entries]
        shown = info.entries[:PLAYLIST_PREVIEW]
        header = i18n.t(lang, "playlist_count", total=total)
        if total > len(all_items):
            header += i18n.t(lang, "playlist_partial", shown=len(all_items))
        lines = [f"<b>{html.escape(info.title)}</b>", header, ""]
        for index, entry in enumerate(shown, 1):
            duration = ""
            if entry.duration:
                minutes, seconds = divmod(int(entry.duration), 60)
                duration = f" ({minutes}:{seconds:02d})"
            lines.append(f"{index}. {html.escape(entry.title[:70])}{duration}")
        lines += ["", i18n.t(lang, "playlist_pick")]
        await status.edit_text(
            "\n".join(lines),
            reply_markup=playlist_keyboard(
                remember_playlist(all_items, total), all_items, lang
            ),
            disable_web_page_preview=True,
        )
        return

    if info.duration and info.duration > MAX_VIDEO_SECONDS:
        await status.edit_text(i18n.t(lang, "too_long"))
        return

    lines = [f"<b>{html.escape(info.title)}</b>"]
    meta = []
    if info.uploader:
        meta.append(html.escape(info.uploader[:60]))
    if info.duration:
        minutes, seconds = divmod(int(info.duration), 60)
        meta.append(f"{minutes}:{seconds:02d}")
    if info.approx_bytes:
        meta.append("~" + human_bytes(info.approx_bytes))
    if meta:
        lines.append(" • ".join(meta))
    lines += [
        "",
        i18n.t(lang, "limit_line", limit=human_bytes(_upload_limit)),
        i18n.t(lang, "ask_format"),
    ]

    direct = info.is_direct_file
    name = (info.title if direct else filename_from_url(url)).lower()
    direct_audio = direct and name.endswith(tuple(AUDIO_EXT))
    direct_video = direct and name.endswith(tuple(VIDEO_EXT))
    direct_file = direct and not direct_audio and not direct_video

    markup = keyboard(
        remember(info.webpage_url or url, info.thumbnail),
        lang=lang,
        video=not direct_audio,
        audio=not direct or direct_audio or direct_video,
        qualities=not direct,
        subs=info.subtitle_langs,
        video_label=i18n.t(lang, "button_file") if direct_file else None,
    )
    caption = "\n".join(lines)

    thumbnail = info.thumbnail or ""
    if thumbnail.startswith("http") and len(caption) <= 1024:
        try:
            await send_with_flood_wait(
                bot.send_photo,
                status.chat.id,
                photo=thumbnail,
                caption=caption,
                reply_markup=markup,
            )
        except TelegramAPIError:
            log.info("thumbnail rejected for %s, falling back to text", url)
        else:
            with contextlib.suppress(TelegramAPIError):
                await status.delete()
            return

    await status.edit_text(
        caption,
        reply_markup=markup,
        disable_web_page_preview=True,
    )


async def run_search(bot: Bot, message: Message, lang: str, text: str) -> None:
    """Search YouTube for the words after /search and list the top results."""
    assert _downloader is not None
    if _maintenance:
        await message.reply(i18n.t(lang, "maintenance_text"))
        return
    if (
        _bans is not None
        and message.from_user is not None
        and _bans.is_banned(message.from_user.id)
    ):
        await message.reply(i18n.t(lang, "banned_text"))
        return
    pieces = text.split(None, 1)
    query = pieces[1].strip() if len(pieces) > 1 else ""
    if not query:
        await message.reply(i18n.t(lang, "search_usage"))
        return
    blocked = platform_block_message(message.from_user.id, lang, "youtube")
    if blocked:
        await message.reply(blocked)
        return
    status = await message.reply(i18n.t(lang, "search_searching"))
    try:
        entries = await _downloader.search(query, SEARCH_MAX)
    except Unsupported as exc:
        log.info("search failed for %s: %s", query, exc)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "search_error"))
        return
    except Exception:
        log.exception("search error for %s", query)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "search_error"))
        return
    if not entries:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "search_empty"))
        return
    token = remember_search(entries, query)
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            search_page_text(query, entries, 0, lang),
            reply_markup=search_keyboard(token, entries, lang, 0),
            disable_web_page_preview=True,
        )


@router.callback_query(F.data.startswith("sp:"))
async def on_search_page(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token = parts[1]
    entries = _searches.get(token)
    try:
        page = int(parts[2])
    except ValueError:
        page = -1
    pages = max(1, (len(entries or []) + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE)
    if not entries or not 0 <= page < pages:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    await callback.answer()
    query = _search_queries.get(token, "")
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(
            search_page_text(query, entries, page, lang),
            reply_markup=search_keyboard(token, entries, lang, page),
            disable_web_page_preview=True,
        )


@router.callback_query(F.data.startswith("sr:"))
async def on_search_pick(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    entries = _searches.get(parts[1]) if len(parts) == 3 else None
    try:
        index = int(parts[2]) if len(parts) == 3 else -1
    except ValueError:
        index = -1
    if not entries or not 0 <= index < len(entries):
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    entry = entries[index]
    await callback.answer()
    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(blocked)
        return
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(i18n.t(lang, "status_checking"))
    await show_link_choice(
        bot=bot,
        status=callback.message,
        user_id=callback.from_user.id,
        lang=lang,
        url=entry.url,
    )


FOLLOW_CHECK_SECONDS = 30 * 60
FOLLOW_CHECK_START_SECONDS = 60


async def follow_channel(bot: Bot, message: Message, lang: str, text: str) -> None:
    """Watch a channel or playlist and send the videos posted after now."""
    assert _downloader is not None and _notes is not None
    if _maintenance:
        await message.reply(i18n.t(lang, "maintenance_text"))
        return
    if (
        _bans is not None
        and message.from_user is not None
        and _bans.is_banned(message.from_user.id)
    ):
        await message.reply(i18n.t(lang, "banned_text"))
        return
    urls = extract_urls(text)
    if not urls:
        await message.reply(i18n.t(lang, "follow_usage"))
        return
    url = urls[0]
    user_id = message.from_user.id
    blocked = url_blocked_message(user_id, lang, url)
    if blocked:
        await message.reply(blocked)
        return
    follows = _notes.follows(user_id)
    if any(item[0] == url for item in follows):
        await message.reply(i18n.t(lang, "follow_exists"))
        return
    if len(follows) >= MAX_FOLLOWS:
        await message.reply(i18n.t(lang, "follow_full", max=MAX_FOLLOWS))
        return
    status = await message.reply(i18n.t(lang, "status_checking"))
    try:
        title, entries = await _downloader.follow_info(url, FOLLOW_ENTRIES)
    except Unsupported as exc:
        log.info("follow check failed for %s: %s", url, exc)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "follow_failed"))
        return
    except Exception:
        log.exception("follow check error for %s", url)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "follow_failed"))
        return
    if not entries:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "follow_failed"))
        return
    name = (title or entries[0].title or "Channel")[:100]
    _notes.add_follow(user_id, url, name, entries[0].url)
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            i18n.t(lang, "follow_done", title=html.escape(name[:60]))
        )


async def show_following(message: Message, lang: str) -> None:
    assert _notes is not None
    items = _notes.follows(message.from_user.id)
    if not items:
        await message.reply(i18n.t(lang, "following_empty"))
        return
    lines = [i18n.t(lang, "following_header", count=len(items)), ""]
    for index, (_url, title, _seen) in enumerate(items, 1):
        lines.append(f"{index}. {html.escape(title[:70])}")
    lines += ["", i18n.t(lang, "following_hint")]
    await message.reply("\n".join(lines), disable_web_page_preview=True)


async def unfollow_channel(message: Message, lang: str, text: str) -> None:
    assert _notes is not None
    pieces = text.split()
    try:
        number = int(pieces[1])
    except (IndexError, ValueError):
        number = 0
    removed = (
        _notes.remove_follow(message.from_user.id, number - 1)
        if number > 0
        else None
    )
    if removed is None:
        await message.reply(i18n.t(lang, "following_missing"))
        return
    await message.reply(
        i18n.t(lang, "follow_removed", title=html.escape(removed[1][:60]))
    )


async def _follow_loop(bot: Bot) -> None:
    """Check the followed channels and playlists every half hour."""
    await asyncio.sleep(FOLLOW_CHECK_START_SECONDS)
    while True:
        try:
            await _check_follows(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("follow check failed")
        await asyncio.sleep(FOLLOW_CHECK_SECONDS)


PREMIUM_CHECK_SECONDS = 1800


async def notify_premium_notices(bot: Bot) -> None:
    """Remind users whose plan is ending soon, and tell once when it ends."""
    if _subs is None:
        return
    expiring, expired = _subs.take_notices()
    for user_id, plan_name, until in expiring:
        if _notes is not None:
            with contextlib.suppress(Exception):
                await _notes.ensure(user_id)
        lang = user_lang(user_id)
        with contextlib.suppress(TelegramAPIError):
            await send_with_flood_wait(
                bot.send_message,
                user_id,
                i18n.t(
                    lang,
                    "premium_expiring",
                    plan=plan_name,
                    until=myanmar_date_text(until),
                ),
            )
    for user_id, plan_name in expired:
        if _notes is not None:
            with contextlib.suppress(Exception):
                await _notes.ensure(user_id)
        lang = user_lang(user_id)
        with contextlib.suppress(TelegramAPIError):
            await send_with_flood_wait(
                bot.send_message,
                user_id,
                i18n.t(lang, "premium_expired_notice", plan=plan_name),
            )


async def _premium_loop(bot: Bot) -> None:
    """Check for ending plans every half hour."""
    while True:
        try:
            await notify_premium_notices(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("premium check failed")
        await asyncio.sleep(PREMIUM_CHECK_SECONDS)


MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))
REPORT_WEEKDAY = 0  # Monday
REPORT_HOUR = 9
REPORT_CHECK_SECONDS = 300


def myanmar_now() -> datetime:
    """The current time in Myanmar (UTC+06:30)."""
    return datetime.now(MYANMAR_TZ)


def report_due(now: datetime, sent_day: str) -> bool:
    """True on Monday from 09:00 Myanmar time unless that day's report went out."""
    return (
        now.weekday() == REPORT_WEEKDAY
        and now.hour >= REPORT_HOUR
        and now.date().isoformat() != sent_day
    )


async def send_weekly_report(bot: Bot) -> bool:
    """Send the owner their report once, on Monday morning Myanmar time."""
    if _owner_id is None or _report_state is None:
        return False
    now = myanmar_now()
    day = now.date().isoformat()
    sent_day = _report_state.last()
    if _notes is not None:
        with contextlib.suppress(Exception):
            await _notes.ensure(_owner_id)
        note_day = _notes.report_day(_owner_id) or ""
        if note_day > sent_day:
            sent_day = note_day
    if not report_due(now, sent_day):
        return False
    await send_with_flood_wait(
        bot.send_message, _owner_id, weekly_report_text(user_lang(_owner_id))
    )
    _report_state.mark(day)
    if _notes is not None:
        _notes.set_report_day(_owner_id, day)
    return True


async def _report_loop(bot: Bot) -> None:
    """Check every five minutes whether Monday's report is due."""
    while True:
        try:
            await send_weekly_report(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("weekly report failed")
        await asyncio.sleep(REPORT_CHECK_SECONDS)


async def _check_follows(bot: Bot) -> None:
    if _downloader is None or _notes is None:
        return
    if _maintenance:
        return
    user_ids = _stats.user_ids() if _stats is not None else []
    sending: list[asyncio.Task] = []
    for user_id in user_ids:
        if _bans is not None and _bans.is_banned(user_id):
            continue
        try:
            await _notes.ensure(user_id)
        except Exception:
            log.exception("could not load chat note for %s", user_id)
            continue
        follows = _notes.follows(user_id)
        if not follows:
            continue
        lang = user_lang(user_id)
        for url, title, seen in follows:
            try:
                channel, entries = await _downloader.follow_info(url, FOLLOW_ENTRIES)
            except Unsupported as exc:
                log.info("follow check failed for %s: %s", url, exc)
                continue
            except Exception:
                log.exception("follow check error for %s", url)
                continue
            if not entries or entries[0].url == seen:
                continue
            fresh: list[PlaylistEntry] = []
            for entry in entries:
                if entry.url == seen:
                    break
                fresh.append(entry)
            _notes.set_follow_seen(user_id, url, entries[0].url)
            fresh.reverse()
            sending.append(
                asyncio.create_task(
                    _send_follow_entries(bot, user_id, lang, title or channel, fresh)
                )
            )
    if sending:
        await asyncio.gather(*sending, return_exceptions=True)


async def _send_follow_entries(
    bot: Bot,
    user_id: int,
    lang: str,
    channel: str,
    entries: list[PlaylistEntry],
) -> None:
    """Send each new video of a followed channel to the user's chat."""
    notice = i18n.t(
        lang, "follow_new", title=html.escape(channel[:80]), count=len(entries)
    )
    try:
        await send_with_flood_wait(
            bot.send_message, user_id, notice, disable_web_page_preview=True
        )
    except TelegramAPIError as exc:
        log.info("follow notice failed for %s: %s", user_id, exc)
        return
    for entry in entries:
        blocked = url_blocked_message(user_id, lang, entry.url)
        if blocked:
            with contextlib.suppress(TelegramAPIError):
                await send_with_flood_wait(bot.send_message, user_id, blocked)
            return
        blocked = quota_exhausted(user_id, lang)
        if blocked:
            with contextlib.suppress(TelegramAPIError):
                await send_with_flood_wait(bot.send_message, user_id, blocked)
            return
        try:
            status = await send_with_flood_wait(
                bot.send_message,
                user_id,
                progress_text(Progress(), lang),
                reply_markup=stop_keyboard(lang),
            )
        except TelegramAPIError as exc:
            log.info("follow status failed for %s: %s", user_id, exc)
            return
        await _download_flow(
            bot=bot,
            chat_id=user_id,
            status_id=status.message_id,
            user_id=user_id,
            lang=lang,
            url=entry.url,
            mode="video",
            quality=user_quality(user_id, url_platform(entry.url)),
            subtitle=None,
            title=entry.title,
            bitrate=user_bitrate(user_id),
        )


PAYMENT_PROMPT_TTL = 24 * 60 * 60
PROMO_PROMPT_TTL = 60 * 60
ANNOUNCE_PROMPT_TTL = 10 * 60
FORWARD_PROMPT_TTL = 15 * 60
REJECT_PROMPT_TTL = 60 * 60
TRIM_PROMPT_TTL = 30 * 60


def announce_pending_fresh(user_id: int) -> bool:
    """Whether the owner is still expected to type the announcement text."""
    since = _announce_pending.get(user_id)
    if since is None:
        return False
    if time.time() - since > ANNOUNCE_PROMPT_TTL:
        _announce_pending.pop(user_id, None)
        return False
    return True


def premium_pending_fresh(user_id: int) -> dict[str, object] | None:
    """The payment prompt waiting for this user's receipt, if it has not expired."""
    pending = _premium_pending.get(user_id)
    if pending is None:
        return None
    try:
        since = float(pending.get("at", 0) or 0)
    except (TypeError, ValueError):
        since = 0.0
    if time.time() - since > PAYMENT_PROMPT_TTL:
        _premium_pending.pop(user_id, None)
        return None
    return pending


def promo_waiting_fresh(user_id: int) -> bool:
    """Whether this user is still expected to type a promo code."""
    since = _promo_waiting.get(user_id)
    if since is None:
        return False
    if time.time() - since > PROMO_PROMPT_TTL:
        _promo_waiting.pop(user_id, None)
        return False
    return True


def forward_pending_fresh(user_id: int) -> str | None:
    """The forward token waiting for a chat name here, if it has not expired."""
    pending = _forward_pending.get(user_id)
    if pending is None:
        return None
    token, since = pending
    if time.time() - since > FORWARD_PROMPT_TTL:
        _forward_pending.pop(user_id, None)
        return None
    return token


def reject_waiting_fresh(user_id: int) -> str | None:
    """The payment request waiting for a reject reason here, if it has not expired."""
    pending = _reject_waiting.get(user_id)
    if pending is None:
        return None
    token, since = pending
    if time.time() - since > REJECT_PROMPT_TTL:
        _reject_waiting.pop(user_id, None)
        return None
    return token


def trim_waiting_fresh(chat_id: int, user_id: int) -> tuple[str, str] | None:
    """The pending trim request waiting for its time range, if it has not expired."""
    pending = _trim_waiting.get((chat_id, user_id))
    if pending is None:
        return None
    url, title, since = pending
    if time.time() - since > TRIM_PROMPT_TTL:
        _trim_waiting.pop((chat_id, user_id), None)
        return None
    return url, title


def clear_pending_prompts(command: str, chat_id: int, user_id: int) -> None:
    """Drop half-finished prompts so a later message is not taken for an answer."""
    _reject_waiting.pop(user_id, None)
    _trim_waiting.pop((chat_id, user_id), None)
    if command != "/cancel":
        _promo_waiting.pop(user_id, None)
        _premium_pending.pop(user_id, None)
        _forward_pending.pop(user_id, None)


async def handle_retry(bot: Bot, message: Message, lang: str) -> None:
    """Try this user's failed links again, keeping them when blocked first."""
    if message.from_user is None:
        return
    user_id = message.from_user.id
    if _maintenance:
        await message.reply(i18n.t(lang, "maintenance_text"))
        return
    if _bans is not None and _bans.is_banned(user_id):
        await message.reply(i18n.t(lang, "banned_text"))
        return
    urls = list(_failed_links.get(user_id) or [])
    if not urls:
        await message.reply(i18n.t(lang, "retry_empty"))
        return
    blocked = urls_blocked_message(user_id, lang, urls)
    if blocked:
        await message.reply(blocked)
        return
    posts = [parse_telegram_post_link(url) for url in urls]
    if all(post is not None for post in posts):
        _failed_links.pop(user_id, None)
        await handle_telegram_posts(
            bot,
            message,
            lang,
            urls,
            [post for post in posts if post is not None],
        )
        return
    blocked = quota_exhausted(user_id, lang)
    if blocked:
        await message.reply(blocked)
        return
    _failed_links.pop(user_id, None)
    status = await message.reply(
        progress_text(
            Progress(label=i18n.t(lang, "progress_label_initial", total=len(urls))),
            lang,
        ),
        reply_markup=stop_keyboard(lang),
    )
    asyncio.create_task(
        _queue_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=user_id,
            lang=lang,
            urls=urls,
        )
    )


def mark_user_seen(user_id: int) -> bool:
    """Count a user in the stats and growth totals; True the first time."""
    if _stats is None:
        return False
    new_user = _stats.see_user(user_id)
    if new_user and _growth is not None:
        _growth.add_user()
    return new_user


@router.message(F.text)
async def on_message(message: Message, bot: Bot) -> None:
    global _autodelete_minutes, _group_auto, _maintenance
    text = (message.text or "").strip()
    new_user = (
        mark_user_seen(message.from_user.id) if message.from_user is not None else False
    )

    command = (
        text.split()[0].split("@")[0].lower() if text.startswith("/") else ""
    )
    if command and message.from_user is not None:
        clear_pending_prompts(command, message.chat.id, message.from_user.id)
    if message.from_user is not None and announce_pending_fresh(
        message.from_user.id
    ):
        lang = user_lang(message.from_user.id)
        if not text.startswith("/"):
            _announce_pending.pop(message.from_user.id, None)
            await start_announce(bot, message, text, lang)
            return
        if command != "/announce":
            _announce_pending.pop(message.from_user.id, None)

    if message.from_user is not None and message.from_user.id in _login_state:
        state = _login_state[message.from_user.id]
        if login_state_stale(state):
            _login_state.pop(message.from_user.id, None)
            await telegram_user.cancel(message.from_user.id)
            if not text.startswith("/") and not extract_urls(text):
                await message.reply(
                    i18n.t(user_lang(message.from_user.id), "tglogin_error_expired")
                )
                return
        elif text.startswith("/") or extract_urls(text):
            _login_state.pop(message.from_user.id, None)
            await telegram_user.cancel(message.from_user.id)
        else:
            await continue_login(message, text, user_lang(message.from_user.id))
            return

    if message.from_user is not None and not text.startswith("/"):
        token = forward_pending_fresh(message.from_user.id)
        if token is not None:
            _forward_pending.pop(message.from_user.id, None)
            if not looks_like_download_link(text):
                await finish_forward(bot, message, message.from_user.id, token, text)
                return

    if message.from_user is not None and not text.startswith("/"):
        token = reject_waiting_fresh(message.from_user.id)
        if token is not None:
            _reject_waiting.pop(message.from_user.id, None)
            lang = user_lang(message.from_user.id)
            kind, _until = await apply_payment_decision(bot, token, "no", text.strip())
            if kind == "expired":
                await message.reply(i18n.t(lang, "premium_expired"))
                return
            await message.reply(i18n.t(lang, "premium_reject_reason_done"))
            return

    if (
        message.from_user is not None
        and not text.startswith("/")
        and promo_waiting_fresh(message.from_user.id)
    ):
        _promo_waiting.pop(message.from_user.id, None)
        if not extract_urls(text):
            lang = user_lang(message.from_user.id)
            code = text.strip().upper()
            percent = _promos.get(code) if _promos is not None else None
            if percent is None:
                await message.reply(i18n.t(lang, "promocode_invalid"))
                return
            _promo_codes[message.from_user.id] = code
            await message.reply(
                i18n.t(
                    lang,
                    "premium_promo_applied",
                    code=html.escape(code),
                    percent=percent,
                )
            )
            await message.answer(
                premium_text(message.from_user.id, lang),
                reply_markup=premium_keyboard(message.from_user.id, lang),
                disable_web_page_preview=True,
            )
            return

    if (
        message.from_user is not None
        and not text.startswith("/")
        and premium_pending_fresh(message.from_user.id) is not None
    ):
        if extract_urls(text):
            _premium_pending.pop(message.from_user.id, None)
        else:
            await handle_premium_receipt(bot, message, user_lang(message.from_user.id))
            return

    if command == "/cancel":
        lang = user_lang(message.from_user.id)
        _promo_waiting.pop(message.from_user.id, None)
        if _forward_pending.pop(message.from_user.id, None) is not None:
            await message.reply(i18n.t(lang, "forward_cancelled"))
        if _premium_pending.pop(message.from_user.id, None) is not None:
            await message.reply(i18n.t(lang, "premium_cancelled"))
        return

    if command in ("/keimah", "/stats"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        markup = None
        if _admin_webapp_url:
            markup = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=i18n.t(lang, "admin_open_button"),
                            web_app=WebAppInfo(url=_admin_webapp_url),
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            text=i18n.t(lang, "admin_open_browser"),
                            url=_admin_webapp_url,
                        )
                    ],
                ]
            )
        await message.answer(admin_panel_text(lang), reply_markup=markup)
        return

    if command == "/language":
        lang = user_lang(message.from_user.id)
        if not menu_enabled("language"):
            await message.answer(i18n.t(lang, "feature_off"))
            return
        await message.answer(
            i18n.t(lang, "choose_lang"), reply_markup=language_keyboard()
        )
        return

    if command == "/tglogin":
        await start_login(message, user_lang(message.from_user.id))
        return

    if command == "/tglogout":
        await logout_account(message, user_lang(message.from_user.id))
        return

    if command == "/tgchats":
        await show_tgchats(message, user_lang(message.from_user.id))
        return

    if command == "/search":
        await run_search(bot, message, user_lang(message.from_user.id), text)
        return

    if command == "/follow":
        await follow_channel(bot, message, user_lang(message.from_user.id), text)
        return

    if command == "/following":
        await show_following(message, user_lang(message.from_user.id))
        return

    if command == "/unfollow":
        await unfollow_channel(message, user_lang(message.from_user.id), text)
        return

    if command == "/history":
        lang = user_lang(message.from_user.id)
        if not menu_enabled("history"):
            await message.answer(i18n.t(lang, "feature_off"))
            return
        pieces = text.split(None, 1)
        query = pieces[1].strip() if len(pieces) > 1 else ""
        await show_history(message, lang, query=query)
        return

    if command == "/platformstats":
        lang = user_lang(message.from_user.id)
        if (
            _owner_id is None
            or message.from_user.id != _owner_id
            or _platform_stats is None
        ):
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await message.reply(platformstats_text(lang))
        return

    if command == "/growth":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id or _growth is None:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await message.reply(growth_text(lang))
        return

    if command == "/report":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await message.reply(weekly_report_text(lang))
        return

    if command == "/top":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await message.reply(top_text(lang))
        return

    if command == "/platforms":
        lang = user_lang(message.from_user.id)
        plan_key = current_plan_key(message.from_user.id)
        owner = _owner_id is not None and message.from_user.id == _owner_id
        platforms = (
            ", ".join(PLATFORMS[key] for key in PLATFORMS)
            if owner
            else plan_platforms_text(plan_key, lang)
        )
        await message.answer(
            i18n.t(
                lang,
                "platforms_text",
                plan="Admin" if owner else plan_display_name(plan_key, lang),
                platforms=platforms,
            ),
            disable_web_page_preview=True,
        )
        return

    if command == "/premium":
        await message.answer(
            premium_text(message.from_user.id, user_lang(message.from_user.id)),
            reply_markup=premium_keyboard(
                message.from_user.id, user_lang(message.from_user.id)
            ),
            disable_web_page_preview=True,
        )
        return

    if command == "/redeem":
        lang = user_lang(message.from_user.id)
        pieces = text.split(maxsplit=1)
        raw_code = pieces[1].strip() if len(pieces) > 1 else ""
        await redeem_gift(message, lang, raw_code)
        return

    if command == "/usage":
        lang = user_lang(message.from_user.id)
        if not menu_enabled("usage"):
            await message.answer(i18n.t(lang, "feature_off"))
            return
        await show_usage(message, lang)
        return

    if command == "/invite":
        with contextlib.suppress(Exception):
            await apply_referral_milestones(bot, message.from_user.id)
        await show_invite(message, user_lang(message.from_user.id))
        return

    if command == "/clear":
        await clear_saved(message, user_lang(message.from_user.id), text)
        return

    if command == "/feedback":
        await handle_feedback(bot, message, user_lang(message.from_user.id), text)
        return

    if command == "/reply":
        await handle_reply(bot, message, user_lang(message.from_user.id), text)
        return

    if command == "/queue":
        lang = user_lang(message.from_user.id)
        if not menu_enabled("queue"):
            await message.answer(i18n.t(lang, "feature_off"))
            return
        await show_queue(message, lang, message.from_user.id)
        return

    if command == "/retry":
        await handle_retry(bot, message, user_lang(message.from_user.id))
        return

    if command == "/promocode":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id or _promos is None:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split()
        action = pieces[1].lower() if len(pieces) > 1 else ""
        if action == "list":
            rows = _promos.items()
            if not rows:
                await message.reply(i18n.t(lang, "promocode_empty"))
                return
            lines = [i18n.t(lang, "promocode_header")]
            used = len(lines[0])
            for entry in rows:
                line = (
                    i18n.t(
                        lang,
                        "promocode_line",
                        code=html.escape(entry["code"]),
                        percent=entry["percent"],
                    )
                    + promocode_state_text(lang, entry)
                )
                if used + len(line) + 1 > 3500:
                    break
                lines.append(line)
                used += len(line) + 1
            await message.reply("\n".join(lines))
            return
        if action == "stats":
            if _payments is None:
                await message.reply(i18n.t(lang, "promostats_empty"))
                return
            await message.reply(promocode_stats_text(lang, _payments))
            return
        if action == "add":
            if len(pieces) not in (4, 5, 6):
                await message.reply(i18n.t(lang, "promocode_usage"))
                return
            try:
                percent = int(pieces[3])
            except ValueError:
                await message.reply(i18n.t(lang, "promocode_bad_percent"))
                return
            max_uses: int | None = None
            days: int | None = None
            if len(pieces) >= 5:
                try:
                    max_uses = int(pieces[4])
                except ValueError:
                    max_uses = 0
                if max_uses < 1:
                    await message.reply(i18n.t(lang, "promocode_bad_limit"))
                    return
            if len(pieces) == 6:
                try:
                    days = int(pieces[5])
                except ValueError:
                    days = 0
                if days < 1 or days > MAX_PROMO_DAYS:
                    await message.reply(i18n.t(lang, "promocode_bad_limit"))
                    return
            expires = ""
            if days is not None:
                expires = (
                    myanmar_now().date() + timedelta(days=days)
                ).isoformat()
            code = _promos.set(pieces[2], percent, max_uses, expires)
            if code is None:
                await message.reply(i18n.t(lang, "promocode_bad_percent"))
                return
            reply = i18n.t(
                lang,
                "promocode_added",
                code=html.escape(code),
                percent=percent,
            )
            state = promocode_state_text(
                lang,
                {
                    "max_uses": max_uses,
                    "remaining": max_uses,
                    "expires": expires,
                    "active": True,
                },
            )
            if state:
                reply += "\n" + state
            await message.reply(reply)
            return
        if action == "del":
            if len(pieces) != 3:
                await message.reply(i18n.t(lang, "promocode_usage"))
                return
            code = pieces[2].strip().upper()
            if _promos.remove(code):
                await message.reply(
                    i18n.t(lang, "promocode_deleted", code=html.escape(code))
                )
            else:
                await message.reply(
                    i18n.t(lang, "promocode_missing", code=html.escape(code))
                )
            return
        await message.reply(i18n.t(lang, "promocode_usage"))
        return

    if command == "/substats":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id or _payments is None:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await message.reply(substats_text(lang, _payments))
        return

    if command in ("/subhistory", "/mypayments"):
        lang = user_lang(message.from_user.id)
        own = command == "/mypayments"
        if not own and (
            _owner_id is None
            or message.from_user.id != _owner_id
            or _payments is None
        ):
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        if own:
            rows = (
                _payments.recent(50, message.from_user.id)
                if _payments is not None
                else []
            )
            if not rows:
                await message.reply(i18n.t(lang, "mypayments_empty"))
                return
            header = i18n.t(lang, "mypayments_header")
            body, _shown = payment_lines_text(lang, rows, True)
            await message.reply(header + "\n\n" + body)
            return
        pieces = text.split()
        if len(pieces) > 2:
            await message.reply(i18n.t(lang, "subhistory_usage"))
            return
        if len(pieces) == 2 and pieces[1].lower() == "export":
            await export_payments(bot, message, lang)
            return
        if len(pieces) == 2:
            try:
                target_id = int(pieces[1])
            except ValueError:
                await message.reply(i18n.t(lang, "subhistory_usage"))
                return
            if target_id <= 0:
                await message.reply(i18n.t(lang, "subhistory_usage"))
                return
            rows = _payments.recent(50, target_id) if _payments is not None else []
            if not rows:
                await message.reply(
                    i18n.t(lang, "subhistory_user_empty", user_id=target_id)
                )
                return
            header = i18n.t(lang, "subhistory_user_header", user_id=target_id)
            body, shown = payment_lines_text(lang, rows, False)
            await message.reply(
                header + "\n\n" + body,
                reply_markup=payment_slip_keyboard(lang, rows[:shown]),
            )
            return
        rows = _payments.recent(50) if _payments is not None else []
        if not rows:
            await message.reply(i18n.t(lang, "subhistory_empty"))
            return
        header = i18n.t(lang, "subhistory_header")
        body, shown = payment_lines_text(lang, rows, False)
        await message.reply(
            header + "\n\n" + body,
            reply_markup=payment_slip_keyboard(lang, rows[:shown]),
        )
        return

    if command == "/setpremium":
        lang = user_lang(message.from_user.id)
        if (
            _owner_id is None
            or message.from_user.id != _owner_id
            or _premium_settings is None
        ):
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split()
        if len(pieces) == 1:
            await message.reply(setpremium_text(lang))
            return
        if pieces[1].lower() == "pay":
            if len(pieces) < 4:
                await message.reply(i18n.t(lang, "setpremium_usage"))
                return
            method_key = pieces[2].lower()
            account = " ".join(pieces[3:]).strip()
            method = _premium_settings.set_payment(method_key, account)
            if method is None:
                await message.reply(i18n.t(lang, "setpremium_usage"))
                return
            await message.reply(
                i18n.t(
                    lang,
                    "setpremium_pay_done",
                    method=method["label"],
                    account=html.escape(method["account"]),
                )
            )
            return
        plan_key = pieces[1].lower()
        if len(pieces) == 4 and pieces[2].lower() == "platforms":
            if plan_key not in PLAN_ORDER:
                await message.reply(i18n.t(lang, "setpremium_usage"))
                return
            raw = pieces[3].strip().lower()
            if raw == "all":
                keys = list(PLATFORMS.keys())
            elif raw == "none":
                keys = []
            else:
                keys = [part.strip() for part in raw.split(",") if part.strip()]
            if any(key not in PLATFORMS for key in keys):
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            chosen = _premium_settings.set_platforms(plan_key, keys)
            if chosen is None:
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            labels = ", ".join(
                PLATFORMS[key] for key in PLATFORMS if key in chosen
            )
            await message.reply(
                i18n.t(
                    lang,
                    "setpremium_done",
                    name=plan_display_name(plan_key, lang),
                    field="platforms",
                    value=labels or i18n.t(lang, "platforms_none"),
                )
            )
            return
        if pieces[1].lower() == "qr":
            if len(pieces) != 4 or pieces[3].lower() != "del":
                await message.reply(i18n.t(lang, "setpremium_qr_usage"))
                return
            method_key = pieces[2].lower()
            if method_key not in PAYMENT_METHODS:
                await message.reply(i18n.t(lang, "setpremium_qr_usage"))
                return
            label = PAYMENT_METHODS[method_key]["label"]
            if _premium_settings.clear_qr(method_key):
                await message.reply(
                    i18n.t(lang, "setpremium_qr_deleted", method=label)
                )
            else:
                await message.reply(
                    i18n.t(lang, "setpremium_qr_missing", method=label)
                )
            return
        if pieces[1].lower() == "free":
            if len(pieces) != 4 or pieces[2].lower() != "limit":
                await message.reply(i18n.t(lang, "setpremium_usage"))
                return
            try:
                number = int(pieces[3])
            except ValueError:
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            if number < 0:
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            _premium_settings.set_free_limit(number)
            shown = (
                i18n.t(lang, "premium_unlimited") if number == 0 else str(number)
            )
            await message.reply(
                i18n.t(
                    lang,
                    "setpremium_done",
                    name=i18n.t(lang, "free_plan_name"),
                    field="limit",
                    value=shown,
                )
            )
            return
        if len(pieces) != 4:
            await message.reply(i18n.t(lang, "setpremium_usage"))
            return
        plan_key = pieces[1].lower()
        field = pieces[2].lower()
        value_text = pieces[3]
        base_plan = PLANS.get(plan_key)
        if base_plan is None:
            await message.reply(i18n.t(lang, "setpremium_usage"))
            return
        if field == "usdt":
            usdt = usdt_text(value_text)
            if usdt is None:
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            plan = _premium_settings.set_plan(plan_key, price_usdt=usdt)
            shown = f"{usdt} USDT"
        elif field in ("price", "days", "limit"):
            try:
                number = int(value_text)
            except ValueError:
                await message.reply(i18n.t(lang, "setpremium_bad"))
                return
            if field == "price":
                if number <= 0:
                    await message.reply(i18n.t(lang, "setpremium_bad"))
                    return
                plan = _premium_settings.set_plan(plan_key, price_ks=number)
                shown = f"{number:,} Ks"
            elif field == "days":
                if number <= 0:
                    await message.reply(i18n.t(lang, "setpremium_bad"))
                    return
                plan = _premium_settings.set_plan(plan_key, days=number)
                shown = str(number)
            else:
                if number < 0:
                    await message.reply(i18n.t(lang, "setpremium_bad"))
                    return
                plan = _premium_settings.set_plan(plan_key, month_limit=number)
                shown = (
                    i18n.t(lang, "premium_unlimited")
                    if number == 0
                    else str(number)
                )
        else:
            await message.reply(i18n.t(lang, "setpremium_usage"))
            return
        if plan is None:
            await message.reply(i18n.t(lang, "setpremium_bad"))
            return
        await message.reply(
            i18n.t(
                lang,
                "setpremium_done",
                name=plan.name,
                field=field,
                value=shown,
            )
        )
        return

    if command in ("/grantsub", "/remsub", "/subs"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id or _subs is None:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split()
        if command == "/grantsub":
            if len(pieces) not in (3, 4):
                await message.reply(i18n.t(lang, "grant_sub_usage"))
                return
            default_plan = trial_plan_key() or ""
            plan_key = pieces[3].lower() if len(pieces) == 4 else default_plan
            if plan_key not in PLANS:
                await message.reply(i18n.t(lang, "grant_sub_unknown_plan"))
                return
            try:
                target_id = int(pieces[1])
                days = int(pieces[2])
            except ValueError:
                await message.reply(i18n.t(lang, "grant_sub_usage"))
                return
            if target_id <= 0 or days <= 0:
                await message.reply(i18n.t(lang, "grant_sub_usage"))
                return
            if days > MAX_SUB_DAYS:
                await message.reply(i18n.t(lang, "grant_sub_bad_days"))
                return
            until = _subs.grant(target_id, plan_key, days)
            await message.reply(
                i18n.t(
                    lang,
                    "grant_sub_done",
                    user_id=target_id,
                    plan=PLANS[plan_key].name,
                    days=days,
                    until=myanmar_date_text(until),
                )
            )
            return
        if command == "/remsub":
            if len(pieces) != 2:
                await message.reply(i18n.t(lang, "remsub_usage"))
                return
            try:
                target_id = int(pieces[1])
            except ValueError:
                await message.reply(i18n.t(lang, "remsub_usage"))
                return
            if _subs.remove(target_id):
                await message.reply(
                    i18n.t(lang, "remsub_done", user_id=target_id)
                )
            else:
                await message.reply(
                    i18n.t(lang, "remsub_missing", user_id=target_id)
                )
            return
        rows = _subs.active_list()
        if not rows:
            await message.reply(i18n.t(lang, "subs_empty"))
            return
        lines = [i18n.t(lang, "subs_header")]
        used = len(lines[0])
        for index, (user_id, plan, until) in enumerate(rows, 1):
            line = i18n.t(
                lang,
                "subs_line",
                index=index,
                user_id=user_id,
                plan=plan.name,
                until=myanmar_date_text(until),
            )
            if used + len(line) + 1 > 3500:
                break
            lines.append(line)
            used += len(line) + 1
        await message.reply("\n".join(lines))
        return

    if command in ("/setquota", "/delquota"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split()
        if command == "/setquota":
            if len(pieces) not in (3, 4) or _quota_overrides is None:
                await message.reply(i18n.t(lang, "quota_override_usage"))
                return
            try:
                target_id = int(pieces[1])
                count = int(pieces[2])
            except ValueError:
                await message.reply(i18n.t(lang, "quota_override_usage"))
                return
            if target_id <= 0 or count <= 0:
                await message.reply(i18n.t(lang, "quota_override_usage"))
                return
            _quota_overrides.set(target_id, count)
            await message.reply(
                i18n.t(lang, "quota_override_set", user_id=target_id, count=count)
            )
            return
        if len(pieces) != 2 or _quota_overrides is None:
            await message.reply(i18n.t(lang, "quota_override_usage"))
            return
        try:
            target_id = int(pieces[1])
        except ValueError:
            await message.reply(i18n.t(lang, "quota_override_usage"))
            return
        if _quota_overrides.remove(target_id):
            await message.reply(
                i18n.t(lang, "quota_override_removed", user_id=target_id)
            )
        else:
            await message.reply(
                i18n.t(lang, "quota_override_missing", user_id=target_id)
            )
        return

    if command == "/export":
        await export_history(bot, message, user_lang(message.from_user.id))
        return

    if command == "/settings":
        lang = user_lang(message.from_user.id)
        if not menu_enabled("settings"):
            await message.answer(i18n.t(lang, "feature_off"))
            return
        await message.answer(
            settings_text(message.from_user.id, lang),
            reply_markup=settings_keyboard(message.from_user.id, lang),
        )
        return

    if command == "/backup":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        await send_backup(bot, message, lang)
        return

    if command == "/groupauto":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split(None, 1)
        raw = pieces[1].strip().lower() if len(pieces) > 1 else ""
        if raw == "on":
            save_group_auto(True)
        elif raw == "off":
            save_group_auto(False)
        elif raw:
            await message.reply(i18n.t(lang, "groupauto_usage"))
            return
        await message.reply(
            i18n.t(lang, "groupauto_on" if _group_auto else "groupauto_off_msg")
        )
        return

    if command == "/maintenance":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split(None, 1)
        raw = pieces[1].strip().lower() if len(pieces) > 1 else ""
        if raw == "on":
            save_maintenance(True)
        elif raw == "off":
            save_maintenance(False)
        elif raw:
            await message.reply(i18n.t(lang, "maintenance_usage"))
            return
        await message.reply(
            i18n.t(lang, "maintenance_on_msg" if _maintenance else "maintenance_off_msg")
        )
        return

    if message.from_user is not None and not text.startswith("/"):
        trim_pending = trim_waiting_fresh(message.chat.id, message.from_user.id)
        if trim_pending is not None:
            _trim_waiting.pop((message.chat.id, message.from_user.id), None)
            trim_url, trim_title = trim_pending
            if not extract_urls(text):
                await handle_trim(
                    bot,
                    message,
                    trim_url,
                    trim_title,
                    text,
                    user_lang(message.from_user.id),
                )
                return

    if command == "/save":
        lang = user_lang(message.from_user.id)
        target = message.reply_to_message
        if target is None or media_from(target) is None:
            await message.reply(i18n.t(lang, "media_usage"))
            return
        await start_media_save(bot, message, target, lang, message.from_user.id)
        return

    if command in ("/setcookies", "/delcookies"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        if command == "/setcookies":
            target = message.reply_to_message
            await save_cookies(bot, message, target or message, lang)
        else:
            await delete_cookies(message, lang)
        return

    if command == "/announce":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split(None, 1)
        payload = pieces[1].strip() if len(pieces) > 1 else ""
        if not payload:
            _announce_pending[message.from_user.id] = time.time()
            await message.answer(i18n.t(lang, "announce_prompt"))
            return
        _announce_pending.pop(message.from_user.id, None)
        await start_announce(bot, message, payload, lang)
        return

    if command == "/autodelete":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split(None, 1)
        raw = pieces[1].strip() if len(pieces) > 1 else ""
        try:
            minutes = int(raw)
        except ValueError:
            minutes = -1
        if minutes < 0 or minutes > MAX_AUTODELETE_MINUTES:
            await message.reply(
                i18n.t(lang, "autodelete_usage", minutes=_autodelete_minutes)
            )
            return
        save_autodelete(minutes)
        if minutes == 0:
            await message.reply(i18n.t(lang, "autodelete_off"))
        else:
            await message.reply(i18n.t(lang, "autodelete_on", minutes=minutes))
        return

    if command in ("/ban", "/unban"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.answer(i18n.t(lang, "admin_denied"))
            return
        pieces = text.split(None, 1)
        raw = pieces[1].strip() if len(pieces) > 1 else ""
        try:
            target_id = int(raw)
        except ValueError:
            target_id = 0
        if target_id <= 0 or _bans is None:
            await message.reply(i18n.t(lang, "ban_usage"))
            return
        if command == "/ban":
            _bans.add(target_id)
            await message.reply(i18n.t(lang, "ban_done", user_id=target_id))
        elif _bans.remove(target_id):
            await message.reply(i18n.t(lang, "unban_done", user_id=target_id))
        else:
            await message.reply(i18n.t(lang, "unban_missing", user_id=target_id))
        return

    if text.startswith(("/start", "/help")):
        if command == "/start":
            pieces = text.split(None, 1)
            payload = pieces[1].strip() if len(pieces) > 1 else ""
            if payload.startswith("ref_"):
                await handle_referral(bot, message, payload[4:], new_user)
        if _notes is not None and _notes.language(message.from_user.id) is None:
            await message.answer(
                i18n.t(i18n.DEFAULT, "choose_lang"), reply_markup=language_keyboard()
            )
            return
        lang = user_lang(message.from_user.id)
        text = help_text(lang)
        status_line = premium_status_line(message.from_user.id, lang)
        if status_line:
            text += "\n\n" + status_line
        await message.answer(text, reply_markup=main_keyboard(lang))
        return

    lang = user_lang(message.from_user.id)
    blocked_urls = extract_urls(text)
    if blocked_urls and _maintenance:
        await message.reply(i18n.t(lang, "maintenance_text"))
        return
    if (
        blocked_urls
        and _bans is not None
        and message.from_user is not None
        and _bans.is_banned(message.from_user.id)
    ):
        await message.reply(i18n.t(lang, "banned_text"))
        return
    urls = blocked_urls
    if not urls:
        if message.chat.type == "private":
            await message.reply(i18n.t(lang, "need_link"))
        return

    blocked = urls_blocked_message(message.from_user.id, lang, urls)
    if blocked:
        await message.reply(blocked)
        return

    posts = [parse_telegram_post_link(url) for url in urls]
    if all(post is not None for post in posts):
        await handle_telegram_posts(
            bot,
            message,
            lang,
            urls,
            [post for post in posts if post is not None],
        )
        return

    assert _downloader is not None
    status = await message.reply(i18n.t(lang, "status_checking"))

    if len(urls) > 1:
        blocked = quota_exhausted(message.from_user.id, lang)
        if blocked:
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(blocked)
            return
        asyncio.create_task(
            _queue_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status.message_id,
                user_id=message.from_user.id,
                lang=lang,
                urls=urls,
            )
        )
        return

    await show_link_choice(
        bot=bot,
        status=status,
        user_id=message.from_user.id,
        lang=lang,
        url=urls[0],
    )


@router.message(
    F.video | F.animation | F.video_note | F.document | F.audio | F.voice | F.photo
)
async def on_media(message: Message, bot: Bot) -> None:
    """A Telegram video, file or audio: save it and send back a clean copy."""
    if message.from_user is None:
        return
    mark_user_seen(message.from_user.id)
    caption = (message.caption or "").strip()
    caption_command = caption.split()[0].split("@")[0].lower() if caption else ""
    if caption_command == "/announce":
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.reply(i18n.t(lang, "admin_denied"))
            return
        _announce_pending.pop(message.from_user.id, None)
        await start_media_announce(bot, message, lang)
        return
    if caption_command == "/setpremium":
        lang = user_lang(message.from_user.id)
        if (
            _owner_id is None
            or message.from_user.id != _owner_id
            or _premium_settings is None
        ):
            await message.reply(i18n.t(lang, "admin_denied"))
            return
        pieces = caption.split()
        method_key = pieces[2].lower() if len(pieces) == 3 else ""
        if (
            len(pieces) != 3
            or pieces[1].lower() != "qr"
            or method_key not in PAYMENT_METHODS
        ):
            await message.reply(i18n.t(lang, "setpremium_qr_usage"))
            return
        file_id = None
        if message.photo:
            file_id = message.photo[-1].file_id
        elif message.document and (message.document.mime_type or "").startswith(
            "image/"
        ):
            file_id = message.document.file_id
        if not file_id or not _premium_settings.set_qr(method_key, file_id):
            await message.reply(i18n.t(lang, "setpremium_qr_usage"))
            return
        await message.reply(
            i18n.t(
                lang,
                "setpremium_qr_done",
                method=PAYMENT_METHODS[method_key]["label"],
            )
        )
        return
    if caption_command in ("/setcookies", "/delcookies"):
        lang = user_lang(message.from_user.id)
        if _owner_id is None or message.from_user.id != _owner_id:
            await message.reply(i18n.t(lang, "admin_denied"))
            return
        if caption_command == "/setcookies":
            await save_cookies(bot, message, message, lang)
        else:
            await delete_cookies(message, lang)
        return
    if (
        message.from_user is not None
        and not caption_command.startswith("/")
        and premium_pending_fresh(message.from_user.id) is not None
    ):
        await handle_premium_receipt(bot, message, user_lang(message.from_user.id))
        return
    if (
        message.document is not None
        and caption_command != "/save"
        and is_link_file(message.document.file_name or "")
    ):
        await start_link_file(bot, message, user_lang(message.from_user.id))
        return
    if (
        message.chat.type != "private"
        and caption_command != "/save"
        and not _group_auto
    ):
        return
    await start_media_save(
        bot,
        message,
        message,
        user_lang(message.from_user.id),
        message.from_user.id,
    )


@router.callback_query(F.data.startswith("lang:"))
async def on_language(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    code = callback.data.split(":", 1)[1]
    if code not in i18n.LANGS or _notes is None:
        await callback.answer(i18n.t(i18n.DEFAULT, "bad_choice"), show_alert=True)
        return
    _notes.set_language(callback.from_user.id, code)
    await callback.answer(i18n.t(code, "lang_saved"))
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(
            help_text(code), reply_markup=main_keyboard(code)
        )


@router.callback_query(F.data.startswith("mn:"))
async def on_menu(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    action = callback.data.split(":", 1)[1]
    lang = user_lang(callback.from_user.id)
    if action not in MENU_ITEMS:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    if not menu_enabled(action):
        await callback.answer(i18n.t(lang, "feature_off"), show_alert=True)
        return
    await callback.answer()
    message = callback.message
    user_id = callback.from_user.id
    if action == "settings":
        await message.answer(
            settings_text(user_id, lang),
            reply_markup=settings_keyboard(user_id, lang),
        )
    elif action == "usage":
        await show_usage(message, lang, user_id)
    elif action == "history":
        await show_history(message, lang, user_id)
    elif action == "queue":
        await show_queue(message, lang, user_id)
    elif action == "language":
        await message.answer(
            i18n.t(lang, "choose_lang"), reply_markup=language_keyboard()
        )


@router.callback_query(F.data.startswith("op:"))
async def on_options(callback: CallbackQuery, bot: Bot) -> None:
    """Re-open the format choices for a link that was already downloaded."""
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    url = _pending.get(callback.data.split(":", 1)[1])
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    await callback.answer()
    status = await callback.message.answer(i18n.t(lang, "status_checking"))
    await show_link_choice(bot, status, callback.from_user.id, lang, url)


@router.callback_query(F.data.startswith("dt:"))
async def on_details(callback: CallbackQuery, bot: Bot) -> None:
    """Show a link's full details in its own message, leaving the choices alone."""
    assert callback.data is not None and callback.message is not None
    assert _downloader is not None
    lang = user_lang(callback.from_user.id)
    url = _pending.get(callback.data.split(":", 1)[1])
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    await callback.answer()
    status = await callback.message.reply(i18n.t(lang, "status_checking"))
    try:
        info = await _downloader.probe(url)
    except Unsupported as exc:
        log.info("details probe failed for %s: %s", url, exc)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "details_error"))
        return
    except Exception:
        log.exception("details probe error for %s", url)
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(i18n.t(lang, "details_error"))
        return
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            details_text(info, lang), disable_web_page_preview=True
        )


@router.callback_query(F.data.startswith("fw:"))
async def on_forward(callback: CallbackQuery, bot: Bot) -> None:
    """Ask where the delivered file should be sent, when inline mode is off."""
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    token = callback.data.split(":", 1)[1]
    entry = _forward_files.get(token)
    if not entry or not entry[1]:
        await callback.answer(i18n.t(lang, "forward_expired"), show_alert=True)
        return
    await callback.answer()
    _forward_pending[callback.from_user.id] = (token, time.time())
    rows: list[list[InlineKeyboardButton]] = []
    for index, target in enumerate(_forward_targets.get(callback.from_user.id) or []):
        rows.append([button(f"📤 {target}", f"fq:{token}:{index}", "success")])
    markup = InlineKeyboardMarkup(inline_keyboard=rows) if rows else None
    await callback.message.reply(i18n.t(lang, "forward_prompt"), reply_markup=markup)


@router.callback_query(F.data.startswith("fq:"))
async def on_forward_quick(callback: CallbackQuery, bot: Bot) -> None:
    """Send the file to one of the places this user sent files before."""
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    token, index_text = parts[1], parts[2]
    targets = _forward_targets.get(callback.from_user.id) or []
    entry = _forward_files.get(token)
    if (
        not entry
        or not entry[1]
        or not index_text.isdigit()
        or int(index_text) >= len(targets)
    ):
        await callback.answer(i18n.t(lang, "forward_expired"), show_alert=True)
        return
    _forward_pending.pop(callback.from_user.id, None)
    await callback.answer()
    await finish_forward(
        bot, callback.message, callback.from_user.id, token, targets[int(index_text)]
    )


@router.inline_query()
async def on_inline_query(inline_query: InlineQuery) -> None:
    """Answer the 📤 button with the delivered file ready to send to a chat."""
    query = (inline_query.query or "").strip()
    token = query.split(":", 1)[1] if query.startswith("fw:") else query
    entry = _forward_files.get(token)
    results: list = []
    if entry and entry[1]:
        kind, file_id, caption = entry
        result_id = token or "file"
        title = html.unescape(re.sub(r"<[^>]+>", "", caption)).strip()[:60] or "file"
        caption_or_none = caption or None
        if kind == "video":
            results.append(
                InlineQueryResultCachedVideo(
                    id=result_id,
                    video_file_id=file_id,
                    title=title,
                    caption=caption_or_none,
                    parse_mode="HTML",
                )
            )
        elif kind == "audio":
            results.append(
                InlineQueryResultCachedAudio(
                    id=result_id,
                    audio_file_id=file_id,
                    caption=caption_or_none,
                    parse_mode="HTML",
                )
            )
        elif kind == "photo":
            results.append(
                InlineQueryResultCachedPhoto(
                    id=result_id,
                    photo_file_id=file_id,
                    caption=caption_or_none,
                    parse_mode="HTML",
                )
            )
        else:
            results.append(
                InlineQueryResultCachedDocument(
                    id=result_id,
                    document_file_id=file_id,
                    title=title,
                    caption=caption_or_none,
                    parse_mode="HTML",
                )
            )
    with contextlib.suppress(TelegramAPIError):
        await inline_query.answer(results, cache_time=0, is_personal=True)


@router.callback_query(F.data.startswith("rf:"))
async def on_link_retry(callback: CallbackQuery, bot: Bot) -> None:
    """Try a failed link again from its message."""
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    url = _pending.get(callback.data.split(":", 1)[1])
    if not url:
        await callback.answer(i18n.t(lang, "retry_expired"), show_alert=True)
        return
    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return
    await callback.answer(i18n.t(lang, "started"))
    status = callback.message
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(i18n.t(lang, "status_checking"), reply_markup=None)
    await show_link_choice(bot, status, callback.from_user.id, lang, url)


@router.callback_query(F.data.startswith("st:"))
async def on_settings(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    parts = callback.data.split(":")
    user_id = callback.from_user.id
    if len(parts) < 2 or _notes is None:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    kind = parts[1]
    if kind == "p" and len(parts) == 2:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                settings_platforms_text(user_id, lang),
                reply_markup=platform_settings_keyboard(user_id, lang),
            )
        return
    if kind == "back" and len(parts) == 2:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                settings_text(user_id, lang),
                reply_markup=settings_keyboard(user_id, lang),
            )
        return
    if kind in ("p", "pd") and len(parts) == 3 and parts[2] in PLATFORMS:
        platform = parts[2]
        if kind == "pd":
            _notes.clear_platform_quality(user_id, platform)
            await callback.answer(i18n.t(lang, "settings_saved"))
        else:
            await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                platform_quality_prompt_text(user_id, platform, lang),
                reply_markup=platform_quality_keyboard(user_id, platform, lang),
            )
        return
    if (
        kind == "pq"
        and len(parts) == 4
        and parts[2] in PLATFORMS
        and parts[3] in DEFAULT_QUALITIES
    ):
        platform, value = parts[2], parts[3]
        _notes.set_platform_quality(user_id, platform, value)
        await callback.answer(i18n.t(lang, "settings_saved"))
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_text(
                platform_quality_prompt_text(user_id, platform, lang),
                reply_markup=platform_quality_keyboard(user_id, platform, lang),
            )
        return
    if len(parts) != 3:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    value = parts[2]
    if kind == "q" and value in DEFAULT_QUALITIES:
        _notes.set_quality(user_id, value)
    elif kind == "b" and value in BITRATES:
        _notes.set_bitrate(user_id, int(value))
    else:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    await callback.answer(i18n.t(lang, "settings_saved"))
    with contextlib.suppress(TelegramAPIError):
        await callback.message.edit_text(
            settings_text(user_id, lang),
            reply_markup=settings_keyboard(user_id, lang),
        )


@router.callback_query(F.data.startswith("dl:"))
async def on_choice(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 5:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    _, mode, quality, subcode, url_key = parts
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    if mode == "auto":
        mode = "video"
        quality = user_quality(callback.from_user.id, url_platform(url))
    if mode not in ("video", "audio", "m4a", "flac") or quality not in (
        "best",
        "1080",
        "720",
        "360",
    ):
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    if subcode != "none" and (subcode not in SUBTITLE_LANGS or mode != "video"):
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return
    subtitle = None if subcode == "none" else subcode

    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    status = callback.message
    if mode in ("audio", "m4a"):
        await callback.answer()
        title = choice_title(status)
        prompt_key = "m4a_prompt" if mode == "m4a" else "bitrate_prompt"
        prompt = "\n\n".join(
            part
            for part in (
                f"<b>{html.escape(title)}</b>" if title else "",
                i18n.t(lang, prompt_key),
            )
            if part
        )
        markup = (
            m4a_bitrate_keyboard(url_key)
            if mode == "m4a"
            else bitrate_keyboard(url_key, user_bitrate(callback.from_user.id))
        )
        if status.text is not None:
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(prompt, reply_markup=markup)
        else:
            with contextlib.suppress(TelegramAPIError):
                await status.edit_caption(caption=prompt, reply_markup=markup)
        return

    if mode == "flac":
        await callback.answer(i18n.t(lang, "started"))
        title = choice_title(status)
        status_id = await start_progress(bot, status, progress_text(Progress(), lang))
        asyncio.create_task(
            _download_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status_id,
                user_id=callback.from_user.id,
                lang=lang,
                url=url,
                mode="audio",
                quality="best",
                subtitle=None,
                title=title or filename_from_url(url),
                audio_format="flac",
            )
        )
        return

    if subtitle is not None:
        await callback.answer()
        title = choice_title(status)
        prompt = "\n\n".join(
            part
            for part in (
                f"<b>{html.escape(title)}</b>" if title else "",
                i18n.t(lang, "subtitle_prompt"),
            )
            if part
        )
        markup = subtitle_mode_keyboard(subcode, url_key, lang)
        if status.text is not None:
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(prompt, reply_markup=markup)
        else:
            with contextlib.suppress(TelegramAPIError):
                await status.edit_caption(caption=prompt, reply_markup=markup)
        return

    await callback.answer(i18n.t(lang, "started"))
    title = choice_title(status)

    status_id = await start_progress(bot, status, progress_text(Progress(), lang))

    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=callback.from_user.id,
            lang=lang,
            url=url,
            mode=mode,
            quality=quality,
            subtitle=subtitle,
            title=title or filename_from_url(url),
        )
    )


@router.callback_query(F.data.startswith("fv:"))
async def on_retired_favourite(callback: CallbackQuery) -> None:
    """Answer the old ⭐ buttons on files sent before favourites were removed."""
    await callback.answer()


@router.callback_query(F.data.startswith("cp:"))
async def on_compress(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    url_key = callback.data.split(":", 1)[1]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return

    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer(i18n.t(lang, "started"))
    status = callback.message
    title = choice_title(status)
    status_id = await start_progress(bot, status, progress_text(Progress(), lang))
    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=callback.from_user.id,
            lang=lang,
            url=url,
            mode="video",
            quality="best",
            subtitle=None,
            title=title or filename_from_url(url),
            compress=True,
        )
    )


@router.callback_query(F.data.startswith("tn:"))
async def on_thumbnail(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    url_key = callback.data.split(":", 1)[1]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return
    thumbnail = _thumbnails.get(url_key)
    if not thumbnail:
        await callback.answer(i18n.t(lang, "no_thumbnail"), show_alert=True)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer(i18n.t(lang, "started"))
    try:
        data = await fetch_image(thumbnail)
    except Exception:
        log.info("thumbnail download failed for %s", thumbnail)
        data = b""
    if not data:
        await callback.message.reply(i18n.t(lang, "no_thumbnail"))
        return

    title = choice_title(callback.message) or filename_from_url(url)
    caption = i18n.t(lang, "thumbnail_caption", title=html.escape(title[:120]))
    chat_id = callback.message.chat.id
    try:
        sent = await send_with_flood_wait(
            bot.send_photo,
            chat_id,
            BufferedInputFile(data, filename="thumbnail.jpg"),
            caption=caption,
        )
    except TelegramAPIError:
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            BufferedInputFile(data, filename="thumbnail.jpg"),
            caption=caption,
        )
    schedule_auto_delete(bot, chat_id, sent.message_id, lang)
    if _quota is not None:
        _quota.add(callback.from_user.id, len(data))
    if _stats is not None:
        _stats.add_download()
    count_platform_download(url_platform(url))
    count_daily_download()
    await notify_low_quota(bot, chat_id, callback.from_user.id, lang)


@router.callback_query(F.data.startswith("tr:"))
async def on_trim(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    url_key = callback.data.split(":", 1)[1]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer()
    status = callback.message
    title = choice_title(status)
    prompt = "\n\n".join(
        part
        for part in (
            f"<b>{html.escape(title)}</b>" if title else "",
            i18n.t(lang, "trim_prompt"),
        )
        if part
    )
    _trim_waiting[(status.chat.id, callback.from_user.id)] = (url, title, time.time())
    if status.text is not None:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(prompt, reply_markup=None)
    else:
        with contextlib.suppress(TelegramAPIError):
            await status.edit_caption(caption=prompt, reply_markup=None)


@router.callback_query(F.data.startswith("sb:"))
async def on_subtitle_mode(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if (
        len(parts) != 4
        or parts[1] not in ("file", "burn")
        or parts[2] not in SUBTITLE_LANGS
    ):
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    choice, subcode, url_key = parts[1], parts[2], parts[3]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return

    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer(i18n.t(lang, "started"))
    status = callback.message
    title = choice_title(status)
    status_id = await start_progress(bot, status, progress_text(Progress(), lang))

    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=callback.from_user.id,
            lang=lang,
            url=url,
            mode="video",
            quality=user_quality(callback.from_user.id, url_platform(url)),
            subtitle=subcode,
            title=title or filename_from_url(url),
            burn=choice == "burn",
        )
    )


@router.callback_query(F.data == "stop")
async def on_stop(callback: CallbackQuery) -> None:
    assert callback.message is not None
    lang = user_lang(callback.from_user.id)
    cancel = _jobs.get(job_key(callback.message.chat.id, callback.message.message_id))
    if cancel is None:
        await callback.answer(i18n.t(lang, "nothing_to_stop"), show_alert=True)
        return
    cancel.set()
    await callback.answer(i18n.t(lang, "stopping"))


@router.callback_query(F.data.startswith("qs:"))
async def on_queue_stop(callback: CallbackQuery) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    token = callback.data.split(":", 1)[1]
    entry = _slots.find(token) if _slots is not None else None
    if entry is None or entry.stopped:
        await callback.answer(i18n.t(lang, "queue_stop_gone"), show_alert=True)
        return
    is_owner = _owner_id is not None and callback.from_user.id == _owner_id
    if not is_owner and entry.owner != callback.from_user.id:
        await callback.answer(i18n.t(lang, "admin_denied"), show_alert=True)
        return
    _slots.stop(token)
    await callback.answer(i18n.t(lang, "stopping"))


@router.callback_query(F.data.startswith("mb:"))
async def on_bitrate(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 3 or parts[1] not in BITRATES:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    bitrate = int(parts[1])
    url_key = parts[2]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return

    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer(i18n.t(lang, "started"))
    status = callback.message
    title = choice_title(status)

    status_id = await start_progress(bot, status, progress_text(Progress(), lang))

    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=callback.from_user.id,
            lang=lang,
            url=url,
            mode="audio",
            quality="best",
            subtitle=None,
            title=title or filename_from_url(url),
            bitrate=bitrate,
        )
    )


@router.callback_query(F.data.startswith("mb4:"))
async def on_m4a_bitrate(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 3 or parts[1] not in M4A_BITRATES:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    bitrate = int(parts[1])
    url_key = parts[2]
    url = _pending.get(url_key)
    if not url:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return

    blocked = url_blocked_message(callback.from_user.id, lang, url)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        await replace_with_text(bot, callback.message, blocked)
        return

    await callback.answer(i18n.t(lang, "started"))
    status = callback.message
    title = choice_title(status)

    status_id = await start_progress(bot, status, progress_text(Progress(), lang))

    asyncio.create_task(
        _download_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status_id,
            user_id=callback.from_user.id,
            lang=lang,
            url=url,
            mode="audio",
            quality="best",
            subtitle=None,
            title=title or filename_from_url(url),
            bitrate=bitrate,
            audio_format="m4a",
        )
    )


@router.callback_query(F.data.startswith("pl:"))
async def on_playlist(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) not in (3, 4):
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    action, playlist_key = parts[1], parts[2]
    items = _playlists.get(playlist_key)
    if not items:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return

    status = callback.message

    if action == "page":
        try:
            page = int(parts[3]) if len(parts) > 3 else -1
        except ValueError:
            page = -1
        if not 0 <= page < playlist_page_count(items):
            await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
            return
        await callback.answer()
        total = _playlist_totals.get(playlist_key, len(items))
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                playlist_page_text(items, page, total, lang),
                reply_markup=playlist_keyboard(playlist_key, items, lang, page),
                disable_web_page_preview=True,
            )
        return

    if action == "tog":
        try:
            index = int(parts[3]) if len(parts) > 3 else -1
        except ValueError:
            index = -1
        if not 0 <= index < len(items):
            await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
            return
        chosen = _playlist_selected.setdefault(playlist_key, set())
        if index in chosen:
            chosen.discard(index)
        else:
            chosen.add(index)
        await callback.answer()
        page = index // PLAYLIST_PREVIEW
        total = _playlist_totals.get(playlist_key, len(items))
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                playlist_page_text(items, page, total, lang),
                reply_markup=playlist_keyboard(playlist_key, items, lang, page),
                disable_web_page_preview=True,
            )
        return

    if action == "dl":
        chosen = sorted(_playlist_selected.get(playlist_key, set()))
        if not chosen:
            await callback.answer(i18n.t(lang, "nothing_selected"), show_alert=True)
            return
        page = 0
        if len(parts) == 4:
            try:
                page = max(0, int(parts[3]))
            except ValueError:
                page = 0
        selected_items = [items[index] for index in chosen if 0 <= index < len(items)]
        if not selected_items:
            await callback.answer(i18n.t(lang, "nothing_selected"), show_alert=True)
            return
        blocked = urls_blocked_message(
            callback.from_user.id, lang, [url for _, url in selected_items]
        )
        if blocked:
            await callback.answer()
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(blocked, reply_markup=None)
            return
        blocked = quota_exhausted(callback.from_user.id, lang)
        if blocked:
            await callback.answer()
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(blocked, reply_markup=None)
            return
        _playlist_selected.pop(playlist_key, None)
        await callback.answer(i18n.t(lang, "started"))
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                progress_text(
                    Progress(
                        label=i18n.t(
                            lang,
                            "progress_label_initial",
                            total=len(selected_items),
                        )
                    ),
                    lang,
                ),
                reply_markup=None,
            )
        asyncio.create_task(
            _playlist_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status.message_id,
                user_id=callback.from_user.id,
                lang=lang,
                items=selected_items,
            )
        )
        return

    if action == "smp3":
        if not _playlist_selected.get(playlist_key):
            await callback.answer(i18n.t(lang, "nothing_selected"), show_alert=True)
            return
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                i18n.t(lang, "bitrate_prompt"),
                reply_markup=playlist_selected_mp3_keyboard(
                    playlist_key, lang, user_bitrate(callback.from_user.id)
                ),
            )
        return

    if action == "mp3":
        try:
            page = int(parts[3]) if len(parts) > 3 else -1
        except ValueError:
            page = -1
        if not 0 <= page < playlist_page_count(items):
            await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
            return
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                i18n.t(lang, "bitrate_prompt"),
                reply_markup=playlist_mp3_keyboard(
                    playlist_key, page, lang, user_bitrate(callback.from_user.id)
                ),
            )
        return

    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return

    if action == "one" and len(parts) == 4:
        try:
            index = int(parts[3])
        except ValueError:
            index = -1
        if not 0 <= index < len(items):
            await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
            return
        title, url = items[index]
        blocked = url_blocked_message(callback.from_user.id, lang, url)
        if blocked:
            await callback.answer()
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(blocked, reply_markup=None)
            return
        await callback.answer(i18n.t(lang, "started"))
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(progress_text(Progress(), lang), reply_markup=None)
        post = parse_telegram_post_link(url)
        if post is not None:
            asyncio.create_task(
                _start_telegram_posts(
                    bot=bot,
                    chat_id=status.chat.id,
                    status_id=status.message_id,
                    user_id=callback.from_user.id,
                    lang=lang,
                    urls=[url],
                    posts=[post],
                )
            )
            return
        asyncio.create_task(
            _download_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status.message_id,
                user_id=callback.from_user.id,
                lang=lang,
                url=url,
                mode="video",
                quality=user_quality(callback.from_user.id, url_platform(url)),
                subtitle=None,
                title=title,
            )
        )
        return

    if action == "all" and len(parts) in (3, 4):
        page = 0
        if len(parts) == 4:
            try:
                page = max(0, int(parts[3]))
            except ValueError:
                page = 0
        page_items = playlist_page(items, page) or list(items)
        blocked = urls_blocked_message(
            callback.from_user.id, lang, [url for _, url in page_items]
        )
        if blocked:
            await callback.answer()
            with contextlib.suppress(TelegramAPIError):
                await status.edit_text(blocked, reply_markup=None)
            return
        await callback.answer(i18n.t(lang, "started"))
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(
                progress_text(
                    Progress(
                        label=i18n.t(
                            lang, "progress_label_initial", total=len(page_items)
                        )
                    ),
                    lang,
                ),
                reply_markup=None,
            )
        asyncio.create_task(
            _playlist_flow(
                bot=bot,
                chat_id=status.chat.id,
                status_id=status.message_id,
                user_id=callback.from_user.id,
                lang=lang,
                items=list(page_items),
            )
        )
        return

    await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)


@router.callback_query(F.data.startswith("ps:"))
async def on_playlist_selected_mp3(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 3 or parts[1] not in BITRATES:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    bitrate = int(parts[1])
    playlist_key = parts[2]
    items = _playlists.get(playlist_key)
    if not items:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    chosen = sorted(_playlist_selected.get(playlist_key, set()))
    selected_items = [items[index] for index in chosen if 0 <= index < len(items)]
    if not selected_items:
        await callback.answer(i18n.t(lang, "nothing_selected"), show_alert=True)
        return

    status = callback.message
    blocked = urls_blocked_message(
        callback.from_user.id, lang, [url for _, url in selected_items]
    )
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return
    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return

    _playlist_selected.pop(playlist_key, None)
    await callback.answer(i18n.t(lang, "started"))
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            progress_text(
                Progress(
                    label=i18n.t(
                        lang, "progress_label_initial", total=len(selected_items)
                    )
                ),
                lang,
            ),
            reply_markup=None,
        )
    asyncio.create_task(
        _playlist_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=callback.from_user.id,
            lang=lang,
            items=selected_items,
            mode="audio",
            bitrate=bitrate,
        )
    )


@router.callback_query(F.data.startswith("pm:"))
async def on_playlist_mp3(callback: CallbackQuery, bot: Bot) -> None:
    assert callback.data is not None and callback.message is not None
    lang = user_lang(callback.from_user.id)
    blocked = download_blocked_message(callback.from_user.id, lang)
    if blocked:
        await callback.answer(blocked, show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 4 or parts[1] not in BITRATES:
        await callback.answer(i18n.t(lang, "bad_choice"), show_alert=True)
        return

    bitrate = int(parts[1])
    playlist_key = parts[2]
    items = _playlists.get(playlist_key)
    if not items:
        await callback.answer(i18n.t(lang, "expired"), show_alert=True)
        return
    try:
        page = max(0, int(parts[3]))
    except ValueError:
        page = 0
    page_items = playlist_page(items, page) or list(items)

    status = callback.message
    blocked = urls_blocked_message(
        callback.from_user.id, lang, [url for _, url in page_items]
    )
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return
    blocked = quota_exhausted(callback.from_user.id, lang)
    if blocked:
        await callback.answer()
        with contextlib.suppress(TelegramAPIError):
            await status.edit_text(blocked, reply_markup=None)
        return

    await callback.answer(i18n.t(lang, "started"))
    with contextlib.suppress(TelegramAPIError):
        await status.edit_text(
            progress_text(
                Progress(
                    label=i18n.t(lang, "progress_label_initial", total=len(page_items))
                ),
                lang,
            ),
            reply_markup=None,
        )
    asyncio.create_task(
        _playlist_flow(
            bot=bot,
            chat_id=status.chat.id,
            status_id=status.message_id,
            user_id=callback.from_user.id,
            lang=lang,
            items=list(page_items),
            mode="audio",
            bitrate=bitrate,
        )
    )


async def _send_one(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    mode: str,
    workdir: Path,
    progress: Progress,
    quality: str,
    subtitle: str | None,
    title: str,
    bitrate: int = 192,
    stop: threading.Event | None = None,
    burn: bool = False,
    clip: tuple[float, float] | None = None,
    compress: bool = False,
    info: dict | None = None,
    audio_format: str = "mp3",
) -> tuple[int, str]:
    """Download one item and send it to the chat.

    Returns (bytes, subtitle state): "burned", "sent", "missing" or "".
    """
    assert _downloader is not None
    result = await _downloader.fetch(
        url,
        mode,
        workdir,
        progress,
        quality,
        subtitle,
        bitrate,
        stop,
        clip,
        audio_format=audio_format,
    )
    if stop is not None and stop.is_set():
        raise Stopped("stopped by user")
    path = result.media
    burned = False

    if burn and subtitle and result.subtitles and mode != "audio":
        path = await asyncio.to_thread(
            burn_subtitles, path, result.subtitles[0], workdir, progress, stop
        )
        if stop is not None and stop.is_set():
            raise Stopped("stopped by user")
        burned = True

    if compress and mode != "audio" and path.suffix.lower() not in AUDIO_EXT:
        original_size = path.stat().st_size
        progress.stage = "converting"
        path = await asyncio.to_thread(compress_video, path, workdir, stop)
        if info is not None:
            info["original_size"] = original_size
        if stop is not None and stop.is_set():
            raise Stopped("stopped by user")

    progress.stage = "uploading"
    progress.attempt = 0
    size = path.stat().st_size
    log.info("uploading %s (%s) to chat %s", path.name, human_bytes(size), chat_id)

    suffix = path.suffix.lower()
    caption = f"<b>{html.escape(title[:120])}</b>"
    if info is not None and mode == "audio":
        info["audio_format_used"] = suffix.lstrip(".")
    file = FSInputFile(path, filename=path.name)
    timeout = upload_timeout(size)
    forward_key = new_forward_token()
    file_markup = delivery_keyboard(url, lang, forward_key=forward_key)

    if suffix in AUDIO_EXT and suffix != ".flac":
        sent = await send_audio_or_file(
            bot,
            chat_id,
            file,
            caption,
            title=path.stem[:64],
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    elif suffix == ".mp4":
        sent = await send_with_flood_wait(
            bot.send_video,
            chat_id,
            file,
            caption=caption,
            supports_streaming=True,
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    else:
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=file_markup,
        )
    register_forward(forward_key, sent, caption)
    schedule_auto_delete(bot, chat_id, sent.message_id, lang)

    if result.subtitles and subtitle in SUBTITLE_LANGS and not burned:
        sub_caption = i18n.t(
            lang,
            "caption_subs",
            lang=i18n.t(lang, f"subtitle_lang_{subtitle}"),
        )
        for sub in result.subtitles:
            sub_key = new_forward_token()
            sub_sent = await send_with_flood_wait(
                bot.send_document,
                chat_id,
                FSInputFile(sub, filename=sub.name),
                caption=sub_caption,
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[forward_button(sub_key, lang)]]
                ),
            )
            register_forward(sub_key, sub_sent, sub_caption)
            schedule_auto_delete(bot, chat_id, sub_sent.message_id, lang)

    # The file has been delivered — drop it from the server right away.
    for leftover in (path, result.media, *result.subtitles):
        with contextlib.suppress(OSError):
            leftover.unlink(missing_ok=True)

    if not subtitle:
        return size, ""
    if burned:
        return size, "burned"
    return size, "sent" if result.subtitles else "missing"


RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 3
SPLIT_PART_BYTES = 20 * 1024 * 1024


async def _split_video_flow(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    workdir: Path,
    progress: Progress,
    title: str,
    clip: tuple[float, float] | None,
    stop: threading.Event | None,
) -> tuple[int, int]:
    """Download the smallest video, cut it into parts and send every part."""
    assert _downloader is not None
    progress.stage = "starting"
    progress.downloaded = 0
    progress.total = None
    progress.speed = None
    progress.eta = None
    progress.attempt = 0
    progress.label = ""

    result = await _downloader.fetch(
        url, "video", workdir, progress, "best", None, 192, stop, clip, True
    )
    if stop is not None and stop.is_set():
        raise Stopped("stopped by user")

    progress.stage = "converting"
    part_bytes = min(SPLIT_PART_BYTES, max(1024 * 1024, _upload_limit // 2))
    parts = await asyncio.to_thread(
        split_video, result.media, workdir, part_bytes, stop
    )
    total = len(parts)
    sent_bytes = 0

    for index, part in enumerate(parts, 1):
        if stop is not None and stop.is_set():
            raise Stopped("stopped by user")
        progress.label = i18n.t(lang, "part_progress", index=index, total=total)
        progress.stage = "uploading"
        size = part.stat().st_size
        caption = (
            f"<b>{html.escape(title[:100])}</b>\n"
            + i18n.t(lang, "part_caption", index=index, total=total)
        )
        forward_key = new_forward_token()
        sent = await send_with_flood_wait(
            bot.send_video,
            chat_id,
            FSInputFile(part, filename=part.name),
            caption=caption,
            supports_streaming=True,
            request_timeout=upload_timeout(size),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[forward_button(forward_key, lang)]]
            ),
        )
        register_forward(forward_key, sent, caption)
        schedule_auto_delete(bot, chat_id, sent.message_id, lang)
        sent_bytes += size

    return sent_bytes, total


def split_part_bytes() -> int:
    """How big one part may be so every upload stays under the bot's limit."""
    return min(SPLIT_PART_BYTES, max(1024 * 1024, _upload_limit // 2))


def _split_caption(lang: str, name: str, index: int, total: int) -> str:
    safe_name = html.escape(name[:80])
    if total:
        return i18n.t(
            lang, "split_file_caption", name=safe_name, index=index, total=total
        )
    return i18n.t(lang, "split_file_part", name=safe_name, index=index)


async def _send_split_documents(
    bot: Bot,
    chat_id: int,
    lang: str,
    parts: list[Path],
    name: str,
    progress: Progress,
    cancel: threading.Event,
) -> int:
    """Send every byte-range part of one file as a document, in order."""
    total = len(parts)
    sent_bytes = 0
    for index, part in enumerate(parts, 1):
        if cancel.is_set():
            raise Stopped("stopped by user")
        size = part.stat().st_size
        progress.label = i18n.t(lang, "part_progress", index=index, total=total)
        progress.stage = "uploading"
        progress.downloaded = size
        progress.total = size
        caption = _split_caption(lang, name, index, total)
        forward_key = new_forward_token()
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            FSInputFile(part, filename=part.name),
            caption=caption,
            request_timeout=upload_timeout(size),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[forward_button(forward_key, lang)]]
            ),
        )
        register_forward(forward_key, sent, caption)
        schedule_auto_delete(bot, chat_id, sent.message_id, lang)
        sent_bytes += size
        with contextlib.suppress(OSError):
            part.unlink(missing_ok=True)
    return sent_bytes


async def _split_file_flow(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    mode: str,
    bitrate: int,
    workdir: Path,
    progress: Progress,
    cancel: threading.Event,
    audio_format: str = "mp3",
) -> tuple[int, int, str]:
    """Download a non-video file and send it in byte-range parts."""
    assert _downloader is not None
    progress.stage = "starting"
    progress.downloaded = 0
    progress.total = None
    progress.speed = None
    progress.eta = None
    progress.label = ""

    result = await _downloader.fetch(
        url,
        mode,
        workdir,
        progress,
        "best",
        None,
        bitrate,
        cancel,
        None,
        True,
        audio_format,
    )
    if cancel.is_set():
        raise Stopped("stopped by user")
    progress.stage = "converting"
    parts = await asyncio.to_thread(
        split_file, result.media, workdir, split_part_bytes(), cancel
    )
    name = result.media.name
    sent_bytes = await _send_split_documents(
        bot, chat_id, lang, parts, name, progress, cancel
    )
    return sent_bytes, len(parts), name


async def _send_direct_single(
    bot: Bot,
    chat_id: int,
    lang: str,
    path: Path,
    title: str,
    cancel: threading.Event,
    filename: str | None = None,
) -> None:
    """Send a direct-link file that fits in one upload."""
    if cancel.is_set():
        raise Stopped("stopped by user")
    size = path.stat().st_size
    caption = f"<b>{html.escape(title[:120])}</b>"
    display = filename or path.name
    suffix = Path(display).suffix.lower()
    file = FSInputFile(path, filename=display)
    timeout = upload_timeout(size)
    forward_key = new_forward_token()
    forward_markup = InlineKeyboardMarkup(
        inline_keyboard=[[forward_button(forward_key, lang)]]
    )
    if suffix in AUDIO_EXT:
        sent = await send_audio_or_file(
            bot,
            chat_id,
            file,
            caption,
            title=Path(display).stem[:64],
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    elif suffix == ".mp4":
        sent = await send_with_flood_wait(
            bot.send_video,
            chat_id,
            file,
            caption=caption,
            supports_streaming=True,
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    else:
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            file,
            caption=caption,
            request_timeout=timeout,
            reply_markup=forward_markup,
        )
    register_forward(forward_key, sent, caption)
    schedule_auto_delete(bot, chat_id, sent.message_id, lang)


async def _split_direct_flow(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    title: str,
    workdir: Path,
    progress: Progress,
    cancel: threading.Event,
) -> tuple[int, int, str]:
    """Stream a big direct link in chunks and send each part as it fills up.

    Only one part is ever on disk at a time, so the whole file is never stored.
    """
    name = filename_from_url(url) or "download"
    part_bytes = split_part_bytes()
    timeout = httpx.Timeout(30.0, read=300.0)
    sent_bytes = 0
    parts_sent = 0
    total_bytes = 0
    held: tuple[Path, int] | None = None
    index = 0
    target: Path | None = None
    handle = None
    written = 0

    async def flush(path: Path, number: int, total: int) -> None:
        nonlocal sent_bytes, parts_sent
        if cancel.is_set():
            raise Stopped("stopped by user")
        size = path.stat().st_size
        progress.label = (
            i18n.t(lang, "part_progress", index=number, total=total)
            if total
            else ""
        )
        progress.stage = "uploading"
        progress.downloaded = size
        progress.total = size
        caption = _split_caption(lang, name, number, total)
        forward_key = new_forward_token()
        sent = await send_with_flood_wait(
            bot.send_document,
            chat_id,
            FSInputFile(path, filename=path.name),
            caption=caption,
            request_timeout=upload_timeout(size),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[forward_button(forward_key, lang)]]
            ),
        )
        register_forward(forward_key, sent, caption)
        schedule_auto_delete(bot, chat_id, sent.message_id, lang)
        sent_bytes += size
        parts_sent += 1
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)
        progress.label = ""
        progress.stage = "downloading"

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                name = resolve_direct_filename(
                    url,
                    response.headers.get("content-disposition"),
                    response.headers.get("content-type"),
                )
                target = workdir / f"{name}.part-01"
                handle = target.open("wb")
                written = 0
                declared = int(response.headers.get("content-length") or 0)
                expected = (
                    (declared + part_bytes - 1) // part_bytes if declared else 0
                )
                progress.stage = "downloading"
                progress.downloaded = 0
                progress.total = declared or None
                progress.speed = None
                progress.eta = None

                async for chunk in response.aiter_bytes(64 * 1024):
                    if cancel.is_set():
                        raise Stopped("stopped by user")
                    view = memoryview(chunk)
                    offset = 0
                    while offset < len(view):
                        room = part_bytes - written
                        piece = view[offset : offset + room]
                        handle.write(piece)
                        offset += len(piece)
                        written += len(piece)
                        progress.downloaded += len(piece)
                        total_bytes += len(piece)
                        if written >= part_bytes:
                            handle.close()
                            index += 1
                            completed = (target, index)
                            if expected:
                                await flush(completed[0], completed[1], expected)
                            elif held is not None:
                                await flush(held[0], held[1], 0)
                                held = completed
                            else:
                                held = completed
                            target = workdir / f"{name}.part-{index + 1:02d}"
                            handle = target.open("wb")
                            written = 0

                handle.close()
        if written == 0:
            with contextlib.suppress(OSError):
                target.unlink(missing_ok=True)
            current: tuple[Path, int] | None = None
        else:
            index += 1
            current = (target, index)

        finished = [item for item in (held, current) if item is not None]
        total_parts = parts_sent + len(finished)
        if total_parts <= 1 and finished:
            path = finished[0][0]
            progress.stage = "uploading"
            size = path.stat().st_size
            progress.downloaded = size
            progress.total = size
            await _send_direct_single(
                bot, chat_id, lang, path, title, cancel, name
            )
            with contextlib.suppress(OSError):
                path.unlink(missing_ok=True)
            return size, 1, name

        for offset, (path, number) in enumerate(finished):
            is_last = offset == len(finished) - 1
            await flush(path, number, total_parts if is_last else 0)
        return total_bytes, total_parts, name
    finally:
        with contextlib.suppress(Exception):
            handle.close()


async def _send_one_retrying(
    bot: Bot,
    chat_id: int,
    lang: str,
    url: str,
    mode: str,
    workdir: Path,
    progress: Progress,
    quality: str,
    subtitle: str | None,
    title: str,
    bitrate: int = 192,
    stop: threading.Event | None = None,
    burn: bool = False,
    clip: tuple[float, float] | None = None,
    compress: bool = False,
    info: dict | None = None,
    audio_format: str = "mp3",
) -> tuple[int, str]:
    """Run _send_one again up to two more times when it hits an error."""
    last_error: Exception | None = None
    attempt = 1
    flood_waits = 0
    while attempt <= RETRY_ATTEMPTS:
        if stop is not None and stop.is_set():
            raise Stopped("stopped by user")
        progress.attempt = attempt
        progress.max_attempts = RETRY_ATTEMPTS
        try:
            return await _send_one(
                bot,
                chat_id,
                lang,
                url,
                mode,
                workdir,
                progress,
                quality,
                subtitle,
                title,
                bitrate,
                stop,
                burn,
                clip,
                compress,
                info,
                audio_format,
            )
        except (Stopped, TooLarge):
            raise
        except TelegramRetryAfter as exc:
            last_error = exc
            flood_waits += 1
            wait = min(max(float(exc.retry_after), 1.0), 90.0)
            log.info("flood wait %ss for %s (%d)", wait, url, flood_waits)
            if flood_waits > 5:
                break
            await asyncio.sleep(wait)
        except Exception as exc:
            last_error = exc
            log.info(
                "attempt %d/%d failed for %s: %s", attempt, RETRY_ATTEMPTS, url, exc
            )
            if attempt >= RETRY_ATTEMPTS:
                break
            attempt += 1
            progress.stage = "starting"
            progress.downloaded = 0
            progress.total = None
            progress.speed = None
            progress.eta = None
            progress.queue = 0
            await asyncio.sleep(RETRY_DELAY_SECONDS)
    assert last_error is not None
    raise last_error


async def _download_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    url: str,
    mode: str,
    quality: str,
    subtitle: str | None,
    title: str,
    bitrate: int = 192,
    burn: bool = False,
    clip: tuple[float, float] | None = None,
    compress: bool = False,
    audio_format: str = "mp3",
) -> None:
    assert _slots is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    workdir = Path(tempfile.mkdtemp(prefix="tgdl-"))
    pumper = asyncio.create_task(
        pump_progress(bot, chat_id, status_id, progress, lang, stop_keyboard(lang))
    )
    typer = asyncio.create_task(keep_uploading(bot, chat_id))
    final_text = ""
    final_markup: InlineKeyboardMarkup | None = None
    info: dict = {}
    byte_split_name: str | None = None

    try:
        split_parts = 0
        async with _slots.hold(
            progress, user_id, title, cancel, priority=queue_priority(user_id)
        ):
            try:
                size, subs_state = await _send_one_retrying(
                    bot,
                    chat_id,
                    lang,
                    url,
                    mode,
                    workdir,
                    progress,
                    quality,
                    subtitle,
                    title,
                    bitrate,
                    cancel,
                    burn,
                    clip,
                    compress,
                    info,
                    audio_format,
                )
            except TooLarge as exc:
                if exc.direct or is_direct_file(url):
                    size, split_parts, byte_split_name = await _split_direct_flow(
                        bot=bot,
                        chat_id=chat_id,
                        lang=lang,
                        url=url,
                        title=title,
                        workdir=workdir,
                        progress=progress,
                        cancel=cancel,
                    )
                    subs_state = ""
                elif mode != "video":
                    size, split_parts, byte_split_name = await _split_file_flow(
                        bot=bot,
                        chat_id=chat_id,
                        lang=lang,
                        url=url,
                        mode=mode,
                        bitrate=bitrate,
                        workdir=workdir,
                        progress=progress,
                        cancel=cancel,
                        audio_format=audio_format,
                    )
                    subs_state = ""
                else:
                    size, split_parts = await _split_video_flow(
                        bot=bot,
                        chat_id=chat_id,
                        lang=lang,
                        url=url,
                        workdir=workdir,
                        progress=progress,
                        title=title,
                        clip=clip,
                        stop=cancel,
                    )
                    subs_state = ""

        if _quota is not None:
            _quota.add(user_id, size)
        if _stats is not None:
            _stats.add_download()
        count_platform_download(url_platform(url))
        count_daily_download()
        record_download(user_id, url, title)
        await notify_low_quota(bot, chat_id, user_id, lang)

        if compress and info.get("original_size"):
            final_text = i18n.t(
                lang,
                "done_compressed",
                original=human_bytes(info["original_size"]),
                size=human_bytes(size),
            )
        elif byte_split_name and split_parts > 1:
            final_text = i18n.t(
                lang,
                "split_file_done",
                size=human_bytes(size),
                parts=split_parts,
                name=html.escape(byte_split_name),
            )
        elif split_parts:
            final_text = i18n.t(
                lang, "done_split", size=human_bytes(size), parts=split_parts
            )
        else:
            final_text = i18n.t(lang, "done", size=human_bytes(size))
        if mode == "audio":
            used_format = info.get("audio_format_used") or audio_format
            used_key = {
                "m4a": "m4a_used",
                "flac": "flac_used",
            }.get(used_format, "bitrate_used")
            final_text += "\n" + i18n.t(lang, used_key, bitrate=bitrate)
        if subtitle:
            subs_key = {
                "burned": "subs_burned",
                "sent": "subs_sent",
                "missing": "subs_missing",
            }.get(subs_state)
            if subs_key:
                final_text += "\n" + i18n.t(lang, subs_key)

    except Stopped:
        final_text = i18n.t(lang, "stopped_text")
    except TooLarge as exc:
        remember_failed(user_id, url)
        if _stats is not None:
            _stats.add_failed_link()
        final_text = i18n.t(
            lang,
            "too_large",
            best=human_bytes(exc.best_bytes),
            limit=human_bytes(exc.limit_bytes),
        )
        final_markup = retry_keyboard(url, lang)
    except Unsupported as exc:
        remember_failed(user_id, url)
        final_text = i18n.t(
            lang,
            "probe_youtube_signin" if yt_signin_problem(exc) else "unsupported",
        )
        final_markup = retry_keyboard(url, lang)
        if _stats is not None:
            _stats.add_failed_link()
        log.info("download unsupported for %s: %s", url, exc)
    except Exception:
        remember_failed(user_id, url)
        log.exception("download failed for %s", url)
        if _stats is not None:
            _stats.add_failed_link()
        final_text = i18n.t(lang, "error_generic")
        final_markup = retry_keyboard(url, lang)
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        await stop_task(typer)
        shutil.rmtree(workdir, ignore_errors=True)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                if final_markup is None:
                    await bot.edit_message_text(
                        text=final_text, chat_id=chat_id, message_id=status_id
                    )
                else:
                    await bot.edit_message_text(
                        text=final_text,
                        chat_id=chat_id,
                        message_id=status_id,
                        reply_markup=final_markup,
                    )


async def _playlist_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    items: list[tuple[str, str]],
    mode: str = "video",
    bitrate: int = 192,
) -> None:
    assert _slots is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    pumper = asyncio.create_task(
        pump_progress(bot, chat_id, status_id, progress, lang, stop_keyboard(lang))
    )
    typer = asyncio.create_task(keep_uploading(bot, chat_id))
    final_text = ""
    done = 0
    failures: list[str] = []
    total = len(items)
    stopped_by_quota: str | None = None
    stopped_by_button = False

    try:
        for index, (title, url) in enumerate(items, 1):
            if cancel.is_set():
                stopped_by_button = True
                break

            stopped_by_quota = quota_exhausted(user_id, lang)
            if stopped_by_quota:
                break

            clean = re.sub(r"<[^>]+>", "", title).strip() or i18n.t(
                lang, "item_n", n=index
            )
            short = html.escape(clean[:60])
            progress.stage = "starting"
            progress.downloaded = 0
            progress.total = None
            progress.speed = None
            progress.eta = None
            progress.label = i18n.t(
                lang, "progress_label", index=index, total=total, title=short
            )
            quality = (
                user_quality(user_id, url_platform(url)) if mode != "audio" else "best"
            )

            workdir = Path(tempfile.mkdtemp(prefix="tgpl-"))
            try:
                async with _slots.hold(
                    progress, user_id, clean, cancel, priority=queue_priority(user_id)
                ):
                    size, _ = await _send_one_retrying(
                        bot,
                        chat_id,
                        lang,
                        url,
                        mode,
                        workdir,
                        progress,
                        quality,
                        None,
                        title,
                        bitrate=bitrate,
                        stop=cancel,
                    )
                if _quota is not None:
                    _quota.add(user_id, size)
                if _stats is not None:
                    _stats.add_download()
                count_platform_download(url_platform(url))
                count_daily_download()
                record_download(user_id, url, title)
                await notify_low_quota(bot, chat_id, user_id, lang)
                done += 1
            except Stopped:
                stopped_by_button = True
                break
            except TooLarge:
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failures.append(i18n.t(lang, "fail_too_large", n=index, title=short))
            except Unsupported as exc:
                log.info("playlist item unsupported %s: %s", url, exc)
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failures.append(i18n.t(lang, "fail_unsupported", n=index, title=short))
            except Exception:
                log.exception("playlist item failed: %s", url)
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failures.append(i18n.t(lang, "fail_error", n=index, title=short))
            finally:
                shutil.rmtree(workdir, ignore_errors=True)

        if stopped_by_button:
            final_text = i18n.t(lang, "stopped_text")
        else:
            header = i18n.t(
                lang,
                "playlist_stopped" if stopped_by_quota else "playlist_done",
                done=done,
                total=total,
            )
            final_text = summary_text(
                lang,
                header,
                [(i18n.t(lang, "playlist_failures"), failures)],
                stopped_by_quota or "",
            )
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        await stop_task(typer)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=final_text, chat_id=chat_id, message_id=status_id
                )


async def _queue_gallery_item(
    bot: Bot,
    chat_id: int,
    progress: Progress,
    user_id: int,
    lang: str,
    url: str,
    cancel: threading.Event,
) -> int:
    """Download one link of a batch with gallery-dl; returns the bytes sent."""
    assert _gallery is not None and _slots is not None
    workdir = Path(tempfile.mkdtemp(prefix="tgqgal-"))
    sent_bytes = 0
    try:
        async with _slots.hold(
            progress, user_id, url, cancel, priority=queue_priority(user_id)
        ):
            progress.stage = "downloading"
            progress.downloaded = 0
            progress.total = None
            files = await asyncio.to_thread(_gallery.download, url, workdir, cancel)
            if cancel.is_set():
                raise Stopped("stopped by user")
            files = [path for path in files if path.exists()]
            if not files:
                raise Unsupported("nothing was downloaded")
            title = filename_from_url(url) or url
            total_files = len(files)
            for number, path in enumerate(files, 1):
                if cancel.is_set():
                    raise Stopped("stopped by user")
                blocked = quota_exhausted(user_id, lang)
                if blocked:
                    break
                progress.label = i18n.t(
                    lang, "gallery_progress", index=number, total=total_files
                )
                size = path.stat().st_size
                progress.stage = "uploading"
                progress.downloaded = size
                progress.total = size
                await _send_gallery_file(
                    bot, chat_id, lang, title, number, total_files, path,
                    workdir, progress, cancel,
                )
                if _quota is not None:
                    _quota.add(user_id, size)
                if _stats is not None:
                    _stats.add_download()
                count_platform_download(url_platform(url))
                count_daily_download()
                await notify_low_quota(bot, chat_id, user_id, lang)
                sent_bytes += size
                with contextlib.suppress(OSError):
                    path.unlink(missing_ok=True)
    except gallery.GalleryStopped as exc:
        raise Stopped("stopped by user") from exc
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    return sent_bytes


async def pump_batch_progress(
    bot: Bot,
    chat_id: int,
    message_id: int,
    progress: Progress,
    lang: str,
    states: list[dict],
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Keep the batch checklist message alive while the links run."""
    last = ""
    while True:
        text = batch_text(states, progress, lang)
        if text != last:
            last = text
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=text,
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=reply_markup,
                )
        await asyncio.sleep(3)


def batch_text(states: list[dict], progress: Progress, lang: str) -> str:
    total = len(states)
    done = sum(
        1 for item in states if item["state"] in ("done", "failed", "skipped")
    )
    marks = {
        "pending": "•",
        "running": "⏳",
        "done": "✅",
        "failed": "❌",
        "skipped": "⏭",
    }
    lines = [i18n.t(lang, "batch_header", done=done, total=total), ""]
    if total <= BATCH_VISIBLE:
        numbers = list(range(1, total + 1))
    else:
        active = next(
            (i for i, item in enumerate(states, 1) if item["state"] == "running"),
            min(done + 1, total),
        )
        start = max(1, min(active - BATCH_VISIBLE // 2, total - BATCH_VISIBLE + 1))
        numbers = list(range(start, start + BATCH_VISIBLE))
        if start > 1:
            lines.append(i18n.t(lang, "batch_more", count=start - 1))
    for number in numbers:
        item = states[number - 1]
        line = f"{marks[item['state']]} {number}. {item['title']}"
        if item["state"] == "skipped":
            line += " — " + i18n.t(lang, "batch_skipped")
        if item["state"] == "running":
            if progress.queue > 0:
                detail = i18n.t(lang, "queue_waiting", position=progress.queue)
            else:
                detail = queue_detail(progress, lang)
            line += f"\n   {detail}"
        lines.append(line)
    if total > BATCH_VISIBLE and numbers and numbers[-1] < total:
        lines.append(i18n.t(lang, "batch_more", count=total - numbers[-1]))
    text = "\n".join(lines)
    if len(text) <= 3900:
        return text
    # Cut whole rows so an HTML entity in an escaped title is never split.
    kept: list[str] = []
    used = 0
    for line in lines:
        extra = len(line) + (1 if kept else 0)
        if used + extra > 3800:
            break
        kept.append(line)
        used += extra
    dropped = len(lines) - len(kept)
    if dropped > 0:
        kept.append(i18n.t(lang, "batch_more", count=dropped))
    return "\n".join(kept)[:3900]


SUMMARY_LIMIT = 3500


def summary_text(
    lang: str,
    header: str,
    blocks: list[tuple[str, list[str]]],
    footer: str = "",
) -> str:
    """An end-of-run summary, trimmed so it always fits in one Telegram message."""
    lines = [header]
    used = len(header)
    dropped = 0
    for title, rows in blocks:
        if not rows:
            continue
        if used + len(title) + 2 > SUMMARY_LIMIT:
            dropped += len(rows)
            continue
        lines += ["", title]
        used += len(title) + 2
        for row in rows:
            if used + len(row) + 1 > SUMMARY_LIMIT:
                dropped += 1
                continue
            lines.append(row)
            used += len(row) + 1
    if dropped:
        lines.append(i18n.t(lang, "summary_more", count=dropped))
    if footer:
        lines += ["", footer]
    return "\n".join(lines)


async def _queue_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    urls: list[str],
) -> None:
    """Download every link of one message in order, in a single status message."""
    assert _slots is not None and _downloader is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    states: list[dict] = [
        {
            "state": "pending",
            "title": html.escape(url if len(url) <= 60 else url[:57] + "…"),
        }
        for url in urls
    ]
    pumper = asyncio.create_task(
        pump_batch_progress(
            bot, chat_id, status_id, progress, lang, states, stop_keyboard(lang)
        )
    )
    typer = asyncio.create_task(keep_uploading(bot, chat_id))
    final_text = ""
    done = 0
    sent: list[str] = []
    failed: list[str] = []
    skipped: list[str] = []
    total = len(urls)
    stopped_by_quota: str | None = None
    stopped_by_button = False

    def reset_progress(label: str) -> None:
        progress.stage = "starting"
        progress.downloaded = 0
        progress.total = None
        progress.speed = None
        progress.eta = None
        progress.label = label

    try:
        for index, url in enumerate(urls, 1):
            if cancel.is_set():
                stopped_by_button = True
                break

            stopped_by_quota = quota_exhausted(user_id, lang)
            if stopped_by_quota:
                break

            short_url = url if len(url) <= 60 else url[:57] + "…"
            shown_url = html.escape(short_url)
            item_state = states[index - 1]
            if downloaded_today(user_id, url):
                item_state["state"] = "skipped"
                item_state["title"] = shown_url
                skipped.append(f"{index}. {shown_url}")
                continue
            item_state["state"] = "running"
            item_state["title"] = shown_url
            reset_progress(
                i18n.t(
                    lang, "progress_label", index=index, total=total, title=shown_url
                )
            )

            try:
                info = await _downloader.probe(url)
            except Exception as exc:
                unsupported = isinstance(exc, Unsupported)
                if unsupported:
                    log.info("queue item unsupported %s: %s", url, exc)
                else:
                    log.exception("queue item probe failed: %s", url)
                if await gallery_can_read(url):
                    try:
                        await _queue_gallery_item(
                            bot, chat_id, progress, user_id, lang, url, cancel
                        )
                    except Stopped:
                        stopped_by_button = True
                        break
                    except (gallery.GalleryError, Unsupported) as gallery_exc:
                        log.info("queue gallery failed %s: %s", url, gallery_exc)
                    except Exception:
                        log.exception("queue gallery error for %s", url)
                    else:
                        gallery_title = html.escape(
                            (filename_from_url(url) or url)[:60]
                        )
                        record_download(
                            user_id, url, filename_from_url(url) or url
                        )
                        done += 1
                        item_state["state"] = "done"
                        item_state["title"] = gallery_title
                        sent.append(f"{index}. {gallery_title}")
                        continue
                item_state["state"] = "failed"
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(
                    i18n.t(
                        lang,
                        "fail_unsupported" if unsupported else "fail_error",
                        n=index,
                        title=shown_url,
                    )
                )
                continue

            if info.is_playlist:
                item_state["state"] = "failed"
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(
                    i18n.t(lang, "fail_unsupported", n=index, title=shown_url)
                )
                continue

            if info.duration and info.duration > MAX_VIDEO_SECONDS:
                item_state["state"] = "failed"
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(
                    i18n.t(
                        lang,
                        "fail_too_long",
                        n=index,
                        title=html.escape(info.title[:60]),
                    )
                )
                continue

            short_title = html.escape(info.title[:60])
            item_state["title"] = short_title
            reset_progress(
                i18n.t(
                    lang, "progress_label", index=index, total=total, title=short_title
                )
            )

            workdir = Path(tempfile.mkdtemp(prefix="tgq-"))
            try:
                async with _slots.hold(
                    progress,
                    user_id,
                    info.title,
                    cancel,
                    priority=queue_priority(user_id),
                ):
                    size, _ = await _send_one(
                        bot,
                        chat_id,
                        lang,
                        url,
                        "video",
                        workdir,
                        progress,
                        user_quality(user_id, url_platform(url)),
                        None,
                        info.title,
                        stop=cancel,
                    )
                if _quota is not None:
                    _quota.add(user_id, size)
                if _stats is not None:
                    _stats.add_download()
                count_platform_download(url_platform(url))
                count_daily_download()
                record_download(user_id, url, info.title)
                await notify_low_quota(bot, chat_id, user_id, lang)
                done += 1
                item_state["state"] = "done"
                sent.append(f"{index}. {short_title}")
            except Stopped:
                stopped_by_button = True
                break
            except TooLarge:
                item_state["state"] = "failed"
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(i18n.t(lang, "fail_too_large", n=index, title=short_title))
            except Unsupported as exc:
                item_state["state"] = "failed"
                log.info("queue item unsupported %s: %s", url, exc)
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(
                    i18n.t(lang, "fail_unsupported", n=index, title=short_title)
                )
            except Exception:
                item_state["state"] = "failed"
                log.exception("queue item failed: %s", url)
                if _stats is not None:
                    _stats.add_failed_link()
                remember_failed(user_id, url)
                failed.append(i18n.t(lang, "fail_error", n=index, title=short_title))
            finally:
                shutil.rmtree(workdir, ignore_errors=True)

        if stopped_by_button:
            final_text = i18n.t(lang, "stopped_text")
        else:
            header = i18n.t(
                lang,
                "queue_stopped" if stopped_by_quota else "queue_done",
                done=done,
                total=total,
            )
            final_text = summary_text(
                lang,
                header,
                [
                    (i18n.t(lang, "queue_sent_header"), sent),
                    (i18n.t(lang, "queue_failed_header"), failed),
                    (
                        i18n.t(lang, "queue_skipped_header", count=len(skipped)),
                        skipped,
                    ),
                ],
                stopped_by_quota or "",
            )
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        await stop_task(typer)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=final_text, chat_id=chat_id, message_id=status_id
                )


async def _media_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_id: int,
    lang: str,
    file_id: str,
    file_name: str,
    kind: str,
) -> None:
    """Download a Telegram media file and send it back as a fresh copy."""
    assert _slots is not None
    progress = Progress()
    cancel = threading.Event()
    key = job_key(chat_id, status_id)
    _jobs[key] = cancel
    workdir = Path(tempfile.mkdtemp(prefix="tgmedia-"))
    pumper = asyncio.create_task(
        pump_progress(bot, chat_id, status_id, progress, lang, stop_keyboard(lang))
    )
    final_text = ""

    try:
        async with _slots.hold(
            progress, user_id, file_name, cancel, priority=queue_priority(user_id)
        ):
            path = workdir / media_filename(file_name, kind)
            remote = await bot.get_file(file_id)
            if not remote.file_path:
                raise RuntimeError("Telegram returned no file path")
            progress.stage = "downloading"
            progress.total = remote.file_size
            url = bot.session.api.file_url(bot.token, remote.file_path)
            stream = bot.session.stream_content(
                url=url,
                timeout=7200,
                chunk_size=512 * 1024,
                raise_for_status=True,
            )
            try:
                with path.open("wb") as handle:
                    async for chunk in stream:
                        if cancel.is_set():
                            raise Stopped("stopped by user")
                        handle.write(chunk)
                        progress.downloaded += len(chunk)
            finally:
                await stream.aclose()
            if cancel.is_set():
                raise Stopped("stopped by user")
            if not path.exists() or path.stat().st_size == 0:
                raise RuntimeError("downloaded file is empty")
            size = path.stat().st_size
            log.info(
                "uploading %s (%s) to chat %s",
                path.name,
                human_bytes(size),
                chat_id,
            )

            progress.stage = "uploading"
            progress.downloaded = size
            progress.total = size
            if size > _upload_limit:
                progress.stage = "converting"
                parts = await asyncio.to_thread(
                    split_file, path, workdir, split_part_bytes(), cancel
                )
                await _send_split_documents(
                    bot, chat_id, lang, parts, path.name, progress, cancel
                )
                split_parts = len(parts)
            else:
                split_parts = 0
                timeout = upload_timeout(size)
                caption = (
                    f"<b>{html.escape(path.name[:120])}</b>\n"
                    + i18n.t(lang, "media_saved", size=human_bytes(size))
                )
                file = FSInputFile(path, filename=path.name)
                forward_key = new_forward_token()
                forward_markup = InlineKeyboardMarkup(
                    inline_keyboard=[[forward_button(forward_key, lang)]]
                )
                if kind in ("video", "animation"):
                    sent = await send_with_flood_wait(
                        bot.send_video,
                        chat_id,
                        file,
                        caption=caption,
                        supports_streaming=True,
                        request_timeout=timeout,
                        reply_markup=forward_markup,
                    )
                elif kind in ("audio", "voice"):
                    sent = await send_audio_or_file(
                        bot,
                        chat_id,
                        file,
                        caption,
                        title=path.stem[:64],
                        request_timeout=timeout,
                        reply_markup=forward_markup,
                    )
                else:
                    sent = await send_with_flood_wait(
                        bot.send_document,
                        chat_id,
                        file,
                        caption=caption,
                        request_timeout=timeout,
                        reply_markup=forward_markup,
                    )
                register_forward(forward_key, sent, caption)
                schedule_auto_delete(bot, chat_id, sent.message_id, lang)

        if _quota is not None:
            _quota.add(user_id, size)
        if _stats is not None:
            _stats.add_download()
        count_platform_download("telegram")
        count_daily_download()
        await notify_low_quota(bot, chat_id, user_id, lang)
        if split_parts > 1:
            final_text = i18n.t(
                lang,
                "split_file_done",
                size=human_bytes(size),
                parts=split_parts,
                name=html.escape(path.name),
            )
        else:
            final_text = i18n.t(lang, "media_saved", size=human_bytes(size))
    except Stopped:
        final_text = i18n.t(lang, "stopped_text")
    except Exception:
        log.exception("saving Telegram media failed")
        final_text = i18n.t(lang, "error_generic")
    finally:
        _jobs.pop(key, None)
        await stop_task(pumper)
        shutil.rmtree(workdir, ignore_errors=True)
        if final_text:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=final_text, chat_id=chat_id, message_id=status_id
                )


ANNOUNCE_PAUSE_SECONDS = 0.25
MAX_ANNOUNCE_MEDIA_BYTES = 20 * 1024 * 1024


async def _announce_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_ids: list[int],
    text: str,
    lang: str,
) -> None:
    """Send the owner's message to each user, resting a little between sends."""
    sent = 0
    failed = 0
    total = len(user_ids)

    for index, user_id in enumerate(user_ids, 1):
        try:
            await send_with_flood_wait(
                bot.send_message, user_id, text, parse_mode=None
            )
            sent += 1
        except TelegramAPIError:
            failed += 1

        if index % 10 == 0 or index == total:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=i18n.t(lang, "announce_progress", done=index, total=total),
                    chat_id=chat_id,
                    message_id=status_id,
                )
        await asyncio.sleep(ANNOUNCE_PAUSE_SECONDS)

    final_text = i18n.t(lang, "announce_done", sent=sent, total=total)
    if failed:
        final_text += "\n" + i18n.t(lang, "announce_failed", failed=failed)
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text=final_text, chat_id=chat_id, message_id=status_id
        )


async def _announce_media_flow(
    bot: Bot,
    chat_id: int,
    status_id: int,
    user_ids: list[int],
    kind: str,
    file_id: str,
    caption: str,
    lang: str,
) -> None:
    """Send one photo or video to each user, resting a little between sends."""
    sent = 0
    failed = 0
    total = len(user_ids)

    for index, user_id in enumerate(user_ids, 1):
        try:
            if kind == "photo":
                await send_with_flood_wait(
                    bot.send_photo,
                    user_id,
                    file_id,
                    caption=caption or None,
                    parse_mode=None,
                )
            else:
                await send_with_flood_wait(
                    bot.send_video,
                    user_id,
                    file_id,
                    caption=caption or None,
                    supports_streaming=True,
                    parse_mode=None,
                )
            sent += 1
        except TelegramAPIError:
            failed += 1

        if index % 10 == 0 or index == total:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    text=i18n.t(lang, "announce_progress", done=index, total=total),
                    chat_id=chat_id,
                    message_id=status_id,
                )
        await asyncio.sleep(ANNOUNCE_PAUSE_SECONDS)

    final_text = i18n.t(lang, "announce_done", sent=sent, total=total)
    if failed:
        final_text += "\n" + i18n.t(lang, "announce_failed", failed=failed)
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text=final_text, chat_id=chat_id, message_id=status_id
        )


# ------------------------------------------------------------------------ main


LOGO_FILES = (".freemilk/icon.png", "logo.jpg", "logo.png")


async def report_error(bot: Bot, event: ErrorEvent) -> bool:
    """Tell the user something went wrong instead of leaving them waiting."""
    log.error(
        "update failed: %r", event.exception, exc_info=event.exception
    )
    update = event.update
    callback = update.callback_query
    message = update.message
    chat_id: int | None = None
    user_id: int | None = None
    if callback is not None:
        if callback.from_user is not None:
            user_id = callback.from_user.id
        with contextlib.suppress(TelegramAPIError):
            await callback.answer()
        if callback.message is not None:
            chat_id = callback.message.chat.id
    elif message is not None:
        chat_id = message.chat.id
        if message.from_user is not None:
            user_id = message.from_user.id
    if chat_id is None:
        return True
    lang = user_lang(user_id) if user_id is not None else i18n.DEFAULT
    with contextlib.suppress(TelegramAPIError):
        await send_with_flood_wait(
            bot.send_message, chat_id, i18n.t(lang, "whoops_error")
        )
    return True


async def set_bot_logo(
    token: str, api_base_url: str | None, logo_files: tuple[str, ...] = LOGO_FILES
) -> None:
    """Give the bot this project's logo as its Telegram profile photo."""
    logo = next((Path(name) for name in logo_files if Path(name).is_file()), None)
    if logo is None:
        return
    workdir = Path(tempfile.mkdtemp(prefix="tglogo-"))
    try:
        source = logo
        if logo.suffix.lower() not in (".jpg", ".jpeg"):
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                log.info("logo needs ffmpeg to become a JPG; skipping bot photo")
                return
            target = workdir / "logo.jpg"
            cmd = [
                ffmpeg,
                "-y",
                "-i",
                str(logo),
                "-vf",
                "scale=640:640:force_original_aspect_ratio=decrease,"
                "pad=640:640:(ow-iw)/2:(oh-ih)/2:color=0x071a3a",
                "-frames:v",
                "1",
                str(target),
            ]
            result = await asyncio.to_thread(
                subprocess.run, cmd, capture_output=True, timeout=60
            )
            if result.returncode != 0 or not target.is_file():
                log.info("logo conversion failed: %s", result.stderr[-200:])
                return
            source = target
        base = (api_base_url or "https://api.telegram.org").rstrip("/")
        url = f"{base}/bot{token}/setMyProfilePhoto"
        payload = {"photo": json.dumps({"type": "static", "photo": "attach://logo"})}
        with source.open("rb") as handle:
            files = {"logo": ("logo.jpg", handle, "image/jpeg")}
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(url, data=payload, files=files)
        if response.status_code == 200 and response.json().get("ok"):
            log.info("bot profile photo set from %s", logo)
        else:
            log.info("bot profile photo not changed: %s", response.text[:200])
    except Exception:
        log.exception("setting the bot profile photo failed")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


class NotesMiddleware(BaseMiddleware):
    """Loads the user's data from their chat note before handling an update."""

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user is not None and _notes is not None:
            with contextlib.suppress(Exception):
                await _notes.ensure(user.id)
        return await handler(event, data)


BOT_COMMANDS = (
    "start",
    "help",
    "search",
    "settings",
    "queue",
    "usage",
    "premium",
    "redeem",
    "platforms",
    "mypayments",
    "history",
    "invite",
    "follow",
    "following",
    "tglogin",
    "tgchats",
    "language",
    "retry",
    "export",
    "feedback",
    "clear",
)


def bot_commands(lang: str) -> list[BotCommand]:
    """The command menu shown in Telegram, in the given language."""
    return [
        BotCommand(command=name, description=i18n.t(lang, f"cmd_{name}"))
        for name in BOT_COMMANDS
    ]


def web_jobs_data() -> dict:
    """Downloads running right now and the ones still waiting for a slot."""
    running = []
    waiting = []
    if _slots is not None:
        active, queued = _slots.snapshot()
        for entry in active:
            percent = entry.progress.percent
            running.append(
                {
                    "owner": entry.owner,
                    "title": entry.title[:60],
                    "stage": entry.progress.stage,
                    "percent": round(percent) if percent is not None else None,
                }
            )
        for entry in queued:
            waiting.append({"owner": entry.owner, "title": entry.title[:60]})
    return {"running": running, "waiting": waiting}


def web_admin_state() -> dict:
    """Everything the web admin panel shows, as plain JSON data."""
    stats_data = _stats.read() if _stats is not None else None
    memory = memory_free()
    app_memory = process_memory_mb()
    growth = _growth.recent(7) if _growth is not None else []
    revenue = (
        [
            {"date": row["date"], "Ks": row["Ks"], "USDT": row["USDT"]}
            for row in _growth.recent(30)
        ]
        if _growth is not None
        else []
    )
    platforms = []
    if _platform_stats is not None:
        platforms = [
            {"key": key, "name": PLATFORMS.get(key, key), "count": count}
            for key, count in _platform_stats.items()
        ]
    pending = []
    for token, request in list(_premium_requests.items()):
        plan = PLANS.get(str(request.get("plan", "")))
        method_key = str(request.get("method", ""))
        method = PAYMENT_METHODS.get(method_key)
        try:
            percent = int(request.get("percent", 0) or 0)
        except (TypeError, ValueError):
            percent = 0
        if percent <= 0:
            percent = 0
        if plan is not None:
            quote = agreed_quote(request, plan, percent or None)
            plan_name = str(quote.get("plan_name") or plan.name)
            days = quote.get("days")
            if isinstance(days, bool) or not isinstance(days, int):
                days = plan.days
            price = str(quote.get("price") or "")
            if not price:
                price = premium_price(plan, method_key, percent or None)
        else:
            plan_name = str(request.get("plan", ""))
            days = 0
            price = str(request.get("price", ""))
        pending.append(
            {
                "token": token,
                "user_id": request.get("user_id"),
                "plan": plan_name,
                "days": days,
                "method": method["label"] if method is not None else method_key,
                "promo": str(request.get("promo", "")),
                "percent": percent,
                "slip": str(request.get("slip", "")),
                "price": price,
            }
        )
    subs = []
    if _subs is not None:
        for user_id, plan, until in _subs.active_list():
            subs.append(
                {
                    "user_id": user_id,
                    "plan": plan.key,
                    "plan_name": plan.name,
                    "plan_days": plan.days,
                    "until": until,
                }
            )
    promos = _promos.items() if _promos is not None else []
    try:
        cookies_present = _cookies_path.exists()
        cookies_size = _cookies_path.stat().st_size if cookies_present else 0
    except OSError:
        cookies_present = False
        cookies_size = 0
    railway = (
        _railway_billing.snapshot()
        if _railway_billing is not None
        else {"configured": False, "ok": False}
    )
    if _railway_billing is not None and _railway_billing.stale():
        with contextlib.suppress(RuntimeError):
            task = asyncio.create_task(_railway_billing.refresh())
            _background_tasks.add(task)
            task.add_done_callback(_background_tasks.discard)
    return {
        "stats": (
            {
                "downloads": stats_data.downloads,
                "users": stats_data.users,
                "failed_links": stats_data.failed_links,
            }
            if stats_data is not None
            else {"downloads": 0, "users": 0, "failed_links": 0}
        ),
        "memory": list(memory) if memory is not None else None,
        "memory_info": (
            {
                "total_mb": round(memory[1]),
                "free_mb": round(memory[0]),
                "used_mb": round(memory[1] - memory[0]),
                "app_mb": round(app_memory) if app_memory is not None else None,
            }
            if memory is not None
            else None
        ),
        "growth": growth,
        "revenue": revenue,
        "platforms": platforms,
        "jobs": web_jobs_data(),
        "download_limit": effective_download_limit(),
        "download_limit_configured": _slots.limit if _slots is not None else 1,
        "uptime_seconds": (
            int(time.time() - _started_at) if _started_at else 0
        ),
        "payment_methods": [
            {
                "key": key,
                "label": method["label"],
                "account": method["account"],
                "has_qr": (
                    bool(_premium_settings.qr(key))
                    if _premium_settings is not None
                    else False
                ),
            }
            for key, method in PAYMENT_METHODS.items()
        ],
        "cookies": {"present": cookies_present, "size": cookies_size},
        "railway": railway,
        "platform_catalog": [
            {"key": key, "label": label} for key, label in PLATFORMS.items()
        ],
        "plan_platforms": {
            key: sorted(keys) for key, keys in PLAN_PLATFORMS.items()
        },
        "bans": _bans.list_ids() if _bans is not None else [],
        "payments": {
            "summary": _payments.summary() if _payments is not None else None,
            "recent": _payments.recent(100) if _payments is not None else [],
            "pending": pending,
        },
        "subs": subs,
        "promos": promos,
        "gift_codes": _gifts.items() if _gifts is not None else [],
        "feedback": _feedback.items() if _feedback is not None else [],
        "reply_templates": (
            _reply_templates.items() if _reply_templates is not None else []
        ),
        "promo_usage": _payments.promo_stats() if _payments is not None else [],
        "plans": [
            {
                "key": plan.key,
                "name": plan.name,
                "days": plan.days,
                "month_limit": plan.month_limit,
                "price_ks": plan.price_ks,
                "price_usdt": plan.price_usdt,
                "enabled": plan.enabled,
            }
            for plan in PLANS.values()
        ],
        "free_limit": (
            _premium_settings.free_limit if _premium_settings is not None else None
        ),
        "bot_settings": {
            "maintenance": _maintenance,
            "group_auto": _group_auto,
            "autodelete_minutes": _autodelete_minutes,
            "trial_days": trial_days(),
            "invite_bonus": invite_bonus(),
            "error_alert": _error_alert,
            "error_alert_last": (
                _bot_settings.error_alert_last if _bot_settings is not None else ""
            ),
        },
        "referral_rewards": _milestones.rewards() if _milestones is not None else [],
        "menu_buttons": {name: menu_enabled(name) for name in MENU_ITEMS},
        "log_counts": (
            _log_buffer.counts()
            if _log_buffer is not None
            else {"errors": 0, "warnings": 0}
        ),
    }


async def web_set_plan(key: str, changes: dict) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if key not in PLANS:
        return False, "Unknown plan"
    plan = _premium_settings.set_plan(key, **changes)
    if plan is None:
        return False, "Invalid value"
    return True, f"{plan.name} saved"


async def web_plan_add(
    key: str,
    name: str,
    days: int,
    month_limit: int | None,
    price_ks: int,
    price_usdt: str,
) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    cleaned_key = clean_plan_key(key)
    if not cleaned_key:
        return False, "Key must be 1-20 letters, numbers, _ or - (not free)"
    if cleaned_key in PLANS:
        return False, "A plan with this key already exists"
    if not clean_plan_name(name):
        return False, "Name must be 1-32 plain characters"
    if days <= 0 or days > 3650:
        return False, "Days must be between 1 and 3650"
    if month_limit is not None and month_limit < 0:
        return False, "Monthly limit must be 0 or more"
    if price_ks <= 0:
        return False, "Ks price must be 1 or more"
    if usdt_text(price_usdt) is None:
        return False, "USDT price must be a positive number"
    plan = _premium_settings.add_plan(
        cleaned_key, name, days, month_limit, price_ks, price_usdt
    )
    if plan is None:
        return False, "Could not add the plan"
    return True, f"{plan.name} added"


async def web_plan_del(key: str) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if key not in PLANS:
        return False, "Unknown plan"
    pending = sum(
        1
        for request in _premium_requests.values()
        if str(request.get("plan", "")) == key
    )
    if pending:
        return (
            False,
            f"{pending} pending payment request(s) use this plan — approve or reject them first",
        )
    if _subs is not None:
        active = sum(1 for _uid, plan, _until in _subs.active_list() if plan.key == key)
        if active:
            return (
                False,
                f"{active} active subscriber(s) still on this plan — turn it off instead",
            )
    if not _premium_settings.remove_plan(key):
        return False, "Could not remove the plan"
    return True, f"Plan {key} removed"


async def web_set_free_limit(limit: int) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if limit < 0:
        return False, "Limit must be 0 or more"
    _premium_settings.set_free_limit(limit)
    return True, "Free limit saved"


async def web_promo_add(
    code: str, percent: int, uses: int = 0, days: int = 0
) -> tuple[bool, str]:
    if _promos is None:
        return False, "Promo codes are not loaded"
    if uses < 0 or days < 0:
        return False, "Uses and days must be 0 or more"
    if days > MAX_PROMO_DAYS:
        return False, f"Days must be between 0 and {MAX_PROMO_DAYS}"
    expires = ""
    if days:
        expires = (myanmar_now().date() + timedelta(days=days)).isoformat()
    saved = _promos.set(code, percent, uses or None, expires)
    if saved is None:
        return False, "Code or percent is invalid"
    return True, f"Promo code {saved} saved"


async def web_promo_edit(
    code: str, remaining: int | None, expires: str
) -> tuple[bool, str]:
    if _promos is None:
        return False, "Promo codes are not loaded"
    if remaining is not None and remaining < 0:
        return False, "Remaining uses cannot be negative"
    text = expires.strip()
    if text:
        try:
            text = datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
        except ValueError:
            return False, "Expiry date must be YYYY-MM-DD"
    if not _promos.edit(code, remaining, text):
        return False, "Promo code not found"
    return True, f"Promo code {code.strip().upper()} updated"


async def web_promo_del(code: str) -> tuple[bool, str]:
    if _promos is None:
        return False, "Promo codes are not loaded"
    if not _promos.remove(code):
        return False, "Promo code not found"
    return True, "Promo code removed"


async def web_gift_add(
    code: str,
    days: int,
    plan: str,
    uses: int | None = None,
    expires: str = "",
) -> tuple[bool, str]:
    if _gifts is None:
        return False, "Gift codes are not loaded"
    cleaned = clean_gift_code(code)
    if not cleaned:
        return False, "Code must be 1-32 letters, numbers, _ or -"
    plan_key = str(plan or "").strip().lower()
    if plan_key not in GIFT_PLAN_CHOICES or plan_key not in PLANS:
        return False, "Plan must be premium or vip"
    if days < 1 or days > MAX_GIFT_DAYS:
        return False, f"Days must be between 1 and {MAX_GIFT_DAYS}"
    if uses is not None and uses < 1:
        return False, "Uses must be 1 or more"
    text = str(expires or "").strip()
    if text:
        try:
            text = datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
        except ValueError:
            return False, "Expiry date must be YYYY-MM-DD"
    if _gifts.lookup(cleaned) is not None:
        return False, "A gift code with this code already exists"
    saved = _gifts.add(cleaned, days, plan_key, uses, text)
    if saved is None:
        return False, "Could not add the gift code"
    return True, f"Gift code {saved} saved"


async def web_gift_edit(
    code: str,
    days: int,
    plan: str,
    remaining: int | None,
    expires: str,
) -> tuple[bool, str]:
    if _gifts is None:
        return False, "Gift codes are not loaded"
    if days < 1 or days > MAX_GIFT_DAYS:
        return False, f"Days must be between 1 and {MAX_GIFT_DAYS}"
    plan_key = str(plan or "").strip().lower()
    if plan_key not in GIFT_PLAN_CHOICES or plan_key not in PLANS:
        return False, "Plan must be premium or vip"
    if remaining is not None and remaining < 0:
        return False, "Remaining uses cannot be negative"
    text = str(expires or "").strip()
    if text:
        try:
            text = datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
        except ValueError:
            return False, "Expiry date must be YYYY-MM-DD"
    if not _gifts.edit(code, days, plan_key, remaining, text):
        return False, "Gift code not found or invalid"
    return True, f"Gift code {clean_gift_code(code)} updated"


async def web_gift_del(code: str) -> tuple[bool, str]:
    if _gifts is None:
        return False, "Gift codes are not loaded"
    if not _gifts.remove(code):
        return False, "Gift code not found"
    return True, "Gift code removed"


async def web_decide_payment(
    token: str, action: str, reason: str = ""
) -> tuple[bool, str]:
    if _bot is None:
        return False, "Bot is not ready"
    reason = reason.strip()
    if action == "no" and not reason:
        return False, "Rejection reason is required"
    kind, until = await apply_payment_decision(_bot, token, action, reason)
    if kind == "expired":
        return False, "Request is no longer pending"
    if kind == "ok":
        return True, f"Approved until {myanmar_date_text(until)}"
    return True, "Rejected and reason sent"


async def web_payments_csv() -> str:
    """Every approved payment as CSV text, same columns as /subhistory export."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["user_id", "plan", "days", "method", "amount", "time"])
    if _payments is not None:
        for entry in _payments.entries():
            writer.writerow(
                [
                    entry.get("user_id", ""),
                    entry.get("plan", ""),
                    entry.get("days", ""),
                    entry.get("method", ""),
                    payment_amount_text(entry),
                    entry.get("at", ""),
                ]
            )
    return out.getvalue()


MAX_SLIP_BYTES = 20 * 1024 * 1024


def _slip_mime(file_path: str) -> str:
    suffix = Path(str(file_path)).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".pdf": "application/pdf",
        ".mp4": "video/mp4",
    }.get(suffix, "application/octet-stream")


async def web_payment_slip(file_id: str) -> tuple[bytes, str] | None:
    """The image or file of one payment slip the bot received."""
    if _bot is None:
        return None
    wanted = str(file_id or "").strip()
    known = {
        str(request.get("slip", ""))
        for request in _premium_requests.values()
        if request.get("slip")
    }
    if _payments is not None:
        known.update(
            str(entry.get("slip", ""))
            for entry in _payments.recent(500)
            if entry.get("slip")
        )
    if not wanted or wanted not in known:
        return None
    try:
        remote = await _bot.get_file(wanted)
        if not remote.file_path:
            return None
        if remote.file_size and remote.file_size > MAX_SLIP_BYTES:
            return None
        url = _bot.session.api.file_url(_bot.token, remote.file_path)
        stream = _bot.session.stream_content(
            url=url,
            timeout=60,
            chunk_size=64 * 1024,
            raise_for_status=True,
        )
        chunks: list[bytes] = []
        size = 0
        try:
            async for chunk in stream:
                size += len(chunk)
                if size > MAX_SLIP_BYTES:
                    return None
                chunks.append(chunk)
        finally:
            with contextlib.suppress(Exception):
                await stream.aclose()
    except Exception:
        log.exception("payment slip download failed")
        return None
    data = b"".join(chunks)
    if not data:
        return None
    return data, _slip_mime(remote.file_path)


async def web_user_info(user_id: int) -> dict | None:
    """What the panel shows about one user, or None when nothing is known."""
    if _notes is not None:
        await _notes.ensure(user_id)
    plan = active_subscription(user_id)
    usage, max_count = usage_with_limits(user_id)
    banned = _bans.is_banned(user_id) if _bans is not None else False
    known = _stats is not None and user_id in set(_stats.user_ids())
    override = (
        _quota_overrides.get(user_id) if _quota_overrides is not None else None
    )
    trial_claimed = _trials.claimed(user_id) if _trials is not None else False
    language = _notes.language(user_id) if _notes is not None else None
    quality = _notes.quality(user_id) if _notes is not None else None
    bitrate = _notes.bitrate(user_id) if _notes is not None else None
    platform_defaults = _notes.platform_quality(user_id) if _notes is not None else {}
    platform_defaults = {
        key: value
        for key, value in platform_defaults.items()
        if key in PLATFORMS and value in DEFAULT_QUALITIES
    }
    saved = bool(
        language or quality or bitrate is not None or platform_defaults
    )
    if not saved and _notes is not None:
        saved = bool(
            _notes.recent(user_id)
            or _notes.follows(user_id)
        )
    if (
        not known
        and plan is None
        and usage.count == 0
        and not banned
        and override is None
        and not trial_claimed
        and not saved
    ):
        return None
    return {
        "user_id": user_id,
        "plan": plan[0].key if plan is not None else "free",
        "plan_name": plan[0].name if plan is not None else None,
        "until": plan[1] if plan is not None else None,
        "usage_count": usage.count,
        "bytes_used": usage.bytes_used,
        "limit": max_count,
        "remaining": usage.remaining_count if max_count is not None else None,
        "banned": banned,
        "known": known,
        "language": language if language in i18n.LANGS else i18n.DEFAULT,
        "quality": (
            quality if quality in ("360", "720", "1080", "best") else "best"
        ),
        "bitrate": bitrate if bitrate is not None else 192,
        "platform_quality": platform_defaults,
        "trial_claimed": trial_claimed,
        "quota_override": override,
    }


async def web_grant_sub(user_id: int, days: int, plan: str) -> tuple[bool, str]:
    if _subs is None:
        return False, "Subscriptions are not loaded"
    if plan not in PLANS:
        return False, "Unknown plan"
    if days <= 0 or days > 3650:
        return False, "Days must be between 1 and 3650"
    until = _subs.grant(user_id, plan, days)
    return True, f"{PLANS[plan].name} until {myanmar_date_text(until)}"


async def web_extend_sub(user_id: int, days: int) -> tuple[bool, str]:
    """Add days to an active subscriber's current plan and tell them."""
    if _subs is None:
        return False, "Subscriptions are not loaded"
    if days <= 0 or days > 3650:
        return False, "Days must be between 1 and 3650"
    active = _subs.active(user_id)
    if active is None:
        return False, "This user has no active subscription"
    plan, _remaining_until = active
    until = _subs.grant(user_id, plan.key, days)
    await ensure_user_notes(user_id)
    if _bot is not None:
        try:
            await send_with_flood_wait(
                _bot.send_message,
                user_id,
                i18n.t(
                    user_lang(user_id),
                    "subscription_extended",
                    plan=html.escape(plan.name),
                    days=days,
                    until=myanmar_date_text(until),
                ),
            )
        except TelegramAPIError:
            log.info("could not notify user %s about extended subscription", user_id)
    return True, (
        f"{plan.name} extended by {days} days — until {myanmar_date_text(until)}"
    )


async def web_remove_sub(user_id: int) -> tuple[bool, str]:
    if _subs is None or not _subs.remove(user_id):
        return False, "This user has no subscription"
    return True, "Subscription removed"


async def web_ban_user(user_id: int) -> tuple[bool, str]:
    if _bans is None:
        return False, "Bans are not loaded"
    _bans.add(user_id)
    return True, f"User {user_id} banned"


async def web_unban_user(user_id: int) -> tuple[bool, str]:
    if _bans is None:
        return False, "Bans are not loaded"
    if not _bans.remove(user_id):
        return False, "User is not banned"
    return True, f"User {user_id} unbanned"


async def web_set_user_settings(user_id: int, changes: dict) -> tuple[bool, str]:
    """Change one user's language, default quality or MP3 bitrate."""
    if _notes is None:
        return False, "User notes are not loaded"
    if user_id <= 0:
        return False, "user_id must be a whole number"
    language = changes.get("language")
    quality = changes.get("quality")
    bitrate_text = changes.get("bitrate")
    updates = 0
    if language is not None:
        if str(language).strip() not in i18n.LANGS:
            return False, "language must be my or en"
        updates += 1
    if quality is not None:
        if str(quality).strip() not in ("360", "720", "1080", "best"):
            return False, "quality must be 360, 720, 1080 or best"
        updates += 1
    bitrate: int | None = None
    if bitrate_text is not None:
        try:
            number = int(str(bitrate_text).strip())
        except ValueError:
            return False, "bitrate must be 128, 192 or 320"
        if number not in (128, 192, 320):
            return False, "bitrate must be 128, 192 or 320"
        bitrate = number
        updates += 1
    if not updates:
        return False, "Nothing to change"
    await _notes.ensure(user_id)
    if language is not None:
        _notes.set_language(user_id, str(language).strip())
    if quality is not None:
        _notes.set_quality(user_id, str(quality).strip())
    if bitrate is not None:
        _notes.set_bitrate(user_id, bitrate)
    return True, "User settings saved"


async def web_set_user_quota(user_id: int, count: int | None) -> tuple[bool, str]:
    """Give one user a personal monthly download limit, or remove it."""
    if _quota_overrides is None:
        return False, "Quota overrides are not loaded"
    if user_id <= 0:
        return False, "user_id must be a whole number"
    if count is None:
        if not _quota_overrides.remove(user_id):
            return False, "This user has no quota override"
        return True, "Quota override removed"
    if count <= 0:
        return False, "count must be a whole number"
    _quota_overrides.set(user_id, count)
    return True, f"Quota override set to {count}"


async def web_reset_usage(user_id: int) -> tuple[bool, str]:
    """Zero one user's downloads for this month."""
    if _quota is None:
        return False, "Quota is not loaded"
    if user_id <= 0:
        return False, "user_id must be a whole number"
    _quota.reset(user_id)
    return True, "Monthly usage reset"


async def web_reset_trial(user_id: int) -> tuple[bool, str]:
    """Let one user take the free Premium trial again."""
    if _trials is None:
        return False, "Trials are not loaded"
    if user_id <= 0:
        return False, "user_id must be a whole number"
    if _trials.reset(user_id):
        return True, "Free trial allowed again"
    return True, "Free trial was not used"


async def web_clear_user(user_id: int) -> tuple[bool, str]:
    """Erase one user's saved history and follows."""
    if _notes is None:
        return False, "User notes are not loaded"
    if user_id <= 0:
        return False, "user_id must be a whole number"
    await _notes.ensure(user_id)
    removed = _notes.clear(user_id, "all")
    total = sum(removed.values())
    if not total:
        return True, "Nothing saved to clear"
    return True, (
        f"Cleared {total} saved item(s): history {removed.get('history', 0)}, "
        f"follows {removed.get('follows', 0)}"
    )


async def web_set_payment(key: str, account: str) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    method = _premium_settings.set_payment(key, account)
    if method is None:
        return False, "Unknown method or empty account"
    return True, f"{method['label']} saved"


async def web_set_qr(method_key: str, data_url: str) -> tuple[bool, str]:
    """Upload a payment QR image: get its Telegram file id and save it."""
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if method_key not in PAYMENT_METHODS:
        return False, "Unknown payment method"
    if _bot is None or _owner_id is None:
        return False, "Bot is not ready"
    raw = str(data_url or "").strip()
    if raw.startswith("data:"):
        header, _, raw = raw.partition(",")
        if not header.startswith("data:image/"):
            return False, "Only image files are allowed"
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, binascii.Error):
        return False, "Invalid image data"
    if not data:
        return False, "Invalid image data"
    if len(data) > 5 * 1024 * 1024:
        return False, "Image is too large"
    try:
        sent = await send_with_flood_wait(
            _bot.send_photo,
            _owner_id,
            BufferedInputFile(data, filename="qr.png"),
            disable_notification=True,
        )
    except TelegramAPIError:
        log.exception("sending QR to Telegram failed")
        return False, "Telegram rejected the QR image"
    if not sent.photo:
        return False, "Telegram rejected the QR image"
    if not _premium_settings.set_qr(method_key, sent.photo[-1].file_id):
        return False, "Could not save the QR image"
    with contextlib.suppress(TelegramAPIError):
        await _bot.delete_message(_owner_id, sent.message_id)
    label = PAYMENT_METHODS[method_key]["label"]
    return True, f"QR saved for {label}"


async def web_del_qr(method_key: str) -> tuple[bool, str]:
    """Remove a payment method's QR image."""
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if method_key not in PAYMENT_METHODS:
        return False, "Unknown payment method"
    if not _premium_settings.clear_qr(method_key):
        return False, "This method has no QR image"
    label = PAYMENT_METHODS[method_key]["label"]
    return True, f"QR removed for {label}"


async def web_set_cookies(text: str) -> tuple[bool, str]:
    """Save cookies.txt from the admin panel and use it right away."""
    content = str(text or "")
    if not content.strip():
        return False, "Cookies file is empty"
    if len(content.encode("utf-8")) > 2 * 1024 * 1024:
        return False, "Cookies file is too large"
    try:
        _cookies_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = _cookies_path.with_suffix(_cookies_path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(_cookies_path)
    except OSError:
        log.exception("saving cookies failed")
        return False, "Could not save cookies"
    if _downloader is not None:
        _downloader.set_cookies_file(str(_cookies_path))
    if _gallery is not None:
        _gallery.set_cookies_file(str(_cookies_path))
    return True, "Cookies saved"


async def web_del_cookies() -> tuple[bool, str]:
    """Remove cookies.txt and stop using it."""
    if not _cookies_path.exists():
        return False, "No cookies file"
    try:
        _cookies_path.unlink()
    except OSError:
        log.exception("deleting cookies failed")
        return False, "Could not delete cookies"
    if _downloader is not None:
        _downloader.set_cookies_file(None)
    if _gallery is not None:
        _gallery.set_cookies_file(None)
    return True, "Cookies deleted"


async def web_set_platforms(key: str, keys: list[str]) -> tuple[bool, str]:
    if _premium_settings is None:
        return False, "Premium settings are not loaded"
    if key not in PLAN_PLATFORMS:
        return False, "Unknown plan"
    chosen = _premium_settings.set_platforms(key, keys)
    if chosen is None:
        return False, "Unknown platform"
    return True, f"Platforms saved for {plan_display_name(key, 'en')}"


async def web_set_bot_settings(changes: dict) -> tuple[bool, str]:
    """Save the panel's maintenance, group auto, autodelete, trial and invite values."""
    if _bot_settings is None:
        return False, "Bot settings are not loaded"
    updates: dict[str, object] = {}
    for name in ("maintenance", "group_auto", "error_alert"):
        if name in changes:
            value = changes[name]
            if not isinstance(value, bool):
                return False, f"{name} must be true or false"
            updates[name] = value
    for name in ("autodelete_minutes", "trial_days", "invite_bonus"):
        if name in changes:
            value = changes[name]
            if isinstance(value, bool):
                return False, f"{name} must be a whole number"
            try:
                number = int(str(value).strip())
            except (TypeError, ValueError):
                return False, f"{name} must be a whole number"
            if number < 0:
                return False, f"{name} must be 0 or more"
            if name == "autodelete_minutes" and number > MAX_AUTODELETE_MINUTES:
                return (
                    False,
                    f"{name} must be between 0 and {MAX_AUTODELETE_MINUTES}",
                )
            if name == "trial_days" and number > MAX_TRIAL_DAYS:
                return False, f"{name} must be between 0 and {MAX_TRIAL_DAYS}"
            if name == "invite_bonus" and number > MAX_INVITE_BONUS:
                return False, f"{name} must be between 0 and {MAX_INVITE_BONUS}"
            updates[name] = number
    if not updates:
        return False, "Nothing to change"
    was_error_alert = _error_alert
    _bot_settings.update(**updates)
    apply_bot_settings()
    if "error_alert" in updates and updates["error_alert"] != was_error_alert:
        reset_error_alert_state()
    return True, "Bot settings saved"


async def web_milestone_add(invites: int, days: int, plan: str) -> tuple[bool, str]:
    """Add one referral milestone reward."""
    if _milestones is None:
        return False, "Referral milestones are not loaded"
    if invites < 1:
        return False, "Invite count must be 1 or more"
    if days < 1 or days > 3650:
        return False, "Days must be between 1 and 3650"
    plan_key = str(plan).strip().lower()
    if plan_key not in PLAN_CHOICES or plan_key not in PLANS:
        return False, "Plan must be premium or vip"
    if not _milestones.add(invites, days, plan_key):
        return False, "This invite count already has a reward"
    if _bot is not None and _stats is not None:
        asyncio.create_task(_apply_all_referral_milestones())
    return True, f"Reward added for {invites} invites"


async def web_milestone_del(invites: int) -> tuple[bool, str]:
    """Remove one configured referral milestone reward."""
    if _milestones is None:
        return False, "Referral milestones are not loaded"
    if invites < 1:
        return False, "Invite count must be 1 or more"
    if not _milestones.remove(invites):
        return False, "No reward for this invite count"
    return True, f"Reward for {invites} invites removed"


async def web_set_menu_buttons(changes: dict) -> tuple[bool, str]:
    """Switch the user menu buttons (and their commands) on or off."""
    if _menus is None:
        return False, "Menu settings are not loaded"
    parsed: dict[str, bool] = {}
    for name in MENU_ITEMS:
        if name in changes:
            value = changes[name]
            if not isinstance(value, bool):
                return False, f"{name} must be true or false"
            parsed[name] = value
    if not parsed:
        return False, "Nothing to change"
    for name, value in parsed.items():
        _menus.set(name, value)
    return True, "Menu buttons saved"


def web_texts() -> dict:
    """Every user-facing text with its current and edited state."""
    items = []
    for key in i18n.keys():
        items.append(
            {
                "key": key,
                "my": i18n.current_text("my", key),
                "en": i18n.current_text("en", key),
                "edited_my": i18n.is_edited("my", key),
                "edited_en": i18n.is_edited("en", key),
            }
        )
    return {"texts": items}


def text_fields(text: str) -> set[str] | None:
    """The {placeholder} names a text uses, or None when its braces are broken."""
    fields: set[str] = set()
    try:
        for _literal, field, _spec, _conv in string.Formatter().parse(text):
            if field is None:
                continue
            name = field.split(".", 1)[0].split("[", 1)[0]
            if not name.isidentifier():
                return None
            fields.add(name)
    except ValueError:
        return None
    return fields


async def web_save_text(key: str, my: str, en: str) -> tuple[bool, str]:
    """Save the panel's Myanmar and English wording for one text key."""
    if _texts is None:
        return False, "Texts are not loaded"
    if key not in set(i18n.keys()):
        return False, "Unknown text"
    allowed = (text_fields(i18n.default_text("my", key)) or set()) | (
        text_fields(i18n.default_text("en", key)) or set()
    )
    for lang, value in (("my", my), ("en", en)):
        if not str(value).strip():
            continue
        fields = text_fields(str(value))
        if fields is None:
            return False, f"{lang} has a broken {{placeholder}}"
        unknown = sorted(fields - allowed)
        if unknown:
            return False, f"{lang} uses unknown placeholder {{{unknown[0]}}}"
        if len(str(value).strip()) > MAX_TEXT_OVERRIDE:
            return (
                False,
                f"{lang} is too long ({MAX_TEXT_OVERRIDE} characters max)",
            )
    _texts.save(key, my, en)
    return True, f"Text {key} saved"


async def web_reset_text(key: str, lang: str = "") -> tuple[bool, str]:
    """Put one text key (or one language of it) back to its built-in wording."""
    if _texts is None:
        return False, "Texts are not loaded"
    if key not in set(i18n.keys()):
        return False, "Unknown text"
    code = str(lang).strip().lower()
    if code and code not in i18n.LANGS:
        return False, "lang must be my or en"
    if not _texts.reset(key, code or None):
        return True, "Already the default text"
    return True, "Default text restored"


def web_logs() -> dict:
    """Recent warnings and errors kept in memory for the panel."""
    if _log_buffer is None:
        return {"entries": [], "counts": {"errors": 0, "warnings": 0}}
    return {"entries": _log_buffer.entries(100), "counts": _log_buffer.counts()}


async def web_feedback_reply(feedback_id: str, text: str) -> tuple[bool, str]:
    """Send the owner's reply to the user who wrote one feedback message."""
    if _feedback is None or _bot is None:
        return False, "Feedback inbox is not ready"
    entry = _feedback.get(feedback_id)
    if entry is None:
        return False, "Message not found"
    body = str(text or "").strip()
    if not body:
        return False, "Reply text is required"
    target = int(entry.get("user_id", 0) or 0)
    if target <= 0:
        return False, "Message has no user to answer"
    await ensure_user_notes(target)
    try:
        await send_with_flood_wait(
            _bot.send_message,
            target,
            i18n.t(
                user_lang(target),
                "reply_to_user",
                text=html.escape(body[:3000]),
            ),
        )
    except TelegramAPIError:
        return False, "Could not deliver — the user may have blocked the bot"
    if not _feedback.mark_replied(feedback_id):
        return False, "Message not found"
    return True, "Reply sent"


async def web_feedback_delete(feedback_id: str) -> tuple[bool, str]:
    """Remove one feedback message from the inbox."""
    if _feedback is None:
        return False, "Feedback inbox is not loaded"
    if not _feedback.remove(feedback_id):
        return False, "Message not found"
    return True, "Feedback message deleted"


async def web_template_add(name: str, text: str) -> tuple[bool, str]:
    """Save one quick reply template for answering feedback."""
    if _reply_templates is None:
        return False, "Quick replies are not loaded"
    label = str(name or "").strip()
    body = str(text or "").strip()
    if not label:
        return False, "Template name is required"
    if not body:
        return False, "Template text is required"
    if _reply_templates.add(label, body) is None:
        return False, "Quick reply list is full"
    return True, "Quick reply template saved"


async def web_template_del(template_id: str) -> tuple[bool, str]:
    """Remove one quick reply template."""
    if _reply_templates is None:
        return False, "Quick replies are not loaded"
    if not _reply_templates.remove(template_id):
        return False, "Template not found"
    return True, "Template deleted"


def web_jobs() -> dict:
    """The small payload the panel polls for live jobs and broadcast state."""
    return {
        "jobs": web_jobs_data(),
        "uptime_seconds": int(time.time() - _started_at) if _started_at else 0,
        "announce": dict(_announce_state),
        "schedule": _schedule.get() if _schedule is not None else None,
    }


async def web_railway() -> dict:
    """Fetch a fresh Railway credit balance for the panel."""
    if _railway_billing is None:
        return {"configured": False, "ok": False}
    return await _railway_billing.refresh(force=True)


async def _upload_announce_media(
    kind: str, data_url: str
) -> tuple[bool, str, str]:
    """Send a broadcast photo/video to the owner chat to get its file id.

    Returns (ok, file_id, error_message).
    """
    if _bot is None or _owner_id is None:
        return False, "", "Bot is not ready"
    if kind not in ("photo", "video"):
        return False, "", "Unsupported media kind"
    raw = str(data_url or "").strip()
    if raw.startswith("data:"):
        header, _, raw = raw.partition(",")
        prefix = "data:image/" if kind == "photo" else "data:video/"
        if not header.startswith(prefix):
            return (
                False,
                "",
                "Only image files are allowed"
                if kind == "photo"
                else "Only video files are allowed",
            )
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, binascii.Error):
        return False, "", "Invalid file data"
    if not data:
        return False, "", "Invalid file data"
    if len(data) > MAX_ANNOUNCE_MEDIA_BYTES:
        return False, "", "File is too large"
    try:
        if kind == "photo":
            sent = await send_with_flood_wait(
                _bot.send_photo,
                _owner_id,
                BufferedInputFile(data, filename="announce.jpg"),
                disable_notification=True,
            )
        else:
            sent = await send_with_flood_wait(
                _bot.send_video,
                _owner_id,
                BufferedInputFile(data, filename="announce.mp4"),
                disable_notification=True,
            )
    except TelegramAPIError:
        log.exception("sending broadcast %s to Telegram failed", kind)
        return False, "", "Telegram rejected the file"
    if kind == "photo":
        file_id = sent.photo[-1].file_id if sent.photo else ""
    else:
        file_id = sent.video.file_id if sent.video else ""
    if not file_id:
        return False, "", "Telegram rejected the file"
    with contextlib.suppress(TelegramAPIError):
        await _bot.delete_message(_owner_id, sent.message_id)
    return True, file_id, ""


async def _web_announce_flow(
    user_ids: list[int], text: str, kind: str = "", file_id: str = ""
) -> None:
    assert _bot is not None
    sent = 0
    failed = 0
    try:
        for user_id in user_ids:
            try:
                if kind == "photo" and file_id:
                    await send_with_flood_wait(
                        _bot.send_photo,
                        user_id,
                        file_id,
                        caption=text or None,
                        parse_mode=None,
                    )
                elif kind == "video" and file_id:
                    await send_with_flood_wait(
                        _bot.send_video,
                        user_id,
                        file_id,
                        caption=text or None,
                        supports_streaming=True,
                        parse_mode=None,
                    )
                else:
                    await send_with_flood_wait(
                        _bot.send_message, user_id, text, parse_mode=None
                    )
                sent += 1
                _announce_state["sent"] = sent
            except TelegramAPIError:
                failed += 1
                _announce_state["failed"] = failed
            await asyncio.sleep(ANNOUNCE_PAUSE_SECONDS)
    finally:
        _announce_state.update(
            running=False, sent=sent, failed=failed, total=len(user_ids)
        )


async def _start_broadcast(
    text: str, kind: str = "", file_id: str = ""
) -> tuple[bool, str]:
    """Start sending one text or photo/video broadcast to every known user."""
    if _bot is None:
        return False, "Bot is not ready"
    caption = text.strip()
    media_kind = kind if file_id and kind in ("photo", "video") else ""
    if not media_kind and not caption:
        return False, "Message is empty"
    if media_kind and len(caption) > 1024:
        return False, "Caption is too long (1024 characters max)"
    if not media_kind and len(caption) > 4096:
        return False, "Message is too long (4096 characters max)"
    if _announce_state.get("running"):
        return False, "A broadcast is already running"
    user_ids = _stats.user_ids() if _stats is not None else []
    if not user_ids:
        return False, "No users to send to"
    _announce_state.update(
        running=True,
        sent=0,
        failed=0,
        total=len(user_ids),
        kind=media_kind or "text",
        at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    asyncio.create_task(_web_announce_flow(user_ids, caption, media_kind, file_id))
    return True, f"Sending to {len(user_ids)} user(s)"


async def web_announce(
    text: str, kind: str = "", data_url: str = ""
) -> tuple[bool, str]:
    """Broadcast text, or a photo/video with an optional caption, to every user."""
    if _bot is None:
        return False, "Bot is not ready"
    file_id = ""
    media_kind = ""
    if str(data_url or "").strip():
        if _announce_state.get("running"):
            return False, "A broadcast is already running"
        media_kind = str(kind or "")
        ok, file_id, error = await _upload_announce_media(media_kind, data_url)
        if not ok:
            return False, error
    return await _start_broadcast(str(text or ""), media_kind, file_id)


async def web_schedule(
    text: str, due: str, kind: str = "", data_url: str = ""
) -> tuple[bool, str]:
    """Keep one broadcast message for the given Myanmar-time moment."""
    if _schedule is None:
        return False, "Schedule store is not loaded"
    message = text.strip()
    has_media = bool(str(data_url or "").strip())
    if not has_media and not message:
        return False, "Message is empty"
    if has_media and len(message) > 1024:
        return False, "Caption is too long (1024 characters max)"
    if not has_media and len(message) > 4096:
        return False, "Message is too long (4096 characters max)"
    try:
        moment = datetime.fromisoformat(str(due).strip())
    except ValueError:
        return False, "Invalid date and time"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=MYANMAR_TZ)
    moment = moment.astimezone(MYANMAR_TZ)
    media_kind = ""
    file_id = ""
    if has_media:
        media_kind = str(kind or "")
        ok, file_id, error = await _upload_announce_media(media_kind, data_url)
        if not ok:
            return False, error
    _schedule.set(message, moment.isoformat(timespec="seconds"), media_kind, file_id)
    return True, "Scheduled for " + moment.strftime("%Y-%m-%d %H:%M")


async def web_cancel_schedule() -> tuple[bool, str]:
    if _schedule is None:
        return False, "Schedule store is not loaded"
    if not _schedule.clear():
        return False, "No scheduled message"
    return True, "Scheduled message removed"


async def fire_scheduled_broadcast(bot: Bot) -> bool:
    """Start the scheduled broadcast once its due time has arrived."""
    if _schedule is None or _bot is None:
        return False
    pending = _schedule.get()
    if not pending or _announce_state.get("running"):
        return False
    try:
        due = datetime.fromisoformat(pending["due"])
    except ValueError:
        _schedule.clear()
        return False
    if due.tzinfo is None:
        due = due.replace(tzinfo=MYANMAR_TZ)
    if due > myanmar_now():
        return False
    text = pending["text"]
    kind = str(pending.get("kind", ""))
    file_id = str(pending.get("file_id", ""))
    _schedule.clear()
    if not file_id and not text.strip():
        return False
    ok, message = await _start_broadcast(text, kind, file_id)
    if not ok:
        log.info("scheduled broadcast not sent: %s", message)
    return ok


SCHEDULE_CHECK_SECONDS = 20


async def _schedule_loop(bot: Bot) -> None:
    """Check every few seconds whether the scheduled broadcast is due."""
    while True:
        try:
            await fire_scheduled_broadcast(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("scheduled broadcast failed")
        await asyncio.sleep(SCHEDULE_CHECK_SECONDS)


ERROR_ALERT_CHECK_SECONDS = 2
ERROR_ALERT_COOLDOWN_SECONDS = 10 * 60
ERROR_ALERT_RETRY_SECONDS = 60


def short_error_text(text: object, limit: int = 300) -> str:
    """One error message shortened to a single small line for the alert."""
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) > limit:
        return cleaned[: limit - 1] + "…"
    return cleaned


async def check_error_alerts(bot: Bot) -> bool:
    """Send the owner one alert for new ERROR/CRITICAL logs, at most every 10 min."""
    global _error_alert_seen, _error_alert_pending, _error_alert_latest
    global _error_alert_retry_after
    if _log_buffer is None or _bot_settings is None:
        return False
    errors, latest_seq = _log_buffer.errors_since(_error_alert_seen)
    if latest_seq < _error_alert_seen:
        _error_alert_seen = latest_seq
    if errors:
        _error_alert_seen = latest_seq
        if _error_alert:
            _error_alert_pending += len(errors)
            _error_alert_latest = errors[-1]
        else:
            _error_alert_pending = 0
            _error_alert_latest = None
    elif not _error_alert:
        _error_alert_pending = 0
        _error_alert_latest = None
    if (
        not _error_alert
        or _error_alert_pending <= 0
        or _error_alert_latest is None
        or _owner_id is None
    ):
        return False
    now = time.time()
    last_sent = 0.0
    if _bot_settings.error_alert_last:
        try:
            moment = datetime.fromisoformat(_bot_settings.error_alert_last)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            last_sent = moment.timestamp()
        except ValueError:
            last_sent = 0.0
    if last_sent and now - last_sent < ERROR_ALERT_COOLDOWN_SECONDS:
        return False
    if _error_alert_retry_after and now < _error_alert_retry_after:
        return False
    error = _error_alert_latest
    count = _error_alert_pending
    await ensure_user_notes(_owner_id)
    lang = user_lang(_owner_id)
    lines = [
        i18n.t(lang, "error_alert_title"),
        i18n.t(
            lang,
            "error_alert_line",
            time=payment_time_text(error.get("at", "")),
            logger=html.escape(str(error.get("logger", ""))[:80]),
            message=html.escape(short_error_text(error.get("message", ""))),
        ),
    ]
    if count > 1:
        lines.append(i18n.t(lang, "error_alert_more", count=count))
    try:
        await send_with_flood_wait(
            bot.send_message,
            _owner_id,
            "\n".join(lines),
            disable_web_page_preview=True,
        )
    except TelegramAPIError:
        _error_alert_retry_after = now + ERROR_ALERT_RETRY_SECONDS
        return False
    _bot_settings.set_error_alert_last(
        datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    _error_alert_pending = 0
    _error_alert_latest = None
    _error_alert_retry_after = 0.0
    return True


async def _error_alert_loop(bot: Bot) -> None:
    """Check the log every few seconds and alert the owner about new errors."""
    while True:
        try:
            await check_error_alerts(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("error alert check failed")
        await asyncio.sleep(ERROR_ALERT_CHECK_SECONDS)


async def main() -> None:
    global _slots, _downloader, _quota, _notes, _bans, _quota_overrides, _subs
    global _quota_notices
    global _feedback
    global _reply_templates
    global _referrals
    global _milestones
    global _premium_settings, _payments, _promos, _gifts, _trials
    global _premium_requests
    global _stats, _owner_id, _upload_limit, _media_download_limit, _cookies_path
    global _platform_stats
    global _growth
    global _report_state
    global _bot
    global _web_runner
    global _admin_webapp_url
    global _log_buffer
    global _schedule
    global _bot_settings, _maintenance, _group_auto, _autodelete_minutes
    global _texts
    global _menus
    global _started_at
    global _accounts, _gallery, _tg_api_id, _tg_api_hash, _inline_ok
    global _railway_billing

    _started_at = time.time()
    _log_buffer = LogBuffer()
    logging.getLogger().addHandler(_log_buffer)
    cfg = config.load()
    _railway_billing = railway_billing.RailwayBilling(
        cfg.railway_token, cfg.railway_workspace_id
    )
    state_dir = Path(cfg.state_dir)
    with contextlib.suppress(OSError):
        state_dir.mkdir(parents=True, exist_ok=True)
    if not state_dir.is_mount():
        log.warning(
            "state dir %s is not on a mounted volume; saved data will reset on redeploy",
            state_dir,
        )
    _slots = DownloadSlots(cfg.max_concurrent)
    log.info(
        "download concurrency limit: %d%s",
        _slots.limit,
        " (automatic, based on container RAM)" if cfg.max_concurrent <= 0 else "",
    )
    _downloader = Downloader(cfg)
    _quota = MonthlyQuota(Path(cfg.quota_file), cfg.daily_max_downloads)
    _notes = ChatNotes()
    _feedback = FeedbackStore(state_dir / "feedback.json")
    _reply_templates = ReplyTemplates(state_dir / "reply_templates.json")
    _bans = BanStore(state_dir / "bans.json")
    _quota_overrides = QuotaOverrides(state_dir / "quota_overrides.json")
    _quota_notices = QuotaNotices(state_dir / "quota_notices.json")
    _referrals = ReferralStore(state_dir / "referrals.json")
    _milestones = ReferralMilestones(state_dir / "referral_milestones.json")
    _premium_settings = PremiumSettings(
        state_dir / "premium.json", cfg.daily_max_downloads
    )
    _subs = SubscriptionStore(state_dir / "subscriptions.json")
    _payments = PaymentLog(state_dir / "payments.json")
    _promos = PromoCodes(state_dir / "promos.json")
    _gifts = GiftCodes(state_dir / "gift_codes.json")
    _trials = TrialClaims(state_dir / "trials.json")
    _premium_requests = PendingRequests(state_dir / "payment_requests.json")
    _stats = StatsStore(state_dir / "stats.json")
    _platform_stats = PlatformStats(state_dir / "platform_stats.json")
    _growth = DailyGrowth(state_dir / "growth.json")
    _report_state = ReportState(state_dir / "report_state.json")
    _schedule = ScheduleStore(state_dir / "broadcast_schedule.json")
    _bot_settings = BotSettings(state_dir / "bot_settings.json")
    apply_bot_settings()
    _texts = TextStore(state_dir / "texts.json")
    _menus = MenuStore(state_dir / "menu_buttons.json")
    _owner_id = cfg.owner_id
    _upload_limit = cfg.max_upload_bytes
    _media_download_limit = (
        LOCAL_MEDIA_DOWNLOAD_LIMIT if cfg.api_base_url else CLOUD_MEDIA_DOWNLOAD_LIMIT
    )
    _cookies_path = (
        Path(cfg.cookies_file) if cfg.cookies_file else state_dir / DEFAULT_COOKIES_FILE
    )
    if _cookies_path.exists():
        _downloader.set_cookies_file(str(_cookies_path))
    _accounts = telegram_user.SessionStore(state_dir / "tg_sessions.json")
    _gallery = gallery.Gallery(str(_cookies_path) if _cookies_path.exists() else None)
    _tg_api_id = cfg.tg_api_id
    _tg_api_hash = cfg.tg_api_hash

    if not shutil.which("ffmpeg"):
        log.warning("ffmpeg not found: merging and MP3 conversion will fail")

    session = (
        AiohttpSession(api=TelegramAPIServer.from_base(cfg.api_base_url))
        if cfg.api_base_url
        else None
    )
    bot = Bot(
        cfg.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    _notes.set_bot(bot)
    _bot = bot
    if cfg.admin_password:
        provider = adminweb.AdminProvider(
            state=web_admin_state,
            set_plan=web_set_plan,
            plan_add=web_plan_add,
            plan_del=web_plan_del,
            set_free_limit=web_set_free_limit,
            promo_add=web_promo_add,
            promo_del=web_promo_del,
            promo_edit=web_promo_edit,
            gift_add=web_gift_add,
            gift_edit=web_gift_edit,
            gift_del=web_gift_del,
            decide_payment=web_decide_payment,
            payments_csv=web_payments_csv,
            slip=web_payment_slip,
            user_info=web_user_info,
            grant_sub=web_grant_sub,
            extend_sub=web_extend_sub,
            remove_sub=web_remove_sub,
            ban_user=web_ban_user,
            unban_user=web_unban_user,
            set_user_settings=web_set_user_settings,
            set_user_quota=web_set_user_quota,
            reset_usage=web_reset_usage,
            reset_trial=web_reset_trial,
            clear_user=web_clear_user,
            set_payment=web_set_payment,
            set_qr=web_set_qr,
            del_qr=web_del_qr,
            set_cookies=web_set_cookies,
            del_cookies=web_del_cookies,
            set_platforms=web_set_platforms,
            set_bot_settings=web_set_bot_settings,
            set_menu_buttons=web_set_menu_buttons,
            milestone_add=web_milestone_add,
            milestone_del=web_milestone_del,
            texts=web_texts,
            save_text=web_save_text,
            reset_text=web_reset_text,
            feedback_reply=web_feedback_reply,
            feedback_delete=web_feedback_delete,
            template_add=web_template_add,
            template_del=web_template_del,
            logs=web_logs,
            jobs=web_jobs,
            railway=web_railway,
            announce=web_announce,
            schedule=web_schedule,
            cancel_schedule=web_cancel_schedule,
        )
        try:
            _web_runner = await adminweb.start_web(
                provider, cfg.admin_password, cfg.web_port
            )
            if cfg.public_url:
                _admin_webapp_url = (
                    f"{cfg.public_url}/?k={adminweb.login_token(cfg.admin_password)}"
                )
            else:
                log.info("set PUBLIC_URL to enable the /keimah mini app button")
        except OSError:
            log.exception("admin panel could not start on port %d", cfg.web_port)
    else:
        log.info("admin panel is off: set ADMIN_PASSWORD to turn it on")
    notes_middleware = NotesMiddleware()
    router.message.outer_middleware(notes_middleware)
    router.callback_query.outer_middleware(notes_middleware)
    dispatcher = Dispatcher()

    async def on_error(event: ErrorEvent) -> bool:
        return await report_error(bot, event)

    dispatcher.errors.register(on_error)
    dispatcher.include_router(router)

    me = await bot.get_me()
    _inline_ok = bool(me.supports_inline_queries)
    log.info(
        "inline mode for sending files to other chats: %s",
        "on" if _inline_ok else "off",
    )
    log.info(
        "starting as @%s via %s, upload limit %s, %s download limit, "
        "free plan %d files per month, concurrency %s, state in %s",
        me.username,
        cfg.api_base_url or "api.telegram.org",
        human_bytes(cfg.max_upload_bytes),
        human_bytes(_media_download_limit),
        cfg.daily_max_downloads,
        _slots.limit,
        cfg.state_dir,
    )

    with contextlib.suppress(TelegramAPIError):
        await bot.set_my_commands(bot_commands("my"))
        await bot.set_my_commands(bot_commands("en"), language_code="en")
        await bot.set_my_short_description(
            short_description=i18n.t("my", "profile_short")
        )
        await bot.set_my_short_description(
            short_description=i18n.t("en", "profile_short"), language_code="en"
        )
        await bot.set_my_description(
            description=i18n.t("my", "profile_description")
        )
        await bot.set_my_description(
            description=i18n.t("en", "profile_description"), language_code="en"
        )
    await set_bot_logo(cfg.bot_token, cfg.api_base_url)

    await bot.delete_webhook(drop_pending_updates=False)
    follow_task = asyncio.create_task(_follow_loop(bot))
    _background_tasks.add(follow_task)
    follow_task.add_done_callback(_background_tasks.discard)
    premium_task = asyncio.create_task(_premium_loop(bot))
    _background_tasks.add(premium_task)
    premium_task.add_done_callback(_background_tasks.discard)
    report_task = asyncio.create_task(_report_loop(bot))
    _background_tasks.add(report_task)
    report_task.add_done_callback(_background_tasks.discard)
    schedule_task = asyncio.create_task(_schedule_loop(bot))
    _background_tasks.add(schedule_task)
    schedule_task.add_done_callback(_background_tasks.discard)
    alert_task = asyncio.create_task(_error_alert_loop(bot))
    _background_tasks.add(alert_task)
    alert_task.add_done_callback(_background_tasks.discard)
    await dispatcher.start_polling(
        bot, allowed_updates=["message", "callback_query", "inline_query"]
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except config.ConfigError as error:
        log.error("%s", error)
        raise SystemExit(1) from error
    except KeyboardInterrupt:
        pass
