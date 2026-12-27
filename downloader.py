"""Downloading layer: yt-dlp for media sites, plain HTTP for direct file links."""

from __future__ import annotations

import asyncio
import logging
import math
import shutil
import subprocess
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx
import yt_dlp
from yt_dlp.utils import DownloadError

from config import Config

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".m4v", ".ts", ".3gp"}
AUDIO_EXT = {".mp3", ".m4a", ".opus", ".ogg", ".oga", ".wav", ".flac", ".aac"}
OTHER_EXT = {
    ".pdf", ".zip", ".rar", ".7z", ".apk", ".jpg", ".jpeg", ".png", ".gif",
    ".webp", ".txt", ".csv", ".doc", ".docx", ".xls", ".xlsx", ".ppt",
    ".pptx", ".epub", ".srt", ".json",
}
DIRECT_EXT = VIDEO_EXT | AUDIO_EXT | OTHER_EXT

SUBTITLE_EXT = {".srt", ".vtt", ".ass", ".ssa"}
# Subtitle languages the bot offers, best first.
SUBTITLE_LANGS = ("my", "en")
# How many playlist entries are shown per page and how many are kept at most.
PLAYLIST_PREVIEW = 10
PLAYLIST_MAX = 100

# Each retry is smaller, so the bot settles for whatever still fits
# Telegram's upload limit. None means "best available".
VIDEO_LADDER = (None, 1080, 720, 480, 360)
# Plugins dropped in here (yt-dlp-plugins/<name>/yt_dlp_plugins/...) are loaded at start.
PLUGINS_DIR = Path("yt-dlp-plugins")
QUALITY_HEIGHTS = {"best": None, "1080": 1080, "720": 720, "360": 360}
AUDIO_TIER = "ba/b"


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

    def __init__(self, best_bytes: int, limit_bytes: int) -> None:
        super().__init__(f"{best_bytes} bytes > limit {limit_bytes} bytes")
        self.best_bytes = best_bytes
        self.limit_bytes = limit_bytes


class Unsupported(Exception):
    """The link could not be read as media."""


class _YtSignIn(Unsupported):
    """YouTube wants a signed-in session for this server's IPv4 address."""


def _is_yt_signin(exc: Exception) -> bool:
    text = str(exc).lower()
    return "not a bot" in text or "sign in to confirm" in text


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

    sub_copy = workdir / "burn_in.srt"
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
        _setup_ytdlp_plugins()

    def set_cookies_file(self, path: str | None) -> None:
        """Point yt-dlp at a cookies file (or none) without rebuilding the bot."""
        self.config = replace(self.config, cookies_file=path)

    # ---------------------------------------------------------------- probing

    async def probe(self, url: str) -> MediaInfo:
        if is_direct_file(url):
            return MediaInfo(
                title=filename_from_url(url),
                webpage_url=url,
                is_direct_file=True,
            )
        try:
            return await asyncio.to_thread(self._probe_sync, url)
        except DownloadError as exc:
            if not _is_yt_signin(exc):
                raise Unsupported(str(exc)) from exc
            first_error = exc
        log.info("YouTube asked for a sign-in over IPv4, retrying over IPv6: %s", url)
        try:
            return await asyncio.to_thread(self._probe_sync, url, True)
        except DownloadError as exc:
            log.info("IPv6 retry failed for %s: %s", url, exc)
            raise Unsupported(str(first_error)) from first_error

    def _probe_sync(self, url: str, force_ipv6: bool = False) -> MediaInfo:
        with yt_dlp.YoutubeDL(self._opts(force_ipv6=force_ipv6)) as ydl:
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
    ) -> DownloadResult:
        if is_direct_file(url) or mode == "direct":
            return DownloadResult(
                await self._fetch_direct(url, workdir, progress, stop)
            )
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
    ) -> DownloadResult:
        """YouTube checks the server's IPv4 address; IPv6 sometimes gets through."""
        try:
            return self._fetch_ytdlp(
                url, mode, workdir, progress, quality, subtitle_lang, bitrate,
                stop, clip, oversize,
            )
        except _YtSignIn as exc:
            log.info(
                "YouTube asked for a sign-in over IPv4, retrying over IPv6: %s", url
            )
            try:
                return self._fetch_ytdlp(
                    url, mode, workdir, progress, quality, subtitle_lang, bitrate,
                    stop, clip, oversize, force_ipv6=True,
                )
            except Unsupported:
                raise exc from None

    async def _fetch_direct(
        self, url: str, workdir: Path, progress: Progress, stop=None
    ) -> Path:
        limit = self.config.max_upload_bytes
        target = workdir / filename_from_url(url)
        progress.stage = "downloading"

        timeout = httpx.Timeout(30.0, read=60.0)
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=timeout, headers={"User-Agent": USER_AGENT}
        ) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                declared = int(response.headers.get("content-length") or 0)
                if declared > limit:
                    raise TooLarge(declared, limit)
                progress.total = declared or None
                with target.open("wb") as handle:
                    async for chunk in response.aiter_bytes(64 * 1024):
                        if stop is not None and stop.is_set():
                            raise Stopped("stopped by user")
                        progress.downloaded += len(chunk)
                        if progress.downloaded > limit:
                            raise TooLarge(progress.downloaded, limit)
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
    ) -> DownloadResult:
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

            opts = self._opts(progress, stop, force_ipv6=force_ipv6)
            temp_dir = workdir / "tmp"
            temp_dir.mkdir(exist_ok=True)
            opts.update(
                outtmpl=str(workdir / "%(title).80B.%(ext)s"),
                paths={"temp": str(temp_dir)},
            )
            if mode == "audio":
                opts.update(
                    format=tier,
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
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.extract_info(url, download=True)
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
            raise Unsupported(str(last_error)) from last_error
        raise last_error or Unsupported("Download failed.")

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
    ) -> dict:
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
        }
        if force_ipv6:
            opts["source_address"] = "::"
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg
        if self.config.cookies_file:
            opts["cookiefile"] = self.config.cookies_file
        if progress is not None:
            opts["progress_hooks"] = [_Hook(progress, stop)]
        return opts
