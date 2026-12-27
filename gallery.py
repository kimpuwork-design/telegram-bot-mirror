"""gallery-dl fallback: reads photo/video posts yt-dlp cannot handle."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

PROBE_TIMEOUT = 180
DOWNLOAD_TIMEOUT = 1800
SKIP_SUFFIXES = {".part", ".json", ".txt", ".ytdl", ".tmp"}


class GalleryError(Exception):
    """gallery-dl could not read the link."""


class GalleryStopped(Exception):
    """The user pressed stop while gallery-dl was running."""


@dataclass(frozen=True)
class GalleryItem:
    url: str
    count: int


class Gallery:
    """Runs the gallery-dl command line tool from the open-source project of the same name."""

    def __init__(self, cookies_file: str | None = None) -> None:
        self.cookies_file = cookies_file
        self.command = self._find_command()

    @staticmethod
    def _find_command() -> list[str] | None:
        exe = shutil.which("gallery-dl")
        if exe:
            return [exe]
        try:
            import gallery_dl  # noqa: F401
        except Exception:
            return None
        return [sys.executable, "-m", "gallery_dl"]

    @property
    def available(self) -> bool:
        return bool(self.command)

    def set_cookies_file(self, path: str | None) -> None:
        self.cookies_file = path

    def _base(self) -> list[str]:
        cmd = list(self.command or [])
        if self.cookies_file and Path(self.cookies_file).exists():
            cmd += ["--cookies", self.cookies_file]
        return cmd

    def probe(self, url: str) -> GalleryItem:
        """How many media files this link holds, without downloading any."""
        if not self.available:
            raise GalleryError("gallery-dl is not installed")
        cmd = self._base() + ["--quiet", "--get-urls", url]
        result = self._run(cmd, None, PROBE_TIMEOUT)
        urls = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().startswith("http")
        ]
        if not urls:
            raise GalleryError(self._detail(result))
        log.info("gallery-dl found %d file(s) for %s", len(urls), url)
        return GalleryItem(url=url, count=len(urls))

    def download(self, url: str, workdir: Path, stop=None) -> list[Path]:
        """Download every media file of the link into workdir; returns the files."""
        if not self.available:
            raise GalleryError("gallery-dl is not installed")
        cmd = self._base() + [
            "--quiet",
            "--no-part",
            "--directory",
            str(workdir),
            url,
        ]
        result = self._run(cmd, stop, DOWNLOAD_TIMEOUT)
        files = [
            path
            for path in sorted(workdir.rglob("*"))
            if path.is_file()
            and path.suffix.lower() not in SKIP_SUFFIXES
            and not path.name.endswith((".part", ".ytdl"))
        ]
        if not files:
            raise GalleryError(self._detail(result))
        return files

    @staticmethod
    def _detail(result: subprocess.CompletedProcess[str]) -> str:
        lines = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
        if lines:
            return lines[-1][:200]
        return f"gallery-dl exited with {result.returncode}"

    def _run(
        self, cmd: list[str], stop, timeout: int
    ) -> subprocess.CompletedProcess[str]:
        log.info("gallery-dl: %s", " ".join(cmd[:3]))
        with tempfile.TemporaryDirectory(prefix="gallery-log-") as tmp:
            out_path = Path(tmp) / "stdout"
            err_path = Path(tmp) / "stderr"
            with out_path.open("wb") as out_file, err_path.open("wb") as err_file:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=out_file,
                    stderr=err_file,
                )
                started = time.monotonic()
                while proc.poll() is None:
                    if stop is not None and stop.is_set():
                        proc.kill()
                        proc.wait(timeout=10)
                        raise GalleryStopped("stopped by user")
                    if time.monotonic() - started > timeout:
                        proc.kill()
                        proc.wait(timeout=10)
                        raise GalleryError("gallery-dl took too long")
                    time.sleep(0.3)
                returncode = proc.returncode
            stdout = out_path.read_text(encoding="utf-8", errors="replace")
            stderr = err_path.read_text(encoding="utf-8", errors="replace")
        if returncode not in (0, None) and stderr:
            log.info("gallery-dl exit %s: %s", returncode, stderr.strip()[-300:])
        return subprocess.CompletedProcess(cmd, returncode, stdout, stderr)
