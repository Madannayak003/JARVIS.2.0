"""Fast, line-aware repository index used by JARVIS self-development tools.

The index is deliberately independent of the Gemini Live prompt.  Callers ask
for only the small source slices they need, and unchanged files are retained
between refreshes by modification time.
"""

from __future__ import annotations

import ast
from collections import Counter
import fnmatch
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "backups"}
_SOURCE_EXTENSIONS = {".py", ".html", ".css", ".js", ".json", ".cpp", ".md", ".txt", ".example"}
_SKIP_NAMES = {".env"}
_SKIP_PATTERNS = ("*.bak", "*.pyc", "*.pyo")
_BINARY_EXTENSIONS = {
    ".7z", ".avi", ".dll", ".exe", ".gif", ".ico", ".jpeg", ".jpg", ".mp3",
    ".mp4", ".png", ".so", ".wav", ".webp", ".woff", ".woff2", ".zip",
}


@dataclass
class Symbol:
    name: str
    kind: str
    start_line: int
    end_line: int
    signature: str = ""
    docstring: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "signature": self.signature,
            "docstring": self.docstring,
        }


@dataclass
class FileEntry:
    rel_path: str
    absolute_path: str
    mtime_ns: int
    line_count: int
    imports: list[str] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    parse_error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.rel_path,
            "line_count": self.line_count,
            "imports": self.imports,
            "symbols": [symbol.as_dict() for symbol in self.symbols],
            "parse_error": self.parse_error,
        }


def _is_allowed_file(path: Path) -> bool:
    if path.name in _SKIP_NAMES or path.suffix.lower() in _BINARY_EXTENSIONS:
        return False
    if any(fnmatch.fnmatch(path.name, pattern) for pattern in _SKIP_PATTERNS):
        return False
    try:
        if path.stat().st_size > 2_000_000:
            return False
    except OSError:
        return False
    return path.suffix.lower() in _SOURCE_EXTENSIONS


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    try:
        return ast.unparse(node.args)
    except Exception:
        return ""


class CodeIndex:
    """Incrementally indexed view of the repository."""

    def __init__(self, project_root: str | os.PathLike[str] = PROJECT_ROOT) -> None:
        self.project_root = Path(project_root).resolve()
        self._files: dict[str, FileEntry] = {}
        self._lock = threading.RLock()
        self.refresh()

    def _iter_files(self) -> Iterable[Path]:
        for root, dirs, files in os.walk(self.project_root):
            dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("."))
            for filename in sorted(files):
                path = Path(root) / filename
                if _is_allowed_file(path):
                    yield path

    def refresh(self) -> None:
        with self._lock:
            seen: set[str] = set()
            for path in self._iter_files():
                try:
                    stat = path.stat()
                    rel = path.relative_to(self.project_root).as_posix()
                except OSError:
                    continue
                seen.add(rel)
                old = self._files.get(rel)
                if old is not None and old.mtime_ns == stat.st_mtime_ns:
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                lines = text.splitlines()
                entry = FileEntry(rel, str(path), stat.st_mtime_ns, len(lines), lines=lines)
                if path.suffix.lower() == ".py":
                    try:
                        tree = ast.parse(text, filename=str(path))
                        entry.imports = []
                        for node in ast.walk(tree):
                            if isinstance(node, ast.Import):
                                entry.imports.extend(alias.name for alias in node.names)
                            elif isinstance(node, ast.ImportFrom):
                                entry.imports.append(node.module or "")
                        entry.symbols = self._symbols(tree, lines)
                    except SyntaxError as error:
                        entry.parse_error = f"{error.msg} (line {error.lineno})"
                self._files[rel] = entry
            for rel in set(self._files) - seen:
                self._files.pop(rel, None)

    @staticmethod
    def _symbols(tree: ast.AST, lines: list[str]) -> list[Symbol]:
        symbols: list[Symbol] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                signature = _signature(node)
            else:
                signature = ""
            end_line = getattr(node, "end_lineno", node.lineno)
            symbols.append(Symbol(
                node.name, kind, node.lineno, end_line, signature,
                ast.get_docstring(node) or "",
            ))
        # Fix method classification without relying on parent links.
        class_ranges = [(s.start_line, s.end_line) for s in symbols if s.kind == "class"]
        for symbol in symbols:
            if symbol.kind == "function" and any(start < symbol.start_line <= end for start, end in class_ranges):
                symbol.kind = "method"
        return sorted(symbols, key=lambda item: (item.start_line, item.name))

    def project_overview(self) -> dict[str, Any]:
        self.refresh()
        with self._lock:
            files = sorted(self._files)
            directories = Counter(
                str(Path(path).parent).replace(".", "") or "."
                for path in files
            )
            return {
                "project_root": str(self.project_root),
                "tree": files[:200],
                "directory_map": dict(sorted(directories.items())),
                "module_count": sum(path.endswith(".py") for path in files),
                "file_count": len(files),
                "total_lines": sum(entry.line_count for entry in self._files.values()),
                "key_entrypoints": [path for path in ("main.py", "run_jarvis.py", "voice/agent.py", "hud/web_bridge.py") if path in self._files],
            }

    def search_code(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        self.refresh()
        needle = str(query).casefold()
        if not needle or max_results <= 0:
            return []
        results: list[dict[str, Any]] = []
        with self._lock:
            for rel in sorted(self._files):
                entry = self._files[rel]
                for number, line in enumerate(entry.lines, 1):
                    if needle in line.casefold():
                        results.append({"file": rel, "line": number, "snippet": line})
                        if len(results) >= max_results:
                            return results
        return results

    def _safe_path(self, rel_path: str | os.PathLike[str]) -> tuple[Path, str]:
        raw = str(rel_path).replace("\\", "/")
        if not raw or raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
            raise ValueError("Path must be relative to the project root.")
        parts = Path(raw).parts
        if ".." in parts or ".env" in parts or any(part.startswith(".env") for part in parts):
            raise ValueError("Access to this path is denied.")
        path = (self.project_root / Path(*parts)).resolve()
        try:
            path.relative_to(self.project_root)
        except ValueError as error:
            raise ValueError("Path must remain inside the project root.") from error
        if path.name in _SKIP_NAMES:
            raise ValueError("Access to this path is denied.")
        return path, path.relative_to(self.project_root).as_posix()

    def read_lines(self, rel_path: str, start_line: int, end_line: int) -> str:
        if int(start_line) < 1 or int(end_line) < int(start_line):
            raise ValueError("Invalid line range.")
        path, rel = self._safe_path(rel_path)
        self.refresh()
        entry = self._files.get(rel)
        if entry is None:
            raise FileNotFoundError(rel)
        selected = entry.lines[int(start_line) - 1:int(end_line)]
        return "\n".join(f"{index}: {line}" for index, line in enumerate(selected, int(start_line)))

    def find_symbol(self, name: str) -> list[dict[str, Any]]:
        self.refresh()
        target = str(name).strip()
        if not target:
            return []
        results: list[dict[str, Any]] = []
        with self._lock:
            for rel, entry in sorted(self._files.items()):
                for symbol in entry.symbols:
                    if symbol.name == target:
                        results.append({"file": rel, **symbol.as_dict()})
                # Skill actions are string registrations rather than AST symbols.
                if entry.lines:
                    for number, line in enumerate(entry.lines, 1):
                        if re.search(rf"register\(\s*[\"']{re.escape(target)}[\"']", line):
                            results.append({"file": rel, "name": target, "kind": "skill_action", "start_line": number, "end_line": number, "signature": "", "docstring": ""})
        return results


_INDEX: CodeIndex | None = None
_INDEX_LOCK = threading.Lock()


def get_code_index() -> CodeIndex:
    global _INDEX
    with _INDEX_LOCK:
        if _INDEX is None:
            _INDEX = CodeIndex()
        else:
            _INDEX.refresh()
        return _INDEX


def project_overview() -> dict[str, Any]:
    return get_code_index().project_overview()


def search_code(query: str, max_results: int = 20) -> list[dict[str, Any]]:
    return get_code_index().search_code(query, max_results)


def read_lines(rel_path: str, start_line: int, end_line: int) -> str:
    return get_code_index().read_lines(rel_path, start_line, end_line)


def find_symbol(name: str) -> list[dict[str, Any]]:
    return get_code_index().find_symbol(name)
