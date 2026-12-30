"""Non-bypassable filesystem guardrails for self-development."""

from __future__ import annotations

import os
from pathlib import Path


DENIED_RELATIVE_PATHS = {
    ".env",
    "self_dev/auto_fixer.py",
    "self_dev/guardrails.py",
}
DENIED_PARTS = {".git", "backups"}
CORE_FILES = {"main.py", "voice/agent.py", "hud/web_bridge.py", "config/settings.py"}
_CREDENTIAL_WORDS = ("credential", "token", "secret", "password", "passwd", "api_key", "apikey", "private_key")


def _root(root: str | os.PathLike[str]) -> Path:
    return Path(root).resolve()


def normalize_target(root: str | os.PathLike[str], path: str | os.PathLike[str]) -> tuple[Path, str]:
    project_root = _root(root)
    raw = str(path).replace("\\", "/")
    if ".." in Path(raw).parts:
        raise PermissionError("Path traversal is not permitted for self-fixes.")
    target = (project_root / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
    try:
        relative = target.relative_to(project_root).as_posix()
    except ValueError as error:
        raise PermissionError("Self-fix target must remain inside the project root.") from error
    parts = set(relative.split("/"))
    lowered = relative.casefold()
    if any(part in DENIED_PARTS for part in parts) or relative in DENIED_RELATIVE_PATHS:
        raise PermissionError(f"Self-fix target is protected: {relative}")
    if target.name.casefold() == ".env" or target.name.casefold().endswith((".pem", ".key", ".p12")):
        raise PermissionError(f"Credential or environment file is protected: {relative}")
    if any(word in lowered for word in _CREDENTIAL_WORDS):
        raise PermissionError(f"Credential-like path is protected: {relative}")
    return target, relative


def validate_target(root: str | os.PathLike[str], path: str | os.PathLike[str]) -> str:
    return normalize_target(root, path)[1]


def is_core_file(relative_path: str) -> bool:
    return str(relative_path).replace("\\", "/") in CORE_FILES


def can_modify(root: str | os.PathLike[str], path: str | os.PathLike[str], mode: str, confirmed: bool = False) -> tuple[bool, str]:
    try:
        relative = validate_target(root, path)
    except PermissionError as error:
        return False, str(error)
    if is_core_file(relative) and not confirmed:
        return False, f"Core file requires explicit confirmation: {relative}"
    if mode == "off":
        return False, "Self-development mode is off."
    if mode == "ask" and not confirmed:
        return False, "Ask mode requires explicit confirmation before modifying files."
    return True, relative
