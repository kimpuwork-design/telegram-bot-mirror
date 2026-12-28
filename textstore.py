"""User-facing texts edited in the admin panel, kept in a small JSON file."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import i18n


class TextStore:
    """Edits that replace the built-in i18n texts until reset."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()
        i18n.set_overrides(self._clean())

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
            tmp.write_text(
                json.dumps(self._data, ensure_ascii=False), encoding="utf-8"
            )
            tmp.replace(self.path)
        except OSError:
            pass

    def _clean(self) -> dict[str, dict[str, str]]:
        """Only known keys and languages, and only texts that differ from default."""
        known = set(i18n.keys())
        cleaned: dict[str, dict[str, str]] = {}
        for key, saved in self._data.items():
            if not isinstance(key, str) or key not in known:
                continue
            if not isinstance(saved, dict):
                continue
            entry: dict[str, str] = {}
            for lang in i18n.LANGS:
                value = saved.get(lang)
                if (
                    isinstance(value, str)
                    and value.strip()
                    and value != i18n.default_text(lang, key)
                ):
                    entry[lang] = value
            if entry:
                cleaned[key] = entry
        return cleaned

    def _apply_locked(self) -> None:
        i18n.set_overrides(self._clean())

    def as_dict(self) -> dict[str, dict[str, str]]:
        with self._lock:
            return {key: dict(entry) for key, entry in self._clean().items()}

    def save(self, key: str, my: str, en: str) -> bool:
        """Save both languages of one text; empty or default values drop the edit."""
        if key not in set(i18n.keys()):
            return False
        with self._lock:
            entry: dict[str, str] = {}
            for lang, value in (("my", my), ("en", en)):
                cleaned = str(value).strip()
                if cleaned and cleaned != i18n.default_text(lang, key):
                    entry[lang] = cleaned
            if entry:
                self._data[key] = entry
            else:
                self._data.pop(key, None)
            self._save()
            self._apply_locked()
        return True

    def reset(self, key: str, lang: str | None = None) -> bool:
        """Return one language (or both) of a text to the built-in wording."""
        with self._lock:
            entry = self._data.get(key)
            if not isinstance(entry, dict):
                return False
            langs = i18n.LANGS if lang is None else (lang,)
            changed = False
            for code in langs:
                if code in entry:
                    entry.pop(code, None)
                    changed = True
            if not entry:
                self._data.pop(key, None)
            if changed:
                self._save()
                self._apply_locked()
            return changed
