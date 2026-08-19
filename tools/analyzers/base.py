"""Base compartida para los analizadores del proyecto.

Provee el contexto (raíz, opciones, índice cacheado), utilidades de lectura
de archivos y las reglas de qué archivos se consideran parte del proyecto.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

IGNORED_PARTS = {
    "node_modules",
    ".git",
    ".pytest_cache",
    "__pycache__",
    ".venv",
    ".analysis",
    "docs/analysis",
    "data",
}

TRACKED_GLOBS = [
    "*.py",
    "app/**/*.py",
    "tools/**/*.py",
    "tests/**/*.py",
    "tests/**/*.js",
    "web/**/*.js",
    "web/**/*.css",
    "web/*.html",
    "web/*.json",
    "web/sw.js",
    "requirements.txt",
    "package.json",
    "README.md",
    "AGENTS.md",
]

MARKERS = ("TODO", "FIXME", "HACK", "XXX")


class Context:
    def __init__(self, root: Path, options: dict):
        self.root = root
        self.options = options
        self.index_path = root / ".analysis" / "index.json"
        self.index = self._load_index()

    def _load_index(self) -> dict:
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "files" in data:
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"version": 1, "generated_at": None, "files": {}}

    def tracked_files(self) -> dict[str, Path]:
        files: dict[str, Path] = {}
        for pattern in TRACKED_GLOBS:
            for path in self.root.glob(pattern):
                rel = str(path.relative_to(self.root)).replace("\\", "/")
                if any(part in IGNORED_PARTS for part in path.parts):
                    continue
                if path.is_file():
                    files.setdefault(rel, path)
        return files

    def read(self, rel_path: str) -> str:
        path = self.root / rel_path
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")

    def readlines(self, rel_path: str) -> list[str]:
        return self.read(rel_path).splitlines()

    def hash_of(self, rel_path: str) -> str | None:
        path = self.root / rel_path
        if not path.exists():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def refresh_index(self) -> None:
        files: dict[str, dict] = {}
        for rel, path in self.tracked_files().items():
            content = path.read_text(encoding="utf-8", errors="replace")
            files[rel] = {
                "hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "lines": len(content.splitlines()),
            }
        self.index["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        self.index["files"] = files
        self.save_index()

    def save_index(self) -> None:
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(json.dumps(self.index, indent=2, ensure_ascii=False), encoding="utf-8")


def python_files(ctx: Context, start: str) -> list[str]:
    base = ctx.root / start
    if base.is_dir():
        return sorted(
            str(p.relative_to(ctx.root)).replace("\\", "/")
            for p in base.glob("*.py")
            if p.name != "__init__.py"
        )
    return []
