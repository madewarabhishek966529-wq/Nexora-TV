"""Tiny directory-rooted file store (UTF-8, CRLF-preserving)."""
from __future__ import annotations

import glob
import os


class Storage:
    def __init__(self, root: str) -> None:
        self.root = root

    def _abs(self, filepath: str) -> str:
        return os.path.join(self.root, filepath)

    def exists(self, filepath: str) -> bool:
        return os.path.exists(self._abs(filepath))

    def list(self, pattern: str) -> list[str]:
        """Return sorted, root-relative posix paths matching a glob (``**`` supported)."""
        pattern = pattern.lstrip("./") if pattern.startswith("./") else pattern
        found = glob.glob(os.path.join(self.root, pattern), recursive=True)
        rel = [os.path.relpath(p, self.root).replace(os.sep, "/") for p in found if os.path.isfile(p)]
        return sorted(rel)

    def load(self, filepath: str) -> str:
        with open(self._abs(filepath), encoding="utf8", newline="") as fh:
            return fh.read()

    def save(self, filepath: str, content: str) -> None:
        target = self._abs(filepath)
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        with open(target, "w", encoding="utf8", newline="") as fh:
            fh.write(content)

    def append(self, filepath: str, content: str) -> None:
        target = self._abs(filepath)
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        with open(target, "a", encoding="utf8", newline="") as fh:
            fh.write(content)
