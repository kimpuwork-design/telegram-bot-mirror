"""Downloading layer: yt-dlp for media sites, plain HTTP for direct file links."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import queue
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, unquote, urlencode, urlparse, urlunparse

import httpx

from config import Config

log = logging.getLogger(__name__)

# yt-dlp and curl_cffi are imported on first use by _ensure_ytdlp(), so the bot
# starts without paying for them in memory.
yt_dlp = None
DownloadError: type[Exception] = Exception
HAS_CURL_CFFI = False
ImpersonateTarget = None
_YTDLP_READY = False


def _ensure_ytdlp() -> None:
    """Import yt-dlp (and curl_cffi) once, before the first yt-dlp call."""
    global _YTDLP_READY, yt_dlp, DownloadError, HAS_CURL_CFFI, ImpersonateTarget
    if _YTDLP_READY:
        return
    _YTDLP_READY = True
    import yt_dlp as module
    from yt_dlp.utils import DownloadError as download_error

    yt_dlp = module
    DownloadError = download_error
    # curl_cffi lets yt-dlp look like a real browser (TLS fingerprint + headers),
    # so sites with login walls or bot checks work without any cookies.
    try:
        import curl_cffi  # noqa: F401

        HAS_CURL_CFFI = True
    except Exception:
        HAS_CURL_CFFI = False
    try:
        from yt_dlp.networking.impersonate import ImpersonateTarget as target

        ImpersonateTarget = target
    except Exception:  # very old yt-dlp
        ImpersonateTarget = None
    _setup_ytdlp_plugins()

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

VIDEO_EXT = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".m4v", ".ts", ".3gp",
    ".mpg", ".mpeg", ".wmv", ".m2ts",
}
AUDIO_EXT = {
    ".mp3", ".m4a", ".m4b", ".m4r", ".opus", ".ogg", ".oga", ".wav", ".flac",
    ".aac", ".wma", ".mid", ".amr", ".aiff", ".aif", ".caf", ".weba",
}
OTHER_EXT = {
    # documents
    ".pdf", ".txt", ".csv", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".epub", ".mobi", ".srt", ".vtt", ".ass", ".json", ".xml", ".rtf", ".odt",
    # archives and disk images
    ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".iso", ".img",
    ".dmg", ".jar", ".apk", ".xapk", ".ipa", ".msi", ".pkg", ".deb", ".rpm",
    ".exe", ".bin", ".torrent",
    # pictures and fonts
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic",
    ".heif", ".avif", ".svg", ".psd", ".ttf", ".otf",
}
DIRECT_EXT = VIDEO_EXT | AUDIO_EXT | OTHER_EXT
# Pictures yt-dlp saves as thumbnails, used for the MP3 cover art.
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# What a file's type looks like in HTTP headers, for links without an extension.
MIME_EXT = {
    "application/pdf": ".pdf",
    "application/zip": ".zip",
    "application/x-zip-compressed": ".zip",
    "application/vnd.rar": ".rar",
    "application/x-rar-compressed": ".rar",
    "application/x-7z-compressed": ".7z",
    "application/x-tar": ".tar",
    "application/gzip": ".gz",
    "application/x-gzip": ".gz",
    "application/x-bzip2": ".bz2",
    "application/x-xz": ".xz",
    "application/vnd.microsoft.portable-executable": ".exe",
    "application/x-msdownload": ".exe",
    "application/x-msdos-program": ".exe",
    "application/vnd.android.package-archive": ".apk",
    "application/x-apple-diskimage": ".dmg",
    "application/x-iso9660-image": ".iso",
    "application/vnd.ms-iso": ".iso",
    "application/x-msi": ".msi",
    "application/x-xpinstall": ".xpi",
    "application/java-archive": ".jar",
    "application/x-debian-package": ".deb",
    "application/x-rpm": ".rpm",
    "application/x-bittorrent": ".torrent",
    "application/octet-stream": ".bin",
    "application/msword": ".doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.ms-excel": ".xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.ms-powerpoint": ".ppt",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
    "application/epub+zip": ".epub",
    "application/x-mobipocket-ebook": ".mobi",
    "application/json": ".json",
    "application/xml": ".xml",
    "text/xml": ".xml",
    "text/plain": ".txt",
    "text/csv": ".csv",
    "text/vtt": ".vtt",
    "application/x-subrip": ".srt",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/ogg": ".ogg",
    "audio/opus": ".opus",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/flac": ".flac",
    "audio/aac": ".aac",
    "audio/aiff": ".aiff",
    "audio/x-aiff": ".aiff",
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-matroska": ".mkv",
    "video/webm": ".webm",
    "video/x-msvideo": ".avi",
    "video/mpeg": ".mpg",
    "video/mp2t": ".ts",
    "video/3gpp": ".3gp",
    "video/x-flv": ".flv",
    "video/x-m4v": ".m4v",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
    "image/tiff": ".tiff",
    "image/heic": ".heic",
    "image/avif": ".avif",
    "image/svg+xml": ".svg",
    "font/ttf": ".ttf",
    "font/otf": ".otf",
    "application/vnd.rar; charset=binary": ".rar",
}

SUBTITLE_EXT = {".srt", ".vtt", ".ass", ".ssa"}
# Subtitle languages the bot offers, best first.
SUBTITLE_LANGS = ("my", "en")
# How many playlist entries are shown per page and how many are kept at most.
PLAYLIST_PREVIEW = 10
PLAYLIST_MAX = 100
# How many results /search shows.
SEARCH_RESULTS = 5
# How many newest entries a /follow check looks at.
FOLLOW_ENTRIES = 5

# Each retry is smaller, so the bot settles for whatever still fits
# Telegram's upload limit. None means "best available".
VIDEO_LADDER = (None, 1080, 720, 480, 360)
# Plugins dropped in here (yt-dlp-plugins/<name>/yt_dlp_plugins/...) are loaded at start.
PLUGINS_DIR = Path("yt-dlp-plugins")
QUALITY_HEIGHTS = {"best": None, "1080": 1080, "720": 720, "360": 360}
AUDIO_TIER = "ba/b"
# YouTube player clients tried without cookies when the default ones are blocked:
# the first ones need no PO token, the later ones fall back to HLS or app APIs.
YOUTUBE_CLIENTS = (
    "android_vr",
    "web_embedded",
    "web_safari",
    "ios",
    "android",
    "tv_simply",
    "mweb",
    "web",
)


def video_tiers(quality: str) -> tuple[str, ...]:
    """Formats from the chosen quality downwards, for automatic fallback."""
    height = QUALITY_HEIGHTS.get(quality)
    start = VIDEO_LADDER.index(height)
    tiers = []
    for h in VIDEO_LADDER[start:]:
        if h is None:
            tiers.append("bv*+ba/b")
        elif h == 360:
            tiers.append("bv*[height<=360]+ba/b[height<=360]/b[height<=360]/b")
        else:
            tiers.append(f"bv*[height<={h}]+ba/b[height<={h}]/b")
    return tuple(tiers)


class TooLarge(Exception):
    """The media is bigger than Telegram's bot upload limit."""

    def __init__(
        self, best_bytes: int, limit_bytes: int, direct: bool = False
    ) -> None:
        super().__init__(f"{best_bytes} bytes > limit {limit_bytes} bytes")
        self.best_bytes = best_bytes
        self.limit_bytes = limit_bytes
        self.direct = direct


class Unsupported(Exception):
    """The link could not be read as media."""


class _YtSignIn(Unsupported):
    """YouTube wants a signed-in session for this server's IPv4 address."""


class _Blocked(Unsupported):
    """The site refused the request (login wall, 403, rate limit, bot check)."""


class _Aria2Failed(Exception):
    """aria2c could not finish the download; the plain HTTP path takes over."""


# Words that usually mean "try again in a browser-like way" instead of "gone".
_BLOCK_MARKERS = (
    "not a bot",
    "sign in",
    "log in",
    "login",
    "403",
    "forbidden",
    "429",
    "too many requests",
    "po token",
    "po_token",
    "cookie",
    "consent",
    "cloudflare",
    "captcha",
    "challenge",
    "requires authentication",
    "empty response",
    "unable to download webpage",
)
# Words that mean the link itself cannot work, whatever we try.
_PERMANENT_MARKERS = (
    "unsupported url",
    "no suitable extractor",
    "video unavailable",
    "this video is unavailable",
    "private video",
    "has been removed",
    "does not exist",
    "http error 404",
    "404: not found",
    "not available in your country",
    "copyright",
    "no video in this post",
    "no video could be found",
    "no video found",
    "no media found",
)


def _is_yt_signin(exc: Exception) -> bool:
    text = str(exc).lower()
    return "not a bot" in text or "sign in to confirm" in text


def _is_blocked_error(exc: Exception) -> bool:
    if _is_yt_signin(exc):
        return True
    text = str(exc).lower()
    return any(marker in text for marker in _BLOCK_MARKERS)


def _should_retry(exc: Exception) -> bool:
    """Whether asking again another way (IPv6, browser-like, no cookies) may help."""
    if _is_blocked_error(exc):
        return True
    text = str(exc).lower()
    return not any(marker in text for marker in _PERMANENT_MARKERS)


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _is_youtube_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(
        _host_matches(host, domain)
        for domain in ("youtu.be", "youtube.com", "youtube-nocookie.com")
    )


# Media sites the bot reads with yt-dlp/gallery-dl rather than as direct files.
_PAGE_HOSTS = (
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "tiktok.com",
    "douyin.com",
    "facebook.com",
    "fb.com",
    "fb.watch",
    "fb.me",
    "instagram.com",
    "instagr.am",
    "twitter.com",
    "x.com",
    "t.co",
    "pinterest.com",
    "pin.it",
    "threads.net",
    "threads.com",
    "reddit.com",
    "redd.it",
    "t.me",
    "telegram.me",
    "telegram.dog",
)


def _is_known_page(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(_host_matches(host, domain) for domain in _PAGE_HOSTS)


def _site_args(url: str) -> dict | None:
    """Extractor arguments that read a site without an account or cookies."""
    host = (urlparse(url).hostname or "").lower()
    if _host_matches(host, "twitter.com") or _host_matches(host, "x.com"):
        return {"twitter": {"api": ["syndication"]}}
    if _host_matches(host, "instagram.com"):
        return {"instagram": {"app_id": ["ios"]}}
    return None


_DRIVE_FILE_RE = re.compile(r"/file/d/([A-Za-z0-9_-]{10,})")
_DRIVE_ID_RE = re.compile(r"[A-Za-z0-9_-]{10,}")


def _google_drive_id(parsed) -> str | None:
    match = _DRIVE_FILE_RE.search(parsed.path)
    if match:
        return match.group(1)
    if parsed.path.startswith(("/open", "/uc")):
        values = parse_qs(parsed.query).get("id") or []
        if values and _DRIVE_ID_RE.fullmatch(values[0]):
            return values[0]
    return None


def rewrite_link(url: str) -> str:
    """Turn a file host's share page into its direct download link."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if _host_matches(host, "drive.google.com"):
        file_id = _google_drive_id(parsed)
        if file_id:
            return (
                "https://drive.usercontent.google.com/download"
                f"?id={file_id}&export=download&confirm=t"
            )
    if _host_matches(host, "dropbox.com"):
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if query.get("dl") != "1":
            query["dl"] = "1"
            return urlunparse(parsed._replace(query=urlencode(query)))
    return url


class Stopped(Exception):
    """The user pressed the stop button while the download was running."""


@dataclass
class PlaylistEntry:
    title: str
    url: str
    duration: int | None = None


@dataclass
class MediaInfo:
    title: str
    webpage_url: str
    duration: int | None = None
    uploader: str | None = None
    thumbnail: str | None = None
    approx_bytes: int | None = None
    is_direct_file: bool = False
    subtitle_langs: list[str] = field(default_factory=list)
    is_playlist: bool = False
    entries: list[PlaylistEntry] = field(default_factory=list)
    playlist_total: int = 0
    view_count: int | None = None
    video_formats: list[tuple[int, int | None]] = field(default_factory=list)


def _probe_formats(data: dict) -> list[tuple[int, int | None]]:
    """The heights this video comes in, each with a rough size in bytes."""
    sizes: dict[int, int | None] = {}
    for item in data.get("formats") or []:
        height = item.get("height")
        if not height or item.get("vcodec") == "none":
            continue
        size = item.get("filesize") or item.get("filesize_approx")
        if height not in sizes or (size and (sizes[height] is None or size < sizes[height])):
            sizes[height] = size
    return sorted(sizes.items(), reverse=True)


@dataclass
class DownloadResult:
    media: Path
    subtitles: list[Path] = field(default_factory=list)


@dataclass
class Progress:
    stage: str = "starting"  # starting | downloading | converting | uploading
    downloaded: int = 0
    total: int | None = None
    speed: float | None = None
    eta: int | None = None
    label: str = ""  # optional heading, used for playlist items
    queue: int = 0  # place in the waiting line, 0 when a slot is held
    attempt: int = 0  # 1-based try number while retrying, 0 when not retrying
    max_attempts: int = 0

    @property
    def percent(self) -> float | None:
        if not self.total:
            return None
        return max(0.0, min(100.0, self.downloaded / self.total * 100))


def is_direct_file(url: str) -> bool:
    return Path(urlparse(url).path).suffix.lower() in DIRECT_EXT


def filename_from_url(url: str) -> str:
    name = unquote(Path(urlparse(url).path).name) or "download"
    return name[:120]


def _clean_filename(name: str) -> str:
    """A safe single path component, keeping the file's own name."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(". ")
    if not name:
        return ""
    stem = Path(name).stem or name
    suffix = Path(name).suffix
    if len(stem) > 80:
        stem = stem[:80].rstrip()
    return (stem + suffix)[:120]


def _disposition_name(disposition: str | None) -> str:
    """The file name a server suggests in a Content-Disposition header."""
    if not disposition:
        return ""
    match = re.search(r"filename\*\s*=\s*([^;]+)", disposition, re.IGNORECASE)
    if match:
        value = match.group(1).strip().strip('"')
        charset, separator, encoded = value.partition("''")
        if separator:
            try:
                value = unquote(encoded, encoding=charset or "utf-8", errors="replace")
            except LookupError:
                value = unquote(encoded)
        else:
            value = unquote(value)
        cleaned = _clean_filename(value)
        if cleaned:
            return cleaned
    match = re.search(r'filename\s*=\s*"((?:\\.|[^"])*)"', disposition, re.IGNORECASE)
    if match:
        value = match.group(1).replace('\\"', '"').replace("\\\\", "\\")
    else:
        match = re.search(r"filename\s*=\s*([^;]+)", disposition, re.IGNORECASE)
        value = match.group(1).strip() if match else ""
    if re.search(r"%[0-9A-Fa-f]{2}", value):
        value = unquote(value)
    return _clean_filename(value)


def _mime_extension(content_type: str | None) -> str:
    """The extension that fits a Content-Type header, when we know one."""
    header = (content_type or "").strip().lower()
    if not header:
        return ""
    if header in MIME_EXT:
        return MIME_EXT[header]
    return MIME_EXT.get(header.split(";", 1)[0].strip(), "")


def _looks_like_file_header(
    disposition: str | None, content_type: str | None
) -> bool:
    """Whether response headers describe a file rather than a web page."""
    header = (disposition or "").lower()
    if "attachment" in header or "filename" in header:
        return True
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    if not mime:
        return False
    if mime in ("text/html", "application/xhtml+xml") or mime.startswith("multipart/"):
        return False
    return True


def resolve_direct_filename(
    url: str,
    disposition: str | None = None,
    content_type: str | None = None,
) -> str:
    """The name to save a direct link under, guessing from headers without one."""
    suggested = _disposition_name(disposition)
    if suggested:
        return suggested
    raw = _clean_filename(unquote(Path(urlparse(url).path).name))
    extension = _mime_extension(content_type)
    if not raw:
        return "file" + (extension or ".bin")
    suffix = Path(raw).suffix
    if suffix.lower() in DIRECT_EXT:
        return raw
    if extension:
        return _clean_filename((Path(raw).stem or raw) + extension)
    return raw


def human_bytes(size: float | int | None) -> str:
    if not size:
        return "?"
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _subtitle_langs(data: dict) -> list[str]:
    """Which offered subtitle languages this video actually has."""
    manual = data.get("subtitles") or {}
    automatic = data.get("automatic_captions") or {}
    return [code for code in SUBTITLE_LANGS if code in manual or code in automatic]


def _run_tool(cmd: list[str], cwd: Path, stop, log_name: str) -> int:
    """Run ffmpeg/ffprobe, stopping it if the user presses stop."""
    log_path = cwd / log_name
    with log_path.open("wb") as err_file:
        with subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.DEVNULL,
            stderr=err_file,
        ) as proc:
            while proc.poll() is None:
                if stop is not None and stop.is_set():
                    proc.kill()
                    raise Stopped("stopped by user")
                time.sleep(0.3)
            return proc.returncode


def burn_subtitles(
    video: Path,
    subtitle: Path,
    workdir: Path,
    progress: Progress | None = None,
    stop=None,
) -> Path:
    """Hard-code a subtitle file into the video with ffmpeg; returns the new file."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise Unsupported("ffmpeg is not installed.")

    suffix = subtitle.suffix.lower()
    if suffix not in SUBTITLE_EXT:
        suffix = ".srt"
    sub_copy = workdir / f"burn_in{suffix}"
    shutil.copyfile(subtitle, sub_copy)
    output = workdir / f"{video.stem}.burned.mp4"
    output.unlink(missing_ok=True)
    if progress is not None:
        progress.stage = "converting"

    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video),
        "-vf",
        f"subtitles={sub_copy.name}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(output),
    ]
    log_path = workdir / "ffmpeg-burn.log"
    returncode = _run_tool(cmd, workdir, stop, log_path.name)

    if returncode != 0:
        detail = log_path.read_text(encoding="utf-8", errors="replace")[-500:]
        log.info("ffmpeg subtitle burn failed: %s", detail)
        raise Unsupported("The subtitles could not be added to the video.")
    if not output.exists() or output.stat().st_size == 0:
        raise Unsupported("The subtitles could not be added to the video.")
    return output


def embed_mp3_cover(
    audio: Path,
    workdir: Path,
    progress: Progress | None = None,
    stop=None,
) -> Path:
    """Put the downloaded thumbnail on an MP3 as cover art; keep going on errors."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return audio
    cover = next(
        (
            path
            for path in sorted(workdir.iterdir())
            if path.is_file() and path.suffix.lower() in IMAGE_EXT
        ),
        None,
    )
    if cover is None:
        return audio
    output = workdir / f"{audio.stem}.cover.mp3"
    output.unlink(missing_ok=True)
    if progress is not None:
        progress.stage = "converting"
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        audio.name,
        "-i",
        cover.name,
        "-c",
        "copy",
        "-map",
        "0:0",
        "-map",
        "1:0",
        "-write_id3v1",
        "1",
        "-id3v2_version",
        "3",
        "-metadata:s:v",
        "title=Album cover",
        "-metadata:s:v",
        "comment=Cover (front)",
        output.name,
    ]
    try:
        returncode = _run_tool(cmd, workdir, stop, "ffmpeg-cover.log")
    except Stopped:
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            cover.unlink(missing_ok=True)
        raise
    if returncode == 0 and output.is_file() and output.stat().st_size > 0:
        output.replace(audio)
    else:
        log.info("cover art could not be added to %s", audio.name)
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
    with contextlib.suppress(OSError):
        cover.unlink(missing_ok=True)
    return audio


def convert_m4a(
    audio: Path,
    workdir: Path,
    bitrate: int,
    title: str,
    artist: str,
    progress: Progress | None = None,
    stop=None,
) -> Path:
    """Encode downloaded audio as .m4a with tags and cover art."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise Unsupported("ffmpeg is not installed.")
    cover = next(
        (
            path
            for path in sorted(workdir.iterdir())
            if path.is_file() and path.suffix.lower() in IMAGE_EXT
        ),
        None,
    )
    final = workdir / f"{audio.stem}.m4a"
    output = workdir / f"{audio.stem}.new.m4a"
    output.unlink(missing_ok=True)
    if progress is not None:
        progress.stage = "converting"
    cmd = [ffmpeg, "-y", "-i", audio.name]
    if cover is not None:
        cmd += ["-i", cover.name, "-map", "0:a:0", "-map", "1:v:0"]
    else:
        cmd += ["-map", "0:a:0"]
    cmd += ["-c:a", "aac", "-b:a", f"{bitrate}k"]
    if title:
        cmd += ["-metadata", f"title={title}"]
    if artist:
        cmd += ["-metadata", f"artist={artist}"]
    if cover is not None:
        cmd += [
            "-c:v",
            "mjpeg",
            "-pix_fmt",
            "yuvj420p",
            "-disposition:v:0",
            "attached_pic",
            "-metadata:s:v",
            "title=Album cover",
            "-metadata:s:v",
            "comment=Cover (front)",
        ]
    cmd += ["-movflags", "+faststart", output.name]
    try:
        returncode = _run_tool(cmd, workdir, stop, "ffmpeg-m4a.log")
    except Stopped:
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
        raise
    if returncode != 0 or not output.exists() or output.stat().st_size == 0:
        log.info("m4a conversion failed for %s", audio.name)
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
        raise Unsupported("The audio could not be converted to M4A.")
    with contextlib.suppress(OSError):
        audio.unlink(missing_ok=True)
    if cover is not None:
        with contextlib.suppress(OSError):
            cover.unlink(missing_ok=True)
    output.replace(final)
    return final


def convert_audio(
    source: Path,
    workdir: Path,
    audio_format: str,
    bitrate: int = 192,
    progress: Progress | None = None,
    stop=None,
) -> Path:
    """Turn a downloaded audio file into mp3, m4a or flac with ffmpeg."""
    suffix = source.suffix.lower()
    fmt = audio_format if audio_format in ("mp3", "m4a", "flac") else "mp3"
    if suffix == "." + fmt:
        return source
    if fmt == "m4a":
        try:
            return convert_m4a(
                source, workdir, bitrate, source.stem, "", progress, stop
            )
        except Unsupported:
            log.info("m4a conversion failed for %s; keeping the original", source.name)
            return source
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return source
    output = workdir / f"{source.stem}.{fmt}"
    output.unlink(missing_ok=True)
    if progress is not None:
        progress.stage = "converting"
    cmd = [ffmpeg, "-y", "-i", source.name, "-vn"]
    if fmt == "mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", f"{bitrate}k"]
    else:
        cmd += ["-c:a", "flac"]
    cmd += ["-metadata", f"title={source.stem}", output.name]
    log_path = workdir / f"ffmpeg-{fmt}.log"
    try:
        returncode = _run_tool(cmd, workdir, stop, log_path.name)
    except Stopped:
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
        raise
    if returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        log.info("audio conversion to %s failed for %s", fmt, source.name)
        with contextlib.suppress(OSError):
            output.unlink(missing_ok=True)
        return source
    with contextlib.suppress(OSError):
        source.unlink(missing_ok=True)
    return output


def compress_video(video: Path, workdir: Path, stop=None) -> Path:
    """Re-encode a video at 480p to make the file smaller; returns the new file."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise Unsupported("ffmpeg is not installed.")
    output = workdir / f"{video.stem}.small.mp4"
    output.unlink(missing_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video),
        "-vf",
        "scale=-2:480",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "28",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(output),
    ]
    log_path = workdir / "ffmpeg-compress.log"
    returncode = _run_tool(cmd, workdir, stop, log_path.name)
    if returncode != 0 or not output.exists() or output.stat().st_size == 0:
        detail = (
            log_path.read_text(encoding="utf-8", errors="replace")[-500:]
            if log_path.exists()
            else ""
        )
        log.info("ffmpeg compress failed: %s", detail)
        raise Unsupported("The video could not be compressed.")
    return output


def _video_duration(video: Path) -> float | None:
    """Length of a video file in seconds, read with ffprobe."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(video),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def split_video(
    video: Path,
    workdir: Path,
    part_bytes: int,
    stop=None,
) -> list[Path]:
    """Cut a video into parts of about part_bytes with ffmpeg; returns the parts."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise Unsupported("ffmpeg is not installed.")
    size = video.stat().st_size
    part_bytes = max(1, part_bytes)
    parts_count = max(2, math.ceil(size / part_bytes))
    duration = _video_duration(video)
    if not duration or duration <= 0:
        raise Unsupported("Could not read the video length.")
    segment = duration / parts_count

    for old in workdir.glob("part-*.mp4"):
        old.unlink(missing_ok=True)
    output = workdir / "part-%03d.mp4"
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video),
        "-f",
        "segment",
        "-segment_time",
        f"{segment:.3f}",
        "-reset_timestamps",
        "1",
        "-c",
        "copy",
        str(output),
    ]
    log_path = workdir / "ffmpeg-split.log"
    returncode = _run_tool(cmd, workdir, stop, log_path.name)
    parts = sorted(workdir.glob("part-*.mp4"))
    if returncode != 0 or len(parts) < 2:
        detail = (
            log_path.read_text(encoding="utf-8", errors="replace")[-500:]
            if log_path.exists()
            else ""
        )
        log.info("ffmpeg split failed: %s", detail)
        raise Unsupported("The video could not be split.")
    return parts


def split_file(
    source: Path,
    workdir: Path,
    part_bytes: int,
    stop=None,
) -> list[Path]:
    """Cut any file into byte-range parts named '<name>.part-01', '<name>.part-02' …"""
    size = source.stat().st_size
    part_bytes = max(1, part_bytes)
    if size <= part_bytes:
        return [source]
    for old in workdir.glob(f"{source.name}.part-*"):
        old.unlink(missing_ok=True)
    parts: list[Path] = []
    remaining = size
    index = 0
    with source.open("rb") as handle:
        while remaining > 0:
            if stop is not None and stop.is_set():
                raise Stopped("stopped by user")
            index += 1
            target = workdir / f"{source.name}.part-{index:02d}"
            take = min(part_bytes, remaining)
            with target.open("wb") as out:
                left = take
                while left > 0:
                    if stop is not None and stop.is_set():
                        raise Stopped("stopped by user")
                    block = handle.read(min(1024 * 1024, left))
                    if not block:
                        break
                    out.write(block)
                    left -= len(block)
            remaining -= take
            parts.append(target)
    return parts


async def fetch_image(url: str) -> bytes:
    """Download an image (such as a thumbnail) from a plain URL."""
    timeout = httpx.Timeout(30.0, read=60.0)
    async with httpx.AsyncClient(
        follow_redirects=True, timeout=timeout, headers={"User-Agent": USER_AGENT}
    ) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.content


async def _header_probe(url: str) -> httpx.Headers | None:
    """Read a link's response headers without downloading its body."""
    timeout = httpx.Timeout(8.0, connect=5.0)
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            try:
                head = await client.head(url)
            except httpx.HTTPError:
                head = None
            if head is not None and head.status_code < 400:
                return head.headers
            async with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    return None
                return response.headers
    except httpx.HTTPError:
        return None


# aria2c 1.x writes lines like "[#1 SIZE:1.5MiB/5.0MiB(31%) CN:16 DL:2.1MiB]".
_ARIA2_SIZE_RE = re.compile(r"SIZE:([0-9.]+)([KMGTP]?)i?B?/([0-9.]+)([KMGTP]?)i?B?")
_ARIA2_ONLY_RE = re.compile(r"SIZE:([0-9.]+)([KMGTP]?)i?B?")
_ARIA2_SPEED_RE = re.compile(r"DL:([0-9.]+)([KMGTP]?)i?B?")
_ARIA2_UNITS = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5}


def _aria2_bytes(number: str, unit: str) -> int:
    return int(float(number) * _ARIA2_UNITS.get(unit.upper(), 1))


def _aria2_progress(line: str, progress: Progress, limit: int) -> None:
    """Copy the numbers aria2c printed into Progress and enforce the limit."""
    text = line.strip()
    full = _ARIA2_SIZE_RE.search(text)
    if full is not None:
        progress.downloaded = _aria2_bytes(full.group(1), full.group(2))
        total = _aria2_bytes(full.group(3), full.group(4))
        if total:
            progress.total = total
    else:
        partial = _ARIA2_ONLY_RE.search(text)
        if partial is None:
            return
        progress.downloaded = _aria2_bytes(partial.group(1), partial.group(2))
    speed = _ARIA2_SPEED_RE.search(text)
    if speed is not None:
        progress.speed = _aria2_bytes(speed.group(1), speed.group(2)) or None
    if progress.total and progress.speed:
        left = progress.total - progress.downloaded
        progress.eta = max(0, int(left / progress.speed)) if left > 0 else None
    if progress.total and progress.total > limit:
        raise TooLarge(progress.total, limit, direct=True)
    if progress.downloaded > limit:
        raise TooLarge(progress.downloaded, limit, direct=True)


class _Hook:
    """yt-dlp calls this from its worker thread; it only writes to a Progress."""

    def __init__(self, progress: Progress, stop=None) -> None:
        self.progress = progress
        self.stop = stop

    def __call__(self, data: dict) -> None:
        if self.stop is not None and self.stop.is_set():
            raise Stopped("stopped by user")
        stage = data.get("status")
        if stage == "downloading":
            p = self.progress
            p.stage = "downloading"
            p.downloaded = int(data.get("downloaded_bytes") or 0)
            p.total = data.get("total_bytes") or data.get("total_bytes_estimate") or None
            p.speed = data.get("speed")
            p.eta = data.get("eta")
        elif stage == "finished":
            self.progress.stage = "converting"
            self.progress.speed = None
            self.progress.eta = None


def _setup_ytdlp_plugins() -> None:
    """Let yt-dlp load plugins from the yt-dlp-plugins folder of the project."""
    if not PLUGINS_DIR.is_dir():
        return
    try:
        from yt_dlp.globals import all_plugins_loaded, plugin_dirs
        from yt_dlp.plugins import load_all_plugins

        target = str(PLUGINS_DIR.resolve())
        dirs = list(plugin_dirs.value)
        if target not in dirs:
            dirs.append(target)
            plugin_dirs.value = dirs
        if not all_plugins_loaded.value:
            load_all_plugins()
    except Exception as exc:  # a broken plugin must not stop the bot
        log.warning("could not load yt-dlp plugins: %s", exc)


class Downloader:
    def __init__(self, config: Config) -> None:
        self.config = config
        self._direct_urls: dict[str, None] = {}

    def _remember_direct(self, url: str) -> None:
        self._direct_urls[url] = None
        while len(self._direct_urls) > 500:
            self._direct_urls.pop(next(iter(self._direct_urls)))

    def is_direct_url(self, url: str) -> bool:
        """Whether this link serves a file directly (by extension or by headers)."""
        return is_direct_file(url) or url in self._direct_urls

    def set_cookies_file(self, path: str | None) -> None:
        """Point yt-dlp at a cookies file (or none) without rebuilding the bot."""
        self.config = replace(self.config, cookies_file=path)

    def _attempts(self, url: str) -> tuple[dict, ...]:
        """Different ways to request the media, trying to need no cookies at all."""
        _ensure_ytdlp()
        has_cookies = bool(self.config.cookies_file)
        if _is_youtube_url(url):
            ways: list[dict] = [
                {},
                {"force_ipv6": True},
                {"player_clients": YOUTUBE_CLIENTS},
                {"force_ipv6": True, "player_clients": YOUTUBE_CLIENTS},
            ]
            if has_cookies:
                # An old or broken cookies file must not stop a download either.
                ways += [
                    {"use_cookies": False},
                    {"use_cookies": False, "force_ipv6": True},
                    {"use_cookies": False, "player_clients": YOUTUBE_CLIENTS},
                ]
            return tuple(ways)
        ways = [{}]
        if HAS_CURL_CFFI:
            # Same cookies (if any) but looking like a real browser.
            ways.append({"impersonate": True})
        if has_cookies:
            ways.append({"use_cookies": False})
            if HAS_CURL_CFFI:
                ways.append({"impersonate": True, "use_cookies": False})
        site = _site_args(url)
        if site:
            ways.append(
                {
                    "extractor_args": site,
                    "use_cookies": False,
                    "impersonate": HAS_CURL_CFFI,
                }
            )
            if HAS_CURL_CFFI and has_cookies:
                ways.append({"extractor_args": site, "impersonate": True})
        return tuple(ways)

    # ---------------------------------------------------------------- probing

    async def probe_direct_headers(self, url: str) -> MediaInfo | None:
        """Read the response headers of a link that has no file extension."""
        headers = await _header_probe(url)
        if headers is None:
            return None
        disposition = headers.get("content-disposition")
        content_type = headers.get("content-type")
        if not _looks_like_file_header(disposition, content_type):
            return None
        return MediaInfo(
            title=resolve_direct_filename(url, disposition, content_type),
            webpage_url=url,
            is_direct_file=True,
        )

    async def probe(self, url: str) -> MediaInfo:
        _ensure_ytdlp()
        if is_direct_file(url):
            return MediaInfo(
                title=filename_from_url(url),
                webpage_url=url,
                is_direct_file=True,
            )
        if not _is_known_page(url):
            direct = await self.probe_direct_headers(url)
            if direct is not None:
                self._remember_direct(url)
                return direct
        first_error: Exception | None = None
        for way in self._attempts(url):
            try:
                return await asyncio.to_thread(self._probe_sync, url, **way)
            except DownloadError as exc:
                if not _should_retry(exc):
                    raise Unsupported(str(exc)) from exc
                if first_error is None:
                    first_error = exc
                log.info("probe blocked, trying another way %s: %s", way, url)
        assert first_error is not None
        raise Unsupported(str(first_error)) from first_error

    async def search(self, query: str, limit: int = SEARCH_RESULTS) -> list[PlaylistEntry]:
        """The top YouTube results for a search phrase."""
        _ensure_ytdlp()
        first_error: Exception | None = None
        for way in self._attempts("https://www.youtube.com"):
            try:
                return await asyncio.to_thread(
                    self._search_sync, query, limit, **way
                )
            except DownloadError as exc:
                if not _is_yt_signin(exc):
                    if "no results" in str(exc).lower():
                        return []
                    if not _should_retry(exc):
                        raise Unsupported(str(exc)) from exc
                if first_error is None:
                    first_error = exc
                log.info("YouTube search blocked, trying another way: %s", query)
        assert first_error is not None
        raise Unsupported(str(first_error)) from first_error

    def _search_sync(
        self,
        query: str,
        limit: int,
        force_ipv6: bool = False,
        player_clients: tuple[str, ...] | None = None,
        use_cookies: bool = True,
        impersonate: bool = False,
        extractor_args: dict | None = None,
    ) -> list[PlaylistEntry]:
        opts = self._opts(
            force_ipv6=force_ipv6,
            player_clients=player_clients,
            use_cookies=use_cookies,
            impersonate=impersonate,
            extractor_args=extractor_args,
        )
        opts.update(noplaylist=False, extract_flat="in_playlist")
        entries: list[PlaylistEntry] = []
        with yt_dlp.YoutubeDL(opts) as ydl:
            data = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
            for item in (data or {}).get("entries") or []:
                if not item:
                    continue
                link = item.get("webpage_url") or item.get("url") or ""
                if not link.startswith("http") and item.get("id"):
                    link = f"https://www.youtube.com/watch?v={item['id']}"
                if not link.startswith("http"):
                    continue
                entries.append(
                    PlaylistEntry(
                        title=(item.get("title") or "Untitled")[:200],
                        url=link,
                        duration=item.get("duration"),
                    )
                )
                if len(entries) >= limit:
                    break
        return entries

    async def follow_info(
        self, url: str, limit: int = FOLLOW_ENTRIES
    ) -> tuple[str, list[PlaylistEntry]]:
        """The channel/playlist title and its newest entries."""
        _ensure_ytdlp()
        first_error: Exception | None = None
        for way in self._attempts(url):
            try:
                return await asyncio.to_thread(self._follow_sync, url, limit, **way)
            except DownloadError as exc:
                if not _should_retry(exc):
                    raise Unsupported(str(exc)) from exc
                if first_error is None:
                    first_error = exc
                log.info("follow check blocked, trying another way %s: %s", way, url)
        assert first_error is not None
        raise Unsupported(str(first_error)) from first_error

    def _follow_sync(
        self,
        url: str,
        limit: int,
        force_ipv6: bool = False,
        player_clients: tuple[str, ...] | None = None,
        use_cookies: bool = True,
        impersonate: bool = False,
        extractor_args: dict | None = None,
    ) -> tuple[str, list[PlaylistEntry]]:
        opts = self._opts(
            force_ipv6=force_ipv6,
            player_clients=player_clients,
            use_cookies=use_cookies,
            impersonate=impersonate,
            extractor_args=extractor_args,
        )
        opts.update(noplaylist=False, extract_flat="in_playlist", playlistend=limit)
        entries: list[PlaylistEntry] = []
        title = ""
        with yt_dlp.YoutubeDL(opts) as ydl:
            data = ydl.extract_info(url, download=False)
            if not data:
                return title, entries
            title = (
                data.get("title") or data.get("channel") or data.get("uploader") or ""
            )[:200]
            if data.get("_type") != "playlist":
                link = data.get("webpage_url") or url
                entries.append(
                    PlaylistEntry(
                        title=title or "Untitled",
                        url=link,
                        duration=data.get("duration"),
                    )
                )
                return title, entries
            for item in data.get("entries") or []:
                if not item:
                    continue
                link = item.get("webpage_url") or item.get("url") or ""
                if not link.startswith("http") and item.get("id"):
                    link = f"https://www.youtube.com/watch?v={item['id']}"
                if not link.startswith("http"):
                    continue
                entries.append(
                    PlaylistEntry(
                        title=(item.get("title") or "Untitled")[:200],
                        url=link,
                        duration=item.get("duration"),
                    )
                )
                if len(entries) >= limit:
                    break
        return title, entries

    def _probe_sync(
        self,
        url: str,
        force_ipv6: bool = False,
        player_clients: tuple[str, ...] | None = None,
        use_cookies: bool = True,
        impersonate: bool = False,
        extractor_args: dict | None = None,
    ) -> MediaInfo:
        _ensure_ytdlp()
        with yt_dlp.YoutubeDL(
            self._opts(
                force_ipv6=force_ipv6,
                player_clients=player_clients,
                use_cookies=use_cookies,
                impersonate=impersonate,
                extractor_args=extractor_args,
            )
        ) as ydl:
            data = ydl.extract_info(url, download=False)

            # Playlist entries can be a lazy iterator that needs ydl alive,
            # so read them before the context closes.
            if data.get("_type") == "playlist":
                raw = [e for e in (data.get("entries") or []) if e]
                entries: list[PlaylistEntry] = []
                for item in raw[:PLAYLIST_MAX]:
                    link = item.get("webpage_url") or item.get("url") or ""
                    if not link.startswith("http"):
                        continue
                    entries.append(
                        PlaylistEntry(
                            title=(item.get("title") or "Untitled")[:200],
                            url=link,
                            duration=item.get("duration"),
                        )
                    )
                if not entries:
                    raise Unsupported("This link holds no downloadable item.")
                return MediaInfo(
                    title=(data.get("title") or "Playlist")[:200],
                    webpage_url=url,
                    is_playlist=True,
                    entries=entries,
                    playlist_total=data.get("playlist_count") or len(raw) or len(entries),
                )

            return MediaInfo(
                title=(data.get("title") or "Untitled")[:200],
                webpage_url=data.get("webpage_url") or url,
                duration=data.get("duration"),
                uploader=data.get("uploader") or data.get("channel"),
                thumbnail=data.get("thumbnail"),
                approx_bytes=data.get("filesize_approx") or data.get("filesize"),
                subtitle_langs=_subtitle_langs(data),
                view_count=data.get("view_count"),
                video_formats=_probe_formats(data),
            )

    # ------------------------------------------------------------- downloading

    async def fetch(
        self,
        url: str,
        mode: str,
        workdir: Path,
        progress: Progress,
        quality: str = "best",
        subtitle_lang: str | None = None,
        bitrate: int = 192,
        stop=None,
        clip: tuple[float, float] | None = None,
        oversize: bool = False,
        audio_format: str = "mp3",
    ) -> DownloadResult:
        if self.is_direct_url(url) or mode == "direct":
            path = await self._fetch_direct(url, workdir, progress, stop)
            if mode == "audio":
                path = await asyncio.to_thread(
                    convert_audio,
                    path,
                    workdir,
                    audio_format,
                    bitrate,
                    progress,
                    stop,
                )
            return DownloadResult(path)
        try:
            return await asyncio.to_thread(
                self._fetch_with_network_fallback,
                url,
                mode,
                workdir,
                progress,
                quality,
                subtitle_lang,
                bitrate,
                stop,
                clip,
                oversize,
                audio_format,
            )
        except Unsupported:
            if audio_format != "flac":
                raise
            log.info("FLAC not available for %s; falling back to M4A", url)
            return await asyncio.to_thread(
                self._fetch_with_network_fallback,
                url,
                mode,
                workdir,
                progress,
                quality,
                subtitle_lang,
                bitrate,
                stop,
                clip,
                oversize,
                "m4a",
            )

    def _fetch_with_network_fallback(
        self,
        url: str,
        mode: str,
        workdir: Path,
        progress: Progress,
        quality: str = "best",
        subtitle_lang: str | None = None,
        bitrate: int = 192,
        stop=None,
        clip: tuple[float, float] | None = None,
        oversize: bool = False,
        audio_format: str = "mp3",
    ) -> DownloadResult:
        """Try other ways: IPv6, other clients, browser-like, no cookies."""
        first_error: Exception | None = None
        for way in self._attempts(url):
            try:
                return self._fetch_ytdlp(
                    url,
                    mode,
                    workdir,
                    progress,
                    quality,
                    subtitle_lang,
                    bitrate,
                    stop,
                    clip,
                    oversize,
                    audio_format=audio_format,
                    **way,
                )
            except (_YtSignIn, _Blocked) as exc:
                if first_error is None:
                    first_error = exc
                log.info("download blocked, trying another way %s: %s", way, url)
            except Unsupported:
                if first_error is None:
                    raise
        assert first_error is not None
        raise first_error

    def _aria2_download(
        self,
        aria2: str,
        url: str,
        target: Path,
        progress: Progress,
        stop,
        limit: int,
        declared: int,
    ) -> None:
        """Fetch a direct link with aria2c's parallel connections."""
        cmd = [
            aria2,
            "--no-conf=true",
            "--console-log-level=warn",
            "--show-console-readout=true",
            "--summary-interval=1",
            "--download-result=hide",
            f"--dir={target.parent}",
            f"--out={target.name}",
            "--allow-overwrite=true",
            "--auto-file-renaming=false",
            "--file-allocation=none",
            "--continue=false",
            "--max-concurrent-downloads=1",
            "--max-connection-per-server=16",
            "--split=16",
            "--min-split-size=1M",
            "--max-tries=3",
            "--retry-wait=1",
            "--timeout=30",
            "--connect-timeout=15",
            f"--user-agent={USER_AGENT}",
            url,
        ]
        progress.stage = "downloading"
        progress.total = declared or None
        progress.downloaded = 0
        log.info("aria2c download %s -> %s", url, target.name)

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            errors="replace",
        )
        lines: queue.Queue[str | None] = queue.Queue()
        last_line = [""]

        def _read() -> None:
            try:
                if proc.stdout is not None:
                    for line in proc.stdout:
                        lines.put(line)
            finally:
                lines.put(None)

        threading.Thread(target=_read, daemon=True).start()
        try:
            while True:
                if stop is not None and stop.is_set():
                    raise Stopped("stopped by user")
                try:
                    line = lines.get(timeout=0.5)
                except queue.Empty:
                    continue
                if line is None:
                    break
                if line.strip():
                    last_line[0] = line.strip()[:200]
                _aria2_progress(line, progress, limit)
            try:
                returncode = proc.wait(timeout=15)
            except subprocess.TimeoutExpired as exc:
                raise _Aria2Failed("aria2c did not exit") from exc
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        proc.wait(timeout=3)
            raise
        finally:
            if proc.stdout is not None:
                with contextlib.suppress(Exception):
                    proc.stdout.close()
        if returncode != 0:
            raise _Aria2Failed(f"aria2c exit {returncode}: {last_line[0]}")
        if not target.is_file() or target.stat().st_size == 0:
            raise _Aria2Failed("aria2c wrote no file")

    async def _fetch_direct(
        self, url: str, workdir: Path, progress: Progress, stop=None
    ) -> Path:
        limit = self.config.max_upload_bytes
        progress.stage = "downloading"

        aria2 = shutil.which("aria2c")
        if aria2:
            headers = await _header_probe(url)
            disposition = (
                headers.get("content-disposition") if headers is not None else None
            )
            content_type = headers.get("content-type") if headers is not None else None
            declared = 0
            if headers is not None:
                with contextlib.suppress(ValueError):
                    declared = int(headers.get("content-length") or 0)
            if declared > limit:
                raise TooLarge(declared, limit, direct=True)
            target = workdir / resolve_direct_filename(
                url, disposition, content_type
            )

            def _cleanup() -> None:
                for leftover in (target, target.with_name(target.name + ".aria2")):
                    with contextlib.suppress(OSError):
                        leftover.unlink(missing_ok=True)

            try:
                await asyncio.to_thread(
                    self._aria2_download,
                    aria2,
                    url,
                    target,
                    progress,
                    stop,
                    limit,
                    declared,
                )
            except _Aria2Failed as exc:
                log.info("aria2c failed for %s (%s); using HTTP", url, exc)
                _cleanup()
                progress.downloaded = 0
                progress.total = None
                progress.speed = None
                progress.eta = None
                progress.stage = "downloading"
            except (TooLarge, Stopped):
                _cleanup()
                raise
            else:
                size = target.stat().st_size
                progress.downloaded = size
                progress.total = size
                progress.speed = None
                progress.eta = None
                progress.stage = "converting"
                return target

        timeout = httpx.Timeout(30.0, read=60.0)
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=timeout, headers={"User-Agent": USER_AGENT}
        ) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                target = workdir / resolve_direct_filename(
                    url,
                    response.headers.get("content-disposition"),
                    response.headers.get("content-type"),
                )
                try:
                    declared = int(response.headers.get("content-length") or 0)
                except ValueError:
                    declared = 0
                if declared > limit:
                    raise TooLarge(declared, limit, direct=True)
                progress.total = declared or None
                with target.open("wb") as handle:
                    async for chunk in response.aiter_bytes(64 * 1024):
                        if stop is not None and stop.is_set():
                            raise Stopped("stopped by user")
                        progress.downloaded += len(chunk)
                        if progress.downloaded > limit:
                            raise TooLarge(progress.downloaded, limit, direct=True)
                        handle.write(chunk)

        progress.total = progress.downloaded
        progress.stage = "converting"
        if target.stat().st_size == 0:
            raise Unsupported("The link returned an empty file.")
        return target

    def _fetch_ytdlp(
        self,
        url: str,
        mode: str,
        workdir: Path,
        progress: Progress,
        quality: str = "best",
        subtitle_lang: str | None = None,
        bitrate: int = 192,
        stop=None,
        clip: tuple[float, float] | None = None,
        oversize: bool = False,
        force_ipv6: bool = False,
        player_clients: tuple[str, ...] | None = None,
        use_cookies: bool = True,
        impersonate: bool = False,
        extractor_args: dict | None = None,
        audio_format: str = "mp3",
    ) -> DownloadResult:
        _ensure_ytdlp()
        limit = self.config.max_upload_bytes
        tiers = (AUDIO_TIER,) if mode == "audio" else video_tiers(quality)
        last_error: Exception | None = None
        last_output: Path | None = None
        best_size = 0
        want_subs = subtitle_lang in SUBTITLE_LANGS

        for tier in tiers:
            if stop is not None and stop.is_set():
                raise Stopped("stopped by user")
            for stale in workdir.iterdir():
                if stale.is_file():
                    stale.unlink(missing_ok=True)

            opts = self._opts(
                progress,
                stop,
                force_ipv6=force_ipv6,
                player_clients=player_clients,
                use_cookies=use_cookies,
                impersonate=impersonate,
                extractor_args=extractor_args,
            )
            temp_dir = workdir / "tmp"
            temp_dir.mkdir(exist_ok=True)
            opts.update(
                outtmpl=str(workdir / "%(title).80B.%(ext)s"),
                paths={"temp": str(temp_dir)},
            )
            if mode == "audio":
                # FFmpegMetadata tags the MP3 with the title and the uploader as
                # artist; the thumbnail is fetched here for the cover art step.
                # M4A is encoded by convert_m4a after the download.
                opts.update(format=tier, writethumbnail=True)
                if audio_format == "flac":
                    opts.update(
                        postprocessors=[
                            {
                                "key": "FFmpegExtractAudio",
                                "preferredcodec": "flac",
                            },
                            {"key": "FFmpegMetadata"},
                        ],
                    )
                elif audio_format != "m4a":
                    opts.update(
                        postprocessors=[
                            {
                                "key": "FFmpegExtractAudio",
                                "preferredcodec": "mp3",
                                "preferredquality": str(bitrate),
                            },
                            {"key": "FFmpegMetadata"},
                        ],
                    )
            else:
                opts.update(format=tier, merge_output_format="mp4")
                if clip is not None:
                    clip_start, clip_end = clip
                    opts.update(
                        download_ranges=lambda info, ydl: [
                            {"start_time": clip_start, "end_time": clip_end}
                        ],
                        force_keyframes_at_cuts=True,
                    )
                if want_subs:
                    opts.update(
                        writesubtitles=True,
                        writeautomaticsub=True,
                        subtitleslangs=[subtitle_lang],
                        subtitlesformat="srt/best",
                    )

            try:
                info: dict | None = None
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
            except DownloadError as exc:
                if stop is not None and stop.is_set():
                    raise Stopped("stopped by user") from exc
                last_error = exc
                log.info("tier %s failed for %s: %s", tier, url, exc)
                if _is_yt_signin(exc):
                    break
                continue

            if stop is not None and stop.is_set():
                raise Stopped("stopped by user")

            if mode == "audio":
                if audio_format == "flac":
                    flac_files = [
                        item
                        for item in sorted(workdir.glob("*.flac"))
                        if item.stat().st_size > 0
                    ]
                    if not flac_files:
                        last_error = Unsupported(
                            "The audio could not be converted to FLAC."
                        )
                        log.info("flac conversion produced nothing for %s", url)
                        continue
                    for leftover in list(workdir.iterdir()):
                        if leftover.is_file() and leftover not in flac_files:
                            with contextlib.suppress(OSError):
                                leftover.unlink(missing_ok=True)
                elif audio_format == "m4a":
                    source = self._audio_file(workdir)
                    if source is None:
                        last_error = Unsupported("Nothing was downloaded.")
                        continue
                    meta = info or {}
                    artist = str(
                        meta.get("artist")
                        or meta.get("uploader")
                        or meta.get("channel")
                        or ""
                    )
                    try:
                        convert_m4a(
                            source,
                            workdir,
                            bitrate,
                            str(meta.get("title") or source.stem),
                            artist,
                            progress,
                            stop,
                        )
                    except Stopped:
                        raise
                    except Unsupported as exc:
                        last_error = exc
                        log.info("m4a conversion failed for %s: %s", url, exc)
                        continue
                else:
                    for candidate in sorted(workdir.glob("*.mp3")):
                        try:
                            embed_mp3_cover(candidate, workdir, progress, stop)
                        except Stopped:
                            raise
                        except Exception:
                            log.exception(
                                "cover art failed for %s", candidate.name
                            )

            try:
                output = self._output_file(workdir)
            except Unsupported as exc:
                last_error = exc
                continue

            size = output.stat().st_size
            best_size = max(best_size, size)
            if size <= limit:
                return DownloadResult(output, self._subtitle_files(workdir))
            last_output = output
            last_error = TooLarge(size, limit)
            log.info("tier %s too large: %s", tier, human_bytes(size))

        if isinstance(last_error, TooLarge):
            if oversize and last_output is not None:
                return DownloadResult(last_output, self._subtitle_files(workdir))
            raise TooLarge(best_size or last_error.best_bytes, limit)
        if isinstance(last_error, DownloadError):
            if _is_yt_signin(last_error):
                raise _YtSignIn(str(last_error)) from last_error
            if _should_retry(last_error):
                raise _Blocked(str(last_error)) from last_error
            raise Unsupported(str(last_error)) from last_error
        raise last_error or Unsupported("Download failed.")

    @staticmethod
    def _audio_file(workdir: Path) -> Path | None:
        """The downloaded audio file, whatever container it came in."""
        files = [
            path
            for path in workdir.iterdir()
            if path.is_file()
            and path.suffix.lower() in AUDIO_EXT
            and not path.name.endswith((".part", ".ytdl"))
        ]
        return max(files, key=lambda path: path.stat().st_size) if files else None

    @staticmethod
    def _output_file(workdir: Path) -> Path:
        files = [
            path
            for path in workdir.iterdir()
            if path.is_file()
            and path.suffix.lower() not in SUBTITLE_EXT
            and not path.name.endswith((".part", ".ytdl"))
        ]
        if not files:
            raise Unsupported("Nothing was downloaded.")
        return max(files, key=lambda path: path.stat().st_size)

    @staticmethod
    def _subtitle_files(workdir: Path) -> list[Path]:
        return sorted(
            path
            for path in workdir.iterdir()
            if path.is_file() and path.suffix.lower() in SUBTITLE_EXT
        )

    def _opts(
        self,
        progress: Progress | None = None,
        stop=None,
        force_ipv6: bool = False,
        player_clients: tuple[str, ...] | None = None,
        use_cookies: bool = True,
        impersonate: bool = False,
        extractor_args: dict | None = None,
    ) -> dict:
        _ensure_ytdlp()
        opts: dict = {
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "socket_timeout": 30,
            "retries": 3,
            "fragment_retries": 3,
            "concurrent_fragment_downloads": 3,
            "restrictfilenames": False,
            "trim_file_name": 120,
            "consoletitle": False,
            # Pick the sharpest format first, then the highest bitrate and size,
            # so a short clip is not swapped for a tiny low-bitrate one.
            "format_sort": ["res", "br", "size"],
        }
        if force_ipv6:
            opts["source_address"] = "::"
        args = dict(extractor_args or {})
        if player_clients:
            args["youtube"] = {"player_client": list(player_clients)}
        if args:
            opts["extractor_args"] = args
        if impersonate and HAS_CURL_CFFI and ImpersonateTarget is not None:
            opts["impersonate"] = ImpersonateTarget()
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg
        if use_cookies and self.config.cookies_file:
            opts["cookiefile"] = self.config.cookies_file
        if progress is not None:
            opts["progress_hooks"] = [_Hook(progress, stop)]
        return opts
