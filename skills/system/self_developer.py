"""Voice/type-accessible commands for JARVIS's safe self-development engine."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from core.registry import get_skill_category, list_skills, register
from config.settings import SELF_DEV_MODE_OPTIONS, get_self_dev_mode, set_self_dev_mode
from self_dev.auto_fixer import get_fixer
from self_dev.code_index import get_code_index
from self_dev.error_monitor import latest_error, recent_errors


_SELF_FIX_TERMS = (
    "fix",
    "repair",
    "debug",
    "diagnose",
    "explain",
    "why did",
    "why didn't",
    "why didnt",
    "not working",
    "failed",
    "error",
    "undo last fix",
    "rollback last fix",
    "project health",
    "health check",
    "check project",
    "search code",
    "inspect code",
    "how many",
    "skills",
    "skill count",
    "skill list",
    "in this project",
)
_JARVIS_CONTEXT = (
    "jarvis",
    "self",
    "skill",
    "capability",
    "dispatcher",
    "router",
    "lock screen",
    "lock the screen",
    "last fix",
    "recent error",
)
_EXTERNAL_PROJECT_CONTEXT = (
    "html",
    "css",
    "javascript",
    "typescript",
    "react",
    "website",
    "webapp",
    "external project",
    "my project",
    "the project",
)


def is_self_developer_request(command: str) -> bool:
    """Return whether a phrase is about repairing JARVIS itself."""
    text = str(command or "").strip().casefold()
    if not text or not any(term in text for term in _SELF_FIX_TERMS):
        return False
    if any(marker in text for marker in _EXTERNAL_PROJECT_CONTEXT) and not any(
        marker in text for marker in _JARVIS_CONTEXT
    ):
        return False
    if text in {"fix it", "fix that", "fix the issue", "fix this", "debug it", "repair it"}:
        return True
    return any(marker in text for marker in _JARVIS_CONTEXT) or not any(
        marker in text for marker in _EXTERNAL_PROJECT_CONTEXT
    )


def self_developer_operation(command: str) -> str:
    """Map natural self-development language to one reviewed operation."""
    text = str(command or "").strip().casefold().replace("_", " ")
    if ("inspect" in text or "check" in text) and ("fix" in text or "repair" in text) and (".py" in text or "skills/" in text):
        return "inspect_and_fix"
    if "project health" in text or "health check" in text or "check project" in text:
        return "project_health"
    if "how many" in text and "skill" in text or "list skills" in text or "skill list" in text:
        return "list_skills"
    if "project overview" in text or "architecture" in text or "how many" in text and "file" in text:
        return "project_overview"
    if "read file" in text or "show file" in text or "line" in text and ".py" in text:
        return "read_file"
    if "search code" in text or "inspect code" in text or "explain code" in text:
        return "search_code"
    if "undo" in text or "rollback" in text:
        return "rollback_last_fix"
    if "apply" in text and "fix" in text:
        return "apply_pending_fix"
    if "fix" in text or "repair" in text:
        return "diagnose_and_fix"
    if "diagnos" in text or "explain" in text or "why" in text:
        return "diagnose_last_error"
    return "diagnose_and_fix"


def _message(result: dict, message: str) -> dict:
    result["message"] = message
    return result


def project_health() -> dict:
    index = get_code_index()
    from skills.loader import loader_info

    loader = loader_info()
    syntax_errors = []
    undefined_names = []
    from self_dev.auto_fixer import _undefined_name_findings

    for rel, entry in sorted(index._files.items()):
        if rel.endswith(".py") and entry.parse_error:
            syntax_errors.append({"file": rel, "error": entry.parse_error})
        if rel.endswith(".py") and not entry.parse_error:
            try:
                source = Path(entry.absolute_path).read_text(encoding="utf-8", errors="replace")
                for finding in _undefined_name_findings(source):
                    undefined_names.append({"file": rel, **finding})
            except OSError as error:
                undefined_names.append({"file": rel, "kind": "read_error", "message": str(error)})
    latest = latest_error()
    return {
        "ok": not syntax_errors and not undefined_names,
        "overview": index.project_overview(),
        "skill_count": loader["loaded_count"] or loader["configured_count"],
        "loaded_skill_modules": loader["loaded"],
        "syntax_errors": syntax_errors,
        "undefined_name_issues": undefined_names,
        "recent_error_count": len(recent_errors()),
        "latest_error": latest.as_dict() if latest else None,
    }


def project_overview() -> dict:
    index = get_code_index()
    overview = index.project_overview()
    from skills.loader import loader_info

    loader = loader_info()
    registered = sorted(list_skills())
    overview.update({
        "configured_skill_module_count": loader["configured_count"],
        "loaded_skill_module_count": loader["loaded_count"],
        "configured_skill_modules": loader["configured"],
        "loaded_skill_modules": loader["loaded"],
        "failed_skill_modules": loader["failed"],
        "registered_capability_action_count": len(registered),
        "registered_capability_actions": registered,
    })
    return overview


def list_skill_inventory() -> dict:
    from skills.loader import loader_info

    loader = loader_info()
    registered = sorted(list_skills())
    grouped: dict[str, list[str]] = {}
    for action in registered:
        grouped.setdefault(get_skill_category(action) or "uncategorized", []).append(action)
    return {
        "ok": True,
        "skill_count": loader["loaded_count"] or loader["configured_count"],
        "loaded_skill_modules": loader["loaded"],
        "configured_skill_modules": loader["configured"],
        "failed_skill_modules": loader["failed"],
        "registered_action_count": len(registered),
        "registered_actions": registered,
        "actions_by_category": grouped,
    }


def _file_from_command(command: str) -> str:
    match = re.search(r"((?:[A-Za-z]:[\\/])?[^\s,:'\"]+\.py)", str(command or ""), re.IGNORECASE)
    return match.group(1).replace("\\", "/") if match else ""


def self_developer_action(data=None):
    data = data if isinstance(data, dict) else {}
    command = str(data.get("command", ""))
    requested = str(data.get("operation", data.get("sub_action", ""))).strip().lower()
    if not requested or requested == "diagnose_and_fix":
        requested = self_developer_operation(command or requested or "project_overview")
    explicit_operations = {
        "project_overview", "list_skills", "search_code", "read_file", "find_symbol",
        "project_health", "last_error", "inspect_and_fix", "apply_pending_fix",
        "rollback_last_fix", "fix_last_error", "set_self_dev_mode",
    }
    if requested not in explicit_operations and (
        requested in {"fix issue", "fix the issue"} or is_self_developer_request(requested)
    ):
        requested = self_developer_operation(requested)
    aliases = {
        "overview": "project_overview",
        "health": "project_health",
        "inspect": "read_file",
        "read": "read_file",
        "read_lines": "read_file",
        "diagnose": "last_error",
        "diagnose_last_error": "last_error",
        "fix": "inspect_and_fix" if data.get("file_path") or data.get("file") else "fix_last_error",
        "apply": "apply_pending_fix",
        "rollback": "rollback_last_fix",
    }
    action = aliases.get(requested, requested)
    if action == "diagnose_and_fix":
        action = "inspect_and_fix" if data.get("file_path") or data.get("file") else "fix_last_error"

    if action == "list_skills":
        return _message(list_skill_inventory(), "Loaded skills and registered actions listed.")
    if action == "project_overview":
        return _message(project_overview(), "Project overview ready.")

    if requested == "diagnose_and_fix":
        action = "fix_last_error"
    index = get_code_index()
    if action == "project_health":
        return _message(project_health(), "Project health scan completed.")
    if action in {"search", "search_code"}:
        query = str(data.get("query", "")).strip()
        return _message({"ok": True, "results": index.search_code(query, int(data.get("max_results", 20)))}, f"Found matches for {query!r}.")
    if action in {"symbol", "find_symbol"}:
        name = str(data.get("name", data.get("symbol", ""))).strip()
        return _message({"ok": True, "results": index.find_symbol(name)}, f"Symbol lookup completed for {name}.")
    if action in {"read_file"}:
        file_path = str(data.get("file_path", data.get("file", ""))).strip() or _file_from_command(command)
        start_line = int(data.get("start_line", 1))
        end_line = int(data.get("end_line", start_line + 399))
        source = index.read_lines(file_path, start_line, end_line)
        return _message({"ok": True, "file": file_path, "source": source}, "Source lines loaded.")
    if action in {"last_error", "diagnose", "diagnose_last_error"}:
        error = latest_error()
        return _message({"ok": bool(error), "error": error.as_dict() if error else None}, "Latest error loaded." if error else "No runtime errors have been captured.")
    if action in {"fix", "fix_last_error"}:
        fixer = get_fixer()
        if fixer.mode == "off":
            return _message({"ok": False, "status": "disabled"}, "Self-development fixes are disabled.")
        proposal = fixer.prepare_fix(
            latest_error(),
            data.get("proposal"),
            user_turn_token=data.get("_user_turn_token"),
        )
        if proposal and fixer.mode == "safe_auto":
            result = fixer.apply_pending_fix(confirmed=True)
            return _message(result, "Self-fix applied and verified." if result.get("ok") else result.get("error", "Self-fix was not applied."))
        return _message({"ok": bool(proposal), "proposal": proposal.__dict__ if proposal else None}, "A verified fix plan is ready for confirmation." if proposal else "No safe fix plan could be prepared.")
    if action == "inspect_and_fix":
        file_path = str(data.get("file_path", data.get("file", ""))).strip() or _file_from_command(command)
        fixer = get_fixer()
        proposal = fixer.prepare_fix(
            proposal=data.get("proposal"),
            target_file=file_path or None,
            query=str(data.get("query", command)),
            user_turn_token=data.get("_user_turn_token"),
        )
        if proposal and fixer.mode == "safe_auto":
            result = fixer.apply_pending_fix(confirmed=True)
            return _message(result, "Self-fix applied and verified." if result.get("ok") else result.get("error", "Self-fix was not applied."))
        pending = {
            "ok": bool(proposal),
            "status": "patch_ready" if proposal else "no_safe_fix",
            "file": proposal.file if proposal else file_path,
            "line": (
                (fixer.pending_diagnosis or {}).get("findings", [{}])[0].get("line")
                if proposal and fixer.pending_diagnosis and (fixer.pending_diagnosis.get("findings") or [])
                else None
            ),
            "proposal": proposal.__dict__ if proposal else None,
        }
        if proposal and fixer.mode == "ask":
            pending.update({
                "awaiting_user_confirmation": True,
                "message": (
                    "STOP here. Report the exact file, line, and proposed change to the user, "
                    "and wait for the user's next turn to confirm before calling apply_pending_fix."
                ),
            })
            return pending
        return _message(pending, "No safe fix plan could be prepared.")
    if action in {"apply", "apply_pending_fix"}:
        explicit_apply = (
            bool(data.get("confirmed", False))
            or action == "apply_pending_fix"
            or "apply" in command.casefold()
            or "yes fix" in command.casefold()
        )
        result = get_fixer().apply_pending_fix(
            confirmed=explicit_apply,
            user_turn_token=data.get("_user_turn_token"),
        )
        return _message(result, "Self-fix applied and verified." if result.get("ok") else result.get("error", "Self-fix was not applied."))
    if action in {"undo", "rollback", "rollback_last_fix"}:
        result = get_fixer().rollback_last_fix()
        return _message(result, "The last self-fix was rolled back." if result.get("ok") else result.get("error", "No self-fix was rolled back."))
    if action in {"mode", "set_mode", "set_self_dev_mode"}:
        mode = set_self_dev_mode(str(data.get("mode", "ask")))
        return _message({"ok": True, "self_dev_mode": mode}, f"Self-development mode set to {mode}.")
    return _message({"ok": False, "error": f"Unknown self-development operation: {action}"}, "Unknown self-development operation.")


for _action in (
    "self_developer", "project_health", "inspect_codebase", "diagnose_last_error",
    "fix_last_error", "apply_pending_fix", "undo_last_fix", "set_self_dev_mode",
):
    register(_action, self_developer_action, category="system")
