"""Environment driven settings for the bot."""

from __future__ import annotations

import os
from dataclasses import dataclass


class ConfigError(RuntimeError):
    """Raised when a required setting is missing or unusable."""


@dataclass(frozen=True)
class Config:
    bot_token: str
    api_base_url: str | None
    max_upload_bytes: int
    max_concurrent: int
    cookies_file: str | None
    daily_max_downloads: int
    quota_file: str
    state_dir: str
    owner_id: int | None
    tg_api_id: int | None
    tg_api_hash: str | None
    admin_password: str | None
    web_port: int
    public_url: str | None
    railway_token: str | None
    railway_workspace_id: str | None


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}") from exc


def load() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError(
            "BOT_TOKEN is not set. Copy .env.example to .env and paste the token "
            "@BotFather gave you, or set BOT_TOKEN in the Railway service variables."
        )

    # A self-hosted Bot API server raises the 50 MB upload / 20 MB download caps
    # to 2000 MB, which is how files up to 2 GB get through.
    api_base_url = os.getenv("BOT_API_URL", "").strip().rstrip("/") or None
    if api_base_url and not api_base_url.startswith(("http://", "https://")):
        raise ConfigError(
            f"BOT_API_URL must start with http:// or https://, got {api_base_url!r}"
        )

    # Telegram's cloud Bot API refuses uploads above 50 MB, so stay just under it.
    max_mb = _int_env("MAX_UPLOAD_MB", 1900 if api_base_url else 49)
    upload_ceiling = 2000 if api_base_url else 50
    if not 1 <= max_mb <= upload_ceiling:
        note = "local Bot API limit" if api_base_url else "Bot API limit"
        raise ConfigError(f"MAX_UPLOAD_MB must be between 1 and {upload_ceiling} ({note})")

    cookies = os.getenv("COOKIES_FILE", "").strip() or None

    daily_downloads = _int_env("DAILY_MAX_DOWNLOADS", 10)
    if daily_downloads < 1:
        raise ConfigError("DAILY_MAX_DOWNLOADS must be at least 1")
    # Where the small state files (quota, stats, bans, sessions, cookies) live.
    # A container sets STATE_DIR=/data with a volume mounted there so a restart
    # keeps them; an existing /data directory is preferred over the code folder.
    state_dir = os.getenv("STATE_DIR", "").strip()
    if not state_dir:
        if os.path.isdir("/data") and os.access("/data", os.W_OK):
            state_dir = "/data"
        else:
            state_dir = "."
    quota_file = (
        os.getenv("QUOTA_FILE", "").strip() or os.path.join(state_dir, "quota.json")
    )

    owner_raw = os.getenv("OWNER_ID", "").strip()
    try:
        owner_id = int(owner_raw) if owner_raw else None
    except ValueError as exc:
        raise ConfigError(f"OWNER_ID must be a whole number, got {owner_raw!r}") from exc

    tg_api_raw = os.getenv("TG_API_ID", "").strip()
    try:
        tg_api_id = int(tg_api_raw) if tg_api_raw else None
    except ValueError as exc:
        raise ConfigError(
            f"TG_API_ID must be a whole number, got {tg_api_raw!r}"
        ) from exc
    tg_api_hash = os.getenv("TG_API_HASH", "").strip() or None
    if tg_api_id is not None and not tg_api_hash:
        raise ConfigError("TG_API_HASH is missing while TG_API_ID is set")
    if tg_api_id is None:
        tg_api_hash = None

    admin_password = os.getenv("ADMIN_PASSWORD", "").strip() or None
    web_port = _int_env("PORT", 8080)
    if not 1 <= web_port <= 65535:
        raise ConfigError("PORT must be between 1 and 65535")
    public_url = (
        os.getenv("PUBLIC_URL", "").strip()
        or os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
    ).rstrip("/")
    if public_url and not public_url.startswith(("http://", "https://")):
        public_url = "https://" + public_url
    public_url = public_url or None

    # Read the Railway credit balance in the admin panel (optional).
    railway_token = (
        os.getenv("RAILWAY_API_TOKEN", "").strip()
        or os.getenv("RAILWAY_TOKEN", "").strip()
        or None
    )
    railway_workspace_id = os.getenv("RAILWAY_WORKSPACE_ID", "").strip() or None

    return Config(
        bot_token=token,
        api_base_url=api_base_url,
        max_upload_bytes=max_mb * 1024 * 1024,
        max_concurrent=max(0, _int_env("MAX_CONCURRENT", 0)),
        cookies_file=cookies,
        daily_max_downloads=daily_downloads,
        quota_file=quota_file,
        state_dir=state_dir,
        owner_id=owner_id,
        tg_api_id=tg_api_id,
        tg_api_hash=tg_api_hash,
        admin_password=admin_password,
        web_port=web_port,
        public_url=public_url,
        railway_token=railway_token,
        railway_workspace_id=railway_workspace_id,
    )
