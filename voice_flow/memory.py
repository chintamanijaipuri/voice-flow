"""Correction memory: learns from user corrections and applies them to future dictations.

When a dictation is pasted, the user may then correct it - either by speaking the
fixed phrase again or by selecting the edited text and pressing the save hotkey.
Those corrections are stored as phrase -> corrected-phrase mappings and re-applied
automatically to later dictations, so the app adapts to the user over time.
"""

import json
import logging
import re
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_MEMORY_FILE = str(Path.home() / ".voice_flow" / "memory.json")


class CorrectionMemory:
    """Stores original -> corrected text mappings and applies them to transcripts."""

    def __init__(self, path: str = DEFAULT_MEMORY_FILE):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._entries: Dict[str, str] = {}          # normalized key -> corrected text
        self._display: Dict[str, Tuple[str, str]] = {}  # key -> (original, corrected)
        self.load()

    @property
    def count(self) -> int:
        return len(self._entries)

    @property
    def path(self) -> Path:
        return self._path

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.split()).strip().lower()

    def load(self) -> None:
        try:
            if self._path.exists():
                data = json.loads(self._path.read_text(encoding="utf-8"))
                for key, rec in data.items():
                    if isinstance(rec, str):
                        corrected = rec.strip()
                        original = key
                    elif isinstance(rec, dict):
                        corrected = str(rec.get("corrected", "")).strip()
                        original = str(rec.get("original", key)).strip()
                    else:
                        continue
                    if corrected:
                        self._entries[key] = corrected
                        self._display[key] = (original, corrected)
                logger.info(f"Memory: loaded {len(self._entries)} corrections from {self._path}")
        except Exception as e:
            logger.warning(f"Memory: could not load {self._path}: {e}")

    def save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                key: {"original": orig, "corrected": corr}
                for key, (orig, corr) in self._display.items()
            }
            tmp = self._path.with_name(self._path.name + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception as e:
            logger.error(f"Memory: could not save {self._path}: {e}")

    def remember(self, original: str, corrected: str) -> bool:
        """Record a correction. Returns True if it was stored or updated."""
        original = original.strip()
        corrected = " ".join(corrected.split()).strip()
        if not original or not corrected:
            return False
        if self._normalize(original) == self._normalize(corrected):
            return False
        key = self._normalize(original)
        with self._lock:
            self._entries[key] = corrected
            self._display[key] = (original, corrected)
        self.save()
        logger.info(f"Memory: remembered '{original}' -> '{corrected}' (total {self.count})")
        return True

    def forget(self, original: str) -> bool:
        """Remove a stored correction by its original phrase."""
        key = self._normalize(original)
        with self._lock:
            if key in self._entries:
                del self._entries[key]
                del self._display[key]
                self.save()
                logger.info(f"Memory: forgot '{original}' (total {self.count})")
                return True
        return False

    def apply(self, text: str) -> str:
        """Apply all learned corrections to a transcript. Longest phrases match first."""
        if not text or not self._entries:
            return text
        keys = sorted(self._entries.keys(), key=len, reverse=True)
        result = text
        for key in keys:
            if len(key) > len(result) or key not in result.lower():
                continue
            corrected = self._entries[key]
            result = re.sub(re.escape(key), lambda m: corrected, result, flags=re.IGNORECASE)
        return result

    def entries(self) -> List[Tuple[str, str]]:
        return [pair for pair in self._display.values()]