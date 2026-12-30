"""Verification-gated surgical patching with automatic rollback."""

from __future__ import annotations

import ast
import builtins
import difflib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from .code_index import PROJECT_ROOT, get_code_index
from .error_monitor import ErrorRecord, can_attempt_fix, latest_error, note_fix_attempt, update_status
from .guardrails import can_modify, normalize_target


@dataclass
class PatchProposal:
    file: str
    old_snippet: str
    new_snippet: str
    explanation: str = ""
    reason: str = "self-development fix"

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "PatchProposal":
        return cls(
            file=str(value.get("file", value.get("file_path", value.get("path", "")))),
            old_snippet=str(value.get("old_snippet", "")),
            new_snippet=str(value.get("new_snippet", "")),
            explanation=str(value.get("explanation", "")),
            reason=str(value.get("reason", "self-development fix")),
        )


def _undefined_name_findings(source: str) -> list[dict[str, Any]]:
    """Find simple unresolved names without importing or executing a file."""
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [{"kind": "syntax_error", "line": error.lineno or 1, "message": error.msg}]

    builtins_set = set(dir(builtins))
    module_names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                module_names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    module_names.add(target.id)

    findings: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    function_nodes: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_nodes.append(node)
        elif isinstance(node, ast.ClassDef):
            function_nodes.extend(
                child for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            )
    for function in function_nodes:
        local_names = set(module_names)
        local_names.update(arg.arg for arg in (
            list(function.args.posonlyargs)
            + list(function.args.args)
            + list(function.args.kwonlyargs)
        ))
        if function.args.vararg:
            local_names.add(function.args.vararg.arg)
        if function.args.kwarg:
            local_names.add(function.args.kwarg.arg)
        nested_ranges = [
            (int(node.lineno), int(getattr(node, "end_lineno", node.lineno)))
            for node in ast.walk(function)
            if node is not function and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
        ]
        for node in ast.walk(function):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                local_names.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    local_names.add(alias.asname or alias.name.split(".")[0])
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local_names.add(node.name)
                local_names.update(arg.arg for arg in (
                    list(node.args.posonlyargs)
                    + list(node.args.args)
                    + list(node.args.kwonlyargs)
                ))
                if node.args.vararg:
                    local_names.add(node.args.vararg.arg)
                if node.args.kwarg:
                    local_names.add(node.args.kwarg.arg)
            elif isinstance(node, ast.Lambda):
                local_names.update(arg.arg for arg in (
                    list(node.args.posonlyargs)
                    + list(node.args.args)
                    + list(node.args.kwonlyargs)
                ))
            elif isinstance(node, ast.ExceptHandler) and node.name:
                local_names.add(node.name)
        for node in ast.walk(function):
            if not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
                continue
            if any(start <= int(node.lineno) <= end for start, end in nested_ranges):
                continue
            if node.id in local_names or node.id in builtins_set:
                continue
            key = (node.id, int(node.lineno))
            if key in seen:
                continue
            seen.add(key)
            findings.append({
                "kind": "undefined_name",
                "name": node.id,
                "line": int(node.lineno),
                "function": function.name,
                "message": f"Name '{node.id}' is not defined in {function.name}.",
            })
    return findings


class AutoFixer:
    def __init__(self, project_root: str | Path = PROJECT_ROOT, router: Any = None, mode: str = "ask") -> None:
        self.project_root = Path(project_root).resolve()
        self.router = router
        self.mode = mode if mode in {"off", "ask", "safe_auto"} else "ask"
        self.pending_fix: PatchProposal | None = None
        self.pending_record: ErrorRecord | None = None
        self._pending_turn_token: str | None = None
        self.pending_diagnosis: dict[str, Any] | None = None

    @staticmethod
    def _log(message: str) -> None:
        print(f"[SELF-DEV] {message}")

    @property
    def history_path(self) -> Path:
        return self.project_root / "self_dev" / "fix_history.json"

    def _history(self) -> list[dict[str, Any]]:
        try:
            value = json.loads(self.history_path.read_text(encoding="utf-8"))
            return value if isinstance(value, list) else []
        except (OSError, ValueError, TypeError):
            return []

    def _write_history(self, history: list[dict[str, Any]]) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.history_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(self.history_path)

    def _diagnose_target(self, file_path: str, query: str = "") -> dict[str, Any]:
        target, relative = normalize_target(self.project_root, file_path)
        self._log(f"target={relative}")
        if not target.is_file():
            raise FileNotFoundError(relative)
        source = target.read_text(encoding="utf-8")
        findings = _undefined_name_findings(source)
        parse_error = None
        try:
            ast.parse(source, filename=str(target))
        except SyntaxError as error:
            parse_error = f"{error.msg} (line {error.lineno})"
        try:
            numbered = get_code_index().read_lines(relative, 1, max(1, len(source.splitlines())))
        except Exception:
            numbered = "\n".join(f"{number}: {line}" for number, line in enumerate(source.splitlines(), 1))
        self._log(f"static_findings={len(findings)} parse_error={parse_error or 'none'}")
        return {
            "file": relative,
            "absolute_file": str(target),
            "query": str(query or ""),
            "findings": findings,
            "line_numbered_source": numbered,
            "source": source,
        }

    def _static_record(self, diagnosis: dict[str, Any]) -> ErrorRecord | None:
        findings = diagnosis.get("findings") or []
        if not findings:
            return None
        finding = findings[0]
        signature = f"static:{diagnosis['file']}:{finding.get('line')}:{finding.get('name', finding.get('kind'))}"
        return ErrorRecord(
            id=uuid4().hex[:16],
            timestamp=datetime.now(timezone.utc).isoformat(),
            source="self_dev:static_analysis",
            exception_type="StaticAnalysisFailure",
            message=str(finding.get("message", "Static analysis found an issue.")),
            traceback_text="",
            category="static_analysis",
            action="inspect_and_fix",
            frames=[{
                "relative_file": diagnosis["file"],
                "file": diagnosis["absolute_file"],
                "line": finding.get("line", 1),
                "function": finding.get("function", ""),
                "code": diagnosis["line_numbered_source"].splitlines()[int(finding.get("line", 1)) - 1]
                if diagnosis["line_numbered_source"].splitlines()
                and int(finding.get("line", 1)) <= len(diagnosis["line_numbered_source"].splitlines())
                else "",
            }],
            signature=signature,
        )

    def _proposal_from_findings(self, diagnosis: dict[str, Any]) -> PatchProposal | None:
        for finding in diagnosis.get("findings", []):
            if finding.get("kind") != "undefined_name":
                continue
            name = str(finding.get("name", ""))
            source = str(diagnosis.get("source", ""))
            candidates = set(re.findall(r"\b[A-Za-z_]\w*\b", source)) - {name}
            matches = difflib.get_close_matches(name, sorted(candidates), n=1, cutoff=0.72)
            if not matches:
                continue
            replacement = matches[0]
            self._log(f"static_patch={name}->{replacement} line={finding.get('line')}")
            return PatchProposal(
                file=str(diagnosis["file"]),
                old_snippet=name,
                new_snippet=replacement,
                explanation=f"Replace undefined name {name!r} with the closest local name {replacement!r}.",
                reason="static undefined-name analysis",
            )
        return None

    @staticmethod
    def _extract_json(value: Any) -> dict[str, Any] | None:
        if isinstance(value, dict):
            for key in ("proposal", "patch", "data"):
                if isinstance(value.get(key), dict):
                    return value[key]
            value = value.get("text", value.get("content", value))
        elif hasattr(value, "text"):
            value = getattr(value, "text", "")
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            parsed = json.loads(cleaned[start:end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None

    def prepare_fix(
        self,
        record: ErrorRecord | None = None,
        proposal: PatchProposal | dict[str, Any] | None = None,
        *,
        target_file: str | None = None,
        query: str = "",
        user_turn_token: str | None = None,
    ) -> PatchProposal | None:
        diagnosis = None
        if target_file:
            try:
                diagnosis = self._diagnose_target(target_file, query)
            except Exception as error:
                self._log(f"inspection_failed={error}")
                return None
        if record is None and diagnosis is None:
            record = latest_error()
            self._log(f"latest_error={'present' if record else 'absent'}")
        if record is None and diagnosis is not None:
            record = self._static_record(diagnosis)
        if record is None:
            self._log("no diagnostic record or target file; cannot prepare a fix")
            return None
        record = record or latest_error()
        if record is None:
            return None
        update_status(record, "diagnosing")
        if diagnosis is None and record.frames:
            frame_file = record.frames[-1].get("relative_file") or record.frames[-1].get("file")
            if frame_file:
                try:
                    diagnosis = self._diagnose_target(str(frame_file), record.message)
                except Exception as error:
                    self._log(f"frame_inspection_failed={error}")
        if proposal is None and self.router is not None:
            prompt = self._repair_prompt(record, diagnosis)
            try:
                try:
                    response = self.router.generate(prompt, capability="coding")
                except TypeError:
                    response = self.router.generate(prompt)
                self._log(f"router_response={'present' if response is not None else 'empty'}")
                parsed = self._extract_json(response)
                if parsed is None:
                    self._log("json_extraction_failed= no valid object found")
                else:
                    proposal = PatchProposal.from_dict(parsed)
            except Exception as error:
                self._log(f"router_failed={type(error).__name__}: {error}")
                proposal = None
        if proposal is None and diagnosis is not None:
            proposal = self._proposal_from_findings(diagnosis)
        if isinstance(proposal, dict):
            proposal = PatchProposal.from_dict(proposal)
        if not isinstance(proposal, PatchProposal) or not proposal.file or not proposal.old_snippet:
            self._log("proposal_invalid_or_missing")
            update_status(record, "skipped")
            return None
        if diagnosis is not None and not proposal.file:
            proposal.file = str(diagnosis["file"])
        self._log(f"proposal_ready file={proposal.file} old={proposal.old_snippet!r} new={proposal.new_snippet!r}")
        self.pending_fix = proposal
        self.pending_record = record
        self._pending_turn_token = str(user_turn_token) if user_turn_token else None
        self.pending_diagnosis = diagnosis
        update_status(record, "patch_ready")
        return proposal

    @staticmethod
    def _repair_prompt(record: ErrorRecord, diagnosis: dict[str, Any] | None = None) -> str:
        return (
            "Return JSON only with file_path, old_snippet, new_snippet, explanation, and reason. "
            "Make one minimal unique replacement; never rewrite a whole file.\n"
            f"Error: {record.exception_type}: {record.message}\n"
            f"Frames: {json.dumps(record.frames, ensure_ascii=False)}\n"
            f"Inspection: {json.dumps(diagnosis or {}, ensure_ascii=False)}"
        )

    def apply_pending_fix(
        self,
        confirmed: bool = False,
        *,
        user_turn_token: str | None = None,
    ) -> dict[str, Any]:
        if self.pending_fix is None:
            self._log("apply_pending_fix=no_pending_fix")
            return {"ok": False, "status": "none", "error": "No pending fix."}
        if (
            self.mode == "ask"
            and self._pending_turn_token
            and user_turn_token
            and str(user_turn_token) == self._pending_turn_token
        ):
            instruction = (
                "STOP here. Report the exact file, line, and proposed change to the user, "
                "and wait for the user's next turn to confirm before calling apply_pending_fix."
            )
            self._log("ask_guard=blocked_same_live_turn")
            return {
                "ok": False,
                "status": "awaiting_user_confirmation",
                "awaiting_user_confirmation": True,
                "message": instruction,
                "error": instruction,
            }
        return self.apply_fix(self.pending_fix, self.pending_record, confirmed=confirmed)

    def apply_fix(self, proposal: PatchProposal | dict[str, Any], record: ErrorRecord | None = None, confirmed: bool = False) -> dict[str, Any]:
        if isinstance(proposal, dict):
            proposal = PatchProposal.from_dict(proposal)
        self._log(f"apply_requested file={getattr(proposal, 'file', '')}")
        record = record or self.pending_record or latest_error()
        if record is not None and not can_attempt_fix(record):
            update_status(record, "skipped")
            return {"ok": False, "status": "circuit_breaker", "error": "Maximum auto-fix attempts reached."}
        allowed, reason = can_modify(self.project_root, proposal.file, self.mode, confirmed)
        if not allowed:
            self._log(f"guardrail_blocked reason={reason}")
            if record is not None:
                update_status(record, "skipped")
            return {"ok": False, "status": "blocked", "error": reason}
        if record is not None and not note_fix_attempt(record):
            update_status(record, "skipped")
            return {"ok": False, "status": "circuit_breaker", "error": "Maximum auto-fix attempts reached."}
        target, relative = normalize_target(self.project_root, proposal.file)
        if not target.exists() or not target.is_file():
            return self._rollback_result(record, "Target file does not exist.")
        try:
            original = target.read_bytes()
            text = original.decode("utf-8")
            normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
            normalized_old = proposal.old_snippet.replace("\r\n", "\n").replace("\r", "\n")
            normalized_new = proposal.new_snippet.replace("\r\n", "\n").replace("\r", "\n")
            occurrences = normalized_text.count(normalized_old)
            self._log(f"snippet_match occurrences={occurrences}")
            if occurrences != 1:
                return self._rollback_result(record, f"old_snippet must match exactly once; matched {occurrences} times.")
            if normalized_old.strip() == normalized_text.strip() or len(normalized_new) > 100_000:
                return self._rollback_result(record, "Full-file or oversized rewrites are not accepted.")
            fix_id = uuid4().hex[:16]
            backup = self.project_root / "backups" / "self_dev" / fix_id / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            patched_normalized = normalized_text.replace(normalized_old, normalized_new, 1)
            patched = patched_normalized.replace("\n", "\r\n") if "\r\n" in text else patched_normalized
            target.write_bytes(patched.encode("utf-8"))
            self._log(f"backup_saved={backup}")
            verification = self.verify(target)
            if not verification[0]:
                self._log(f"verification_failed={verification[1]}")
                target.write_bytes(original)
                if record is not None:
                    update_status(record, "rolled_back")
                return {"ok": False, "status": "rolled_back", "fix_id": fix_id, "error": verification[1], "backup_path": str(backup)}
            self._log(f"verification_passed={verification[1]}")
            item = {
                "fix_id": fix_id, "file": relative, "reason": proposal.reason,
                "explanation": proposal.explanation, "timestamp": time.time(),
                "backup_path": str(backup), "status": "fixed",
            }
            history = self._history()
            history.append(item)
            self._write_history(history)
            if record is not None:
                update_status(record, "fixed")
            self.pending_fix = None
            self.pending_record = None
            self._pending_turn_token = None
            self.pending_diagnosis = None
            return {"ok": True, "status": "fixed", "fix_id": fix_id, "file": relative, "backup_path": str(backup), "verification": verification[1]}
        except Exception as error:
            self._log(f"apply_exception={type(error).__name__}: {error}")
            try:
                if 'original' in locals():
                    target.write_bytes(original)
            except Exception:
                pass
            return self._rollback_result(record, str(error))

    def verify(self, target: Path) -> tuple[bool, str]:
        if target.suffix.lower() != ".py":
            return True, "non-Python source replacement verified"
        source = target.read_text(encoding="utf-8")
        try:
            ast.parse(source, filename=str(target))
            undefined = _undefined_name_findings(source)
            self._log(f"verification_undefined_names={len(undefined)}")
            if undefined:
                detail = "; ".join(item.get("message", "undefined name") for item in undefined[:5])
                return False, f"AST undefined-name check failed: {detail}"
            subprocess.run(
                [sys.executable, "-m", "py_compile", str(target)],
                check=True, capture_output=True, text=True, timeout=15,
                env=self._verification_environment(),
            )
        except (SyntaxError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            detail = getattr(error, "stderr", None) or str(error)
            return False, f"Python verification failed: {detail.strip()}"
        reload_detail = self._safe_reload(target)
        if not reload_detail[0]:
            return False, reload_detail[1]
        test_files = self._relevant_test_files(target)
        self._log(f"verification_tests={[str(path) for path in test_files] if test_files else 'none'}")
        tests_dir = self.project_root / "tests"
        if test_files:
            try:
                subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", "-x", "--no-header", *(str(path) for path in test_files)],
                    check=True, capture_output=True, text=True, timeout=60,
                    cwd=str(self.project_root),
                    env=self._verification_environment(),
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                detail = getattr(error, "stderr", None) or str(error)
                return False, f"Relevant test verification failed: {detail.strip()}"
            self._log("verification_passed=True")
            return True, f"ast.parse, py_compile, undefined-name, safe reload, and relevant pytest checks passed; {reload_detail[1]}"
        self._log("verification_passed=True")
        return True, f"ast.parse, py_compile, undefined-name, and safe reload passed; {reload_detail[1]}"

    def _verification_environment(self) -> dict[str, str]:
        environment = os.environ.copy()
        environment["JARVIS_SELF_DEV_VERIFY"] = "1"
        return environment

    def _relevant_test_files(self, target: Path) -> list[Path]:
        """Select only a dedicated lightweight test for the patched module."""
        if os.environ.get("JARVIS_SELF_DEV_VERIFY") == "1":
            return []
        tests_dir = self.project_root / "tests"
        if not tests_dir.is_dir():
            return []
        try:
            relative = target.relative_to(self.project_root).as_posix()
        except ValueError:
            return []
        stem = target.stem.casefold()
        allow_self_dev_suite = relative.startswith("self_dev/") or relative == "skills/system/self_developer.py"
        selected: list[Path] = []
        for candidate in sorted(tests_dir.glob("test_*.py")):
            candidate_stem = candidate.stem.casefold()
            if candidate_stem in {"test_all_skills_audit", "test_self_developer"}:
                if candidate_stem == "test_self_developer" and allow_self_dev_suite:
                    selected.append(candidate)
                continue
            exact = candidate_stem == f"test_{stem}" or candidate_stem.endswith(f"_{stem}")
            if exact:
                selected.append(candidate)
        return selected

    def _safe_reload(self, target: Path) -> tuple[bool, str]:
        """Import a patched non-core skill in isolation without touching Live."""
        try:
            relative = target.relative_to(self.project_root).as_posix()
        except ValueError:
            return True, "safe reload skipped outside project root"
        if not relative.startswith("skills/"):
            return True, "safe reload skipped for non-skill source"
        module_name = f"_jarvis_self_dev_verify_{uuid4().hex}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, target)
            if spec is None or spec.loader is None:
                return False, "safe reload could not create an import spec"
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            demo = getattr(module, "self_dev_demo", None)
            if callable(demo):
                value = demo()
                if value != "Self-dev demo working!":
                    return False, "safe reload execution returned an unexpected demo result"
            return True, "safe reload passed"
        except Exception as error:
            return False, f"safe reload failed: {type(error).__name__}: {error}"
        finally:
            sys.modules.pop(module_name, None)

    def _rollback_result(self, record: ErrorRecord | None, reason: str) -> dict[str, Any]:
        self._log(f"rollback={reason}")
        if record is not None:
            update_status(record, "rolled_back")
        return {"ok": False, "status": "rolled_back", "error": reason}

    def rollback_fix(self, fix_id: str) -> dict[str, Any]:
        item = next((item for item in reversed(self._history()) if item.get("fix_id") == fix_id), None)
        if not item:
            return {"ok": False, "error": "Fix was not found."}
        target, relative = normalize_target(self.project_root, item["file"])
        backup = Path(item["backup_path"]).resolve()
        backup.relative_to(self.project_root / "backups" / "self_dev")
        if not backup.is_file():
            return {"ok": False, "error": "Backup file is missing."}
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(backup, target)
        item["status"] = "rolled_back"
        self._write_history(self._history())
        return {"ok": True, "status": "rolled_back", "fix_id": fix_id, "file": relative}

    def rollback_last_fix(self) -> dict[str, Any]:
        for item in reversed(self._history()):
            if item.get("status") == "fixed":
                return self.rollback_fix(str(item.get("fix_id")))
        return {"ok": False, "error": "No applied self-fix found."}


_DEFAULT_FIXER: AutoFixer | None = None


def get_fixer(mode: str | None = None) -> AutoFixer:
    from config.settings import get_self_dev_mode
    global _DEFAULT_FIXER
    selected_mode = mode or get_self_dev_mode()
    if mode is not None:
        return AutoFixer(mode=selected_mode)
    if _DEFAULT_FIXER is None:
        _DEFAULT_FIXER = AutoFixer(mode=selected_mode)
    else:
        _DEFAULT_FIXER.mode = selected_mode
    return _DEFAULT_FIXER


def rollback_last_fix() -> dict[str, Any]:
    return get_fixer().rollback_last_fix()


def rollback_fix(fix_id: str) -> dict[str, Any]:
    return get_fixer().rollback_fix(fix_id)
