"""Structured, non-blocking runtime error capture for JARVIS."""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
import threading
import time
import traceback
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .code_index import PROJECT_ROOT, get_code_index


ERROR_LOG = PROJECT_ROOT / "self_dev" / "error_log.jsonl"
MAX_HISTORY = 25
COOLDOWN_SECONDS = 120.0
MAX_FIX_ATTEMPTS = 2


@dataclass
class ErrorRecord:
    id: str
    timestamp: str
    source: str
    exception_type: str
    message: str
    traceback_text: str
    category: str = ""
    action: str = ""
    frames: list[dict[str, Any]] = field(default_factory=list)
    status: str = "detected"
    signature: str = ""
    fix_attempts: int = 0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


_history: deque[ErrorRecord] = deque(maxlen=MAX_HISTORY)
_last_seen: dict[str, float] = {}
_attempts: dict[str, int] = {}
_lock = threading.RLock()
_installed = False
_previous_sys_hook = None
_previous_thread_hook = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _signature(tb: traceback.StackSummary, exception_type: str) -> str:
    frame = next((item for item in reversed(tb) if str(item.filename).startswith(str(PROJECT_ROOT))), None)
    location = f"{frame.filename}:{frame.lineno}" if frame else "unknown"
    return f"{location}:{exception_type}"


def _frame_data(tb: traceback.StackSummary) -> list[dict[str, Any]]:
    index = get_code_index()
    frames: list[dict[str, Any]] = []
    root_text = str(PROJECT_ROOT).casefold()
    for frame in tb:
        path = Path(frame.filename).resolve()
        if root_text not in str(path).casefold():
            continue
        try:
            relative = path.relative_to(PROJECT_ROOT).as_posix()
            start = max(1, int(frame.lineno) - 15)
            end = int(frame.lineno) + 15
            source = index.read_lines(relative, start, end)
        except Exception:
            relative = str(path)
            source = ""
        frames.append({
            "file": str(path),
            "relative_file": relative,
            "line": int(frame.lineno),
            "function": frame.name,
            "code": frame.line or "",
            "surrounding_code": source,
        })
    return frames


def _resolved_frame(path: str | Path, line: int, function: str, role: str = "") -> dict[str, Any] | None:
    """Resolve a synthetic or stack frame through the project code index."""
    try:
        resolved = Path(path).resolve()
        if str(PROJECT_ROOT).casefold() not in str(resolved).casefold():
            return None
        relative = resolved.relative_to(PROJECT_ROOT).as_posix()
        index = get_code_index()
        start = max(1, int(line) - 15)
        end = int(line) + 15
        source = index.read_lines(relative, start, end)
        frame = {
            "file": str(resolved),
            "relative_file": relative,
            "line": int(line),
            "function": function,
            "code": "",
            "surrounding_code": source,
        }
        if role:
            frame["role"] = role
        return frame
    except Exception:
        return None


def _failure_frames(handler: Any = None) -> list[dict[str, Any]]:
    """Include the registered handler and the registry/dispatcher callsite."""
    frames = _frame_data(traceback.extract_stack()[:-1])
    for frame in frames:
        if frame.get("relative_file") == "core/registry.py" and frame.get("function") == "execute":
            frame["role"] = "dispatcher_callsite"
    if callable(handler):
        try:
            filename = inspect.getsourcefile(handler)
            line = inspect.getsourcelines(handler)[1]
            resolved = _resolved_frame(filename, line, getattr(handler, "__name__", "handler"), "handler")
            if resolved and not any(
                item.get("file") == resolved.get("file") and item.get("line") == resolved.get("line")
                for item in frames
            ):
                frames.append(resolved)
        except (OSError, TypeError):
            pass
    return frames


def _append_log(record: ErrorRecord) -> None:
    try:
        ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        with ERROR_LOG.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record.as_dict(), ensure_ascii=False) + "\n")
    except OSError:
        # Error handling must never become the new runtime failure.
        pass


def record_exception(error: BaseException, source: str = "runtime", tb=None) -> ErrorRecord | None:
    """Capture an exception, deduplicating noisy repeats during the cooldown."""
    try:
        actual_tb = tb or error.__traceback__
        summary = traceback.extract_tb(actual_tb) if actual_tb else traceback.StackSummary.from_list([])
        exception_type = type(error).__name__
        signature = _signature(summary, exception_type)
        now = time.monotonic()
        with _lock:
            previous = _last_seen.get(signature, 0.0)
            if now - previous < COOLDOWN_SECONDS:
                return next((item for item in reversed(_history) if item.signature == signature), None)
            _last_seen[signature] = now
            record = ErrorRecord(
                id=hashlib.sha1(f"{_now()}:{signature}:{error}".encode("utf-8", "replace")).hexdigest()[:16],
                timestamp=_now(),
                source=str(source),
                exception_type=exception_type,
                message=str(error),
                traceback_text="".join(traceback.format_exception(type(error), error, actual_tb)),
                frames=_frame_data(summary),
                signature=signature,
                fix_attempts=_attempts.get(signature, 0),
            )
            _history.append(record)
            _append_log(record)
            return record
    except Exception:
        return None


def record_skill_error(skill: str, error: BaseException) -> ErrorRecord | None:
    return record_exception(error, source=f"skill:{skill}")


def record_skill_failure(
    action: str,
    result: Any,
    *,
    handler: Any = None,
    source_category: str = "skill",
) -> ErrorRecord | None:
    """Capture a reported skill failure even when no Python exception escaped."""
    if not (
        result is False
        or (
            isinstance(result, dict)
            and (result.get("ok") is False or result.get("status") == "failed")
        )
    ):
        return None
    action_name = str(action or "unknown").strip() or "unknown"
    category = str(source_category or "skill").strip() or "skill"
    message = (
        str(result.get("message") or result.get("error") or "The skill reported failure.")
        if isinstance(result, dict)
        else "The skill reported failure."
    )
    signature = f"{category}:{action_name}:SkillExecutionFailure"
    now = time.monotonic()
    try:
        with _lock:
            previous = _last_seen.get(signature, 0.0)
            if now - previous < COOLDOWN_SECONDS:
                return next((item for item in reversed(_history) if item.signature == signature), None)
            _last_seen[signature] = now
            record = ErrorRecord(
                id=hashlib.sha1(f"{_now()}:{signature}:{message}".encode("utf-8", "replace")).hexdigest()[:16],
                timestamp=_now(),
                source=f"{category}:{action_name}",
                exception_type="SkillExecutionFailure",
                message=message,
                traceback_text="",
                category=category,
                action=action_name,
                frames=_failure_frames(handler),
                signature=signature,
                fix_attempts=_attempts.get(signature, 0),
            )
            _history.append(record)
            _append_log(record)
            return record
    except Exception:
        return None


def recent_errors() -> list[ErrorRecord]:
    with _lock:
        return list(_history)


def latest_error() -> ErrorRecord | None:
    with _lock:
        return _history[-1] if _history else None


def can_attempt_fix(record_or_signature: ErrorRecord | str) -> bool:
    signature = record_or_signature.signature if isinstance(record_or_signature, ErrorRecord) else str(record_or_signature)
    with _lock:
        return _attempts.get(signature, 0) < MAX_FIX_ATTEMPTS


def note_fix_attempt(record: ErrorRecord) -> bool:
    with _lock:
        count = _attempts.get(record.signature, 0)
        if count >= MAX_FIX_ATTEMPTS:
            return False
        count += 1
        _attempts[record.signature] = count
        record.fix_attempts = count
        return True


def update_status(record: ErrorRecord, status: str) -> ErrorRecord:
    if status not in {"detected", "diagnosing", "patch_ready", "fixed", "rolled_back", "skipped"}:
        raise ValueError(f"Unsupported error status: {status}")
    record.status = status
    return record


def _sys_hook(exc_type, exc_value, exc_tb):
    try:
        if exc_value is not None:
            record_exception(exc_value, "sys.excepthook", exc_tb)
    finally:
        if _previous_sys_hook and _previous_sys_hook is not _sys_hook:
            _previous_sys_hook(exc_type, exc_value, exc_tb)


def _thread_hook(args):
    try:
        if args.exc_value is not None:
            record_exception(args.exc_value, f"thread:{args.thread.name}", args.exc_traceback)
    finally:
        if _previous_thread_hook and _previous_thread_hook is not _thread_hook:
            _previous_thread_hook(args)


def install_error_hooks() -> None:
    global _installed, _previous_sys_hook, _previous_thread_hook
    with _lock:
        if _installed:
            return
        _previous_sys_hook = sys.excepthook
        sys.excepthook = _sys_hook
        if hasattr(threading, "excepthook"):
            _previous_thread_hook = threading.excepthook
            threading.excepthook = _thread_hook
        _installed = True


def monitor_status() -> dict[str, Any]:
    latest = latest_error()
    return {
        "count": len(recent_errors()),
        "latest_status": latest.status if latest else "IDLE",
        "latest_error_id": latest.id if latest else None,
        "latest_signature": latest.signature if latest else None,
    }
