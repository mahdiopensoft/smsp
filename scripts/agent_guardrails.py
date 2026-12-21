#!/usr/bin/env python3
"""
agent_guardrails.py — Deterministic Guardrails for AI Coding Agents & Human Developers.

Supports three modes:
  1. Antigravity PreToolUse hook (stdin JSON -> stdout JSON, ALWAYS exits 0):
       python3 scripts/agent_guardrails.py --hook pre-tool-use
  2. Git pre-commit / CI staged-diff checker (scans ONLY added lines + file-size ratchet):
       python3 scripts/agent_guardrails.py --check-staged
  3. Direct file checker / baseline generator:
       python3 scripts/agent_guardrails.py --check-files <path1> <path2> ...
       python3 scripts/agent_guardrails.py --update-baseline
       python3 scripts/agent_guardrails.py --install-git-hook

Pure Python stdlib — zero external dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = REPO_ROOT / "scripts" / "file_size_baseline.json"
MAX_NEW_FILE_LINES = 400

SOURCE_EXTS = (".py", ".vue", ".js", ".ts", ".mjs", ".cjs")
SKIP_DIR_PARTS = (
    "__pycache__",
    "node_modules",
    "migrations",
    "staticfiles",
    "config/static",
    "debug_tracer",
    "benchmarks",
    "public/mathlive",
    "public/data",
    "backups",
    ".git",
    ".ruff_cache",
    ".pytest_cache",
)

# Paths locked from direct agent edits
LOCKED_WRITE_SUBSTRINGS = (
    "shared-project-v4/",
    "opensoftcorev41/",
    "/.git/",
)

# Sensitive files blocked from direct read/write via PreToolUse hook
SENSITIVE_FILE_PATTERNS = (
    re.compile(r"(^|/)\.env(\.|$)", re.IGNORECASE),
    re.compile(r"(^|/)\.ssh(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)id_rsa(\.pub)?$", re.IGNORECASE),
    re.compile(r"\.pem$", re.IGNORECASE),
)

# Destructive shell commands blocked immediately by PreToolUse hook
DESTRUCTIVE_CMD_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+(/|\~|\$HOME|\.git|\*)(\s|$)", re.IGNORECASE), "Destructive recursive delete blocked."),
    (re.compile(r"\bgit\s+push\s+.*(--force\b|-f\b)", re.IGNORECASE), "Force push is forbidden without explicit human override."),
    (re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE), "git reset --hard can discard uncommitted team work."),
    (re.compile(r"\bgit\s+clean\s+-[a-z]*f", re.IGNORECASE), "git clean -f deletes untracked files permanently."),
    (re.compile(r"\b(DROP\s+TABLE|TRUNCATE\s+TABLE|DROP\s+DATABASE)\b", re.IGNORECASE), "Destructive SQL DDL command blocked."),
    (re.compile(r"(^|\s|;|&|\|)sudo\b"), "sudo commands are blocked for agent execution."),
]

# Risky commands that require explicit human confirmation
ASK_CMD_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\b(pip|pip3|npm|yarn|pnpm)\s+install\b", re.IGNORECASE), "Installing new dependencies requires human review (anti-slopsquatting)."),
    (re.compile(r"\bmanage\.py\s+(flush|sqlflush|migrate\s+\S+\s+zero)\b", re.IGNORECASE), "Database flush/rollback migration requires explicit human approval."),
]

# Added-line checks (applied to NEW/ADDED lines only to avoid legacy noise)
SECRET_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "Private key material detected"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS Access Key ID detected"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "Google API Key detected"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "GitHub token detected"),
    (re.compile(r"\bsk-[A-Za-z0-9\-_]{24,}\b"), "API secret key (sk-...) detected"),
]

SILENT_PY_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"^\s*except\s*:\s*(pass|\.\.\.)?\s*(#.*)?$"), "Bare `except:` hides real errors — catch a specific exception and log/handle it."),
    (re.compile(r"^\s*except\s+(?:Base)?Exception(?:\s+as\s+\w+)?\s*:\s*pass\s*(#.*)?$"), "`except Exception: pass` swallows failures silently."),
]

FRONTEND_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"(?<![.\w$])(alert|confirm|prompt)\s*\("), "Native browser alert/confirm/prompt forbidden — use Core `$alert()` / `<confirm-dialog>`."),
    (re.compile(r"\bcatch\s*(\([^)]*\))?\s*\{\s*\}"), "Empty `catch {}` hides errors silently — log or surface via `$alert()`."),
]

UNSANITIZED_VHTML_RE = re.compile(r'v-html\s*=\s*"([^"]+)"')
FAKE_REF_ID_RE = re.compile(r"(DIS|REF|INV|ORD|CTL)-\$\{[^}]*(Date\.now|Math\.random)", re.IGNORECASE)
TEST_SKIP_RE = re.compile(r"(@pytest\.mark\.skip|@unittest\.skip|\bit\.skip\(|\bdescribe\.skip\()", re.IGNORECASE)

VCHIP_OPEN_RE = re.compile(r"<v-chip\b", re.IGNORECASE)
VCHIP_BANNED_COLOR_RE = re.compile(
    r'\bcolor\s*=\s*["\'](indigo|purple|deep-purple|pink|cyan|teal|lime|amber|deep-orange|orange|blue-grey)(?:-[\w-]+)?["\']',
    re.IGNORECASE,
)
VCHIP_BOLD_RE = re.compile(r"\bfont-weight-(bold|black)\b", re.IGNORECASE)
VCHIP_PILL_RE = re.compile(r"\brounded-pill\b", re.IGNORECASE)


def _scan_vchip_tag(rel_path: str, tag_text: str, line_no: int) -> List[str]:
    issues: List[str] = []
    if VCHIP_BOLD_RE.search(tag_text):
        issues.append(f"{rel_path}:{line_no}: [CHIP_STYLE] `<v-chip>` must not be bold — use `font-weight-regular` (400) or `font-weight-medium` (500).")
    if VCHIP_PILL_RE.search(tag_text):
        issues.append(f"{rel_path}:{line_no}: [CHIP_STYLE] `<v-chip>` must use rounded-rectangle shape (`label`), not `rounded-pill`.")
    m_color = VCHIP_BANNED_COLOR_RE.search(tag_text)
    if m_color:
        issues.append(
            f"{rel_path}:{line_no}: [CHIP_STYLE] Disallowed `<v-chip>` color `{m_color.group(1)}` — restrict to `info`/`primary`/`secondary`/`grey` or semantic `success`/`warning`/`error`."
        )
    return issues


def _should_skip_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    if not norm.endswith(SOURCE_EXTS):
        return True
    if any(f"/{part}/" in f"/{norm}/" or norm.startswith(f"{part}/") for part in SKIP_DIR_PARTS):
        return True
    # Skip self-scanning regex definitions in this script
    if norm == "scripts/agent_guardrails.py":
        return True
    return False


def _is_test_file(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    base = os.path.basename(norm)
    return "/tests/" in f"/{norm}" or base.startswith("test_") or ".spec." in base or ".test." in base


def _load_baseline() -> Dict[str, int]:
    if not BASELINE_PATH.exists():
        return {}
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in (data.get("files") or {}).items()}
    except Exception:
        return {}


def _emit_hook_decision(decision: str, reason: str = "") -> None:
    payload: Dict[str, str] = {"decision": decision}
    if reason:
        payload["reason"] = reason
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_pre_tool_use() -> int:
    """Antigravity PreToolUse hook handler. Always exits 0 with valid JSON."""
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        tool_call = data.get("toolCall") or {}
        tool_name = str(tool_call.get("name") or "")
        args = tool_call.get("args") or {}

        if tool_name == "run_command":
            cmd = str(args.get("CommandLine") or "")
            for pat, reason in DESTRUCTIVE_CMD_PATTERNS:
                if pat.search(cmd):
                    _emit_hook_decision("deny", f"[agent-guardrails] {reason}")
                    return 0
            for pat, reason in ASK_CMD_PATTERNS:
                if pat.search(cmd):
                    _emit_hook_decision("ask", f"[agent-guardrails] {reason}")
                    return 0

        elif tool_name in ("read_file", "write_file", "edit_file"):
            path_str = str(args.get("Path") or "").replace("\\", "/")
            path_lower = path_str.lower()

            for pat in SENSITIVE_FILE_PATTERNS:
                if pat.search(path_str) and not path_lower.endswith((".env.example", ".env.sample")):
                    _emit_hook_decision("deny", f"[agent-guardrails] Direct access to sensitive file blocked: {path_str}")
                    return 0

            if tool_name in ("write_file", "edit_file"):
                for locked in LOCKED_WRITE_SUBSTRINGS:
                    if locked in path_lower:
                        _emit_hook_decision("deny", f"[agent-guardrails] Locked core/repository path cannot be edited: {path_str}")
                        return 0

        _emit_hook_decision("allow")
        return 0
    except Exception as exc:
        # Per Antigravity hooks contract: safety gates must exit 0 with explicit deny on error.
        _emit_hook_decision("deny", f"[agent-guardrails] Hook error (fail-closed): {exc}")
        return 0


def _scan_added_line(rel_path: str, line: str, line_no: int) -> List[str]:
    issues: List[str] = []
    if "# guardrail: ignore" in line or "// guardrail: ignore" in line:
        return issues

    # Secrets apply to all text files
    for pat, msg in SECRET_PATTERNS:
        if pat.search(line):
            issues.append(f"{rel_path}:{line_no}: [SECRET] {msg}")

    if _should_skip_path(rel_path):
        return issues

    if rel_path.endswith(".py"):
        for pat, msg in SILENT_PY_PATTERNS:
            if pat.search(line):
                issues.append(f"{rel_path}:{line_no}: [SILENT_ERROR] {msg}")
        if _is_test_file(rel_path) and TEST_SKIP_RE.search(line):
            issues.append(f"{rel_path}:{line_no}: [TEST_GUARD] Skipping tests requires human review.")

    elif rel_path.endswith((".vue", ".js", ".ts", ".mjs", ".cjs")) and rel_path.startswith("frontend/src/"):
        for pat, msg in FRONTEND_PATTERNS:
            if pat.search(line):
                issues.append(f"{rel_path}:{line_no}: [FRONTEND_RULE] {msg}")
        if FAKE_REF_ID_RE.search(line):
            issues.append(f"{rel_path}:{line_no}: [FAKE_ID] Official reference code generated in browser (use DB-persisted ID).")
        m_vhtml = UNSANITIZED_VHTML_RE.search(line)
        if m_vhtml:
            expr = m_vhtml.group(1)
            if "sanitize" not in expr.lower():
                issues.append(f"{rel_path}:{line_no}: [XSS] `v-html=\"{expr}\"` must be wrapped with `sanitizeHtml()` / `$sanitizeHtml()`.")
        if _is_test_file(rel_path) and TEST_SKIP_RE.search(line):
            issues.append(f"{rel_path}:{line_no}: [TEST_GUARD] Skipping tests requires human review.")

    return issues


def _is_silent_except_header(line: str) -> bool:
    return bool(re.match(r"^\s*except(\s+(?:Base)?Exception(\s+as\s+\w+)?)?\s*:\s*(#.*)?$", line))


def _is_pass_only_line(line: str) -> bool:
    return bool(re.match(r"^\s*(pass|\.\.\.)\s*(#.*)?$", line))


def _scan_added_lines_with_context(rel_path: str, numbered_lines: List[Tuple[int, str]]) -> List[str]:
    issues: List[str] = []
    for idx, (line_no, line) in enumerate(numbered_lines):
        issues.extend(_scan_added_line(rel_path, line, line_no))
        if (
            rel_path.endswith(".py")
            and not _should_skip_path(rel_path)
            and "# guardrail: ignore" not in line
            and _is_silent_except_header(line)
            and idx + 1 < len(numbered_lines)
        ):
            nxt_no, nxt_line = numbered_lines[idx + 1]
            if (
                nxt_no == line_no + 1
                and "# guardrail: ignore" not in nxt_line
                and _is_pass_only_line(nxt_line)
            ):
                issues.append(
                    f"{rel_path}:{line_no}: [SILENT_ERROR] Multi-line `except ...: pass` swallows failures silently."
                )
        if (
            rel_path.endswith(".vue")
            and rel_path.startswith("frontend/src/")
            and not _should_skip_path(rel_path)
            and "// guardrail: ignore" not in line
            and VCHIP_OPEN_RE.search(line)
        ):
            tag_parts = [line]
            end_idx = idx
            while ">" not in tag_parts[-1] and end_idx + 1 < len(numbered_lines) and (end_idx - idx) < 10:
                end_idx += 1
                if numbered_lines[end_idx][0] != numbered_lines[end_idx - 1][0] + 1:
                    break
                tag_parts.append(numbered_lines[end_idx][1])
            tag_text = " ".join(tag_parts)
            if "guardrail: ignore" not in tag_text:
                issues.extend(_scan_vchip_tag(rel_path, tag_text, line_no))
    return issues


def check_staged() -> int:
    """Scan staged git diff (added/removed lines + file-size ratchet + dependency warnings)."""
    allow_test_edit = os.environ.get("ALLOW_TEST_EDIT", "").strip() == "1"
    baseline = _load_baseline()
    errors: List[str] = []
    warnings: List[str] = []

    name_status = subprocess.run(
        ["git", "diff", "--cached", "--name-status"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if name_status.returncode != 0:
        print("Failed to run git diff --cached", file=sys.stderr)
        return 2

    changed_files: List[Tuple[str, str]] = []
    for raw_line in name_status.stdout.splitlines():
        parts = raw_line.split("\t")
        if len(parts) < 2:
            continue
        status_code = parts[0]
        rel_path = parts[-1].replace("\\", "/")
        changed_files.append((status_code, rel_path))

        if status_code.startswith("D") and _is_test_file(rel_path) and not allow_test_edit:
            errors.append(f"{rel_path}: [TEST_GUARD] Deleting a test file requires ALLOW_TEST_EDIT=1 human approval.")

        if os.path.basename(rel_path) in ("package.json", "requirements.txt", "pyproject.toml"):
            warnings.append(f"{rel_path}: [DEPS] Dependency/config manifest modified — verify manually (anti-slopsquatting).")

        if rel_path.lower().endswith((".env", ".pem")) or "/.ssh/" in f"/{rel_path.lower()}":
            if not rel_path.lower().endswith((".env.example", ".env.sample")):
                errors.append(f"{rel_path}: [SECRET_FILE] Committing sensitive credential file is forbidden.")

    # Inspect unified=0 diff for added/removed lines
    diff_res = subprocess.run(
        ["git", "diff", "--cached", "--unified=0", "--no-color"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        check=False,
    )

    cur_file = ""
    cur_line = 0
    added_by_file: Dict[str, List[Tuple[int, str]]] = {}
    for line in diff_res.stdout.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].replace("\\", "/")
            continue
        if line.startswith("@@ "):
            m = re.search(r"\+(\d+)", line)
            cur_line = int(m.group(1)) if m else 0
            continue
        if not cur_file:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            content = line[1:]
            added_by_file.setdefault(cur_file, []).append((cur_line, content))
            cur_line += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed = line[1:]
            if _is_test_file(cur_file) and not allow_test_edit and re.search(r"\bassert\b", removed):
                warnings.append(f"{cur_file}: [TEST_GUARD] Assertion removed in test diff: {removed.strip()[:90]}")

    for f_path, f_lines in added_by_file.items():
        errors.extend(_scan_added_lines_with_context(f_path, f_lines))

    # File-size ratchet check on staged non-deleted source files
    for status_code, rel_path in changed_files:
        if status_code.startswith("D") or _should_skip_path(rel_path):
            continue
        abs_path = REPO_ROOT / rel_path
        if not abs_path.is_file():
            continue
        line_count = sum(1 for _ in abs_path.open("r", encoding="utf-8", errors="ignore"))
        if rel_path in baseline:
            limit = baseline[rel_path]
            if line_count > limit:
                errors.append(
                    f"{rel_path}: [RATCHET] Legacy oversized file grew from {limit} -> {line_count} lines. "
                    f"Extract new logic into a service/component instead."
                )
        elif line_count > MAX_NEW_FILE_LINES:
            if status_code.startswith("A"):
                errors.append(
                    f"{rel_path}: [SIZE_LIMIT] New file has {line_count} lines (max {MAX_NEW_FILE_LINES}). "
                    f"Split into focused modules."
                )
            else:
                prev_res = subprocess.run(
                    ["git", "show", f"HEAD:{rel_path}"],
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    check=False,
                )
                prev_count = len(prev_res.stdout.splitlines()) if prev_res.returncode == 0 else None
                if prev_count is not None and prev_count > MAX_NEW_FILE_LINES:
                    warnings.append(
                        f"{rel_path}: [LEGACY_SIZE] Existing unbaselined file ({prev_count} -> {line_count} lines, max {MAX_NEW_FILE_LINES}). "
                        f"Consider splitting or updating baseline."
                    )
                else:
                    errors.append(
                        f"{rel_path}: [SIZE_LIMIT] File grew past {MAX_NEW_FILE_LINES} lines ({prev_count} -> {line_count}). "
                        f"Split into focused modules."
                    )

    for w in warnings:
        print(f"WARN  {w}")
    if errors:
        print(f"\nBLOCKED by agent-guardrails ({len(errors)} issue(s)):\n")
        for e in errors:
            print(f"  ERROR {e}")
        print("\nFix the issues above (or add `# guardrail: ignore` / `// guardrail: ignore` with justification).")
        return 1

    print("PASS  agent-guardrails staged check passed (0 blocking issues).")
    return 0


def check_files(paths: List[str]) -> int:
    """Scan specified files completely (useful for verifying new files before staging)."""
    baseline = _load_baseline()
    errors: List[str] = []
    for raw_p in paths:
        abs_path = (REPO_ROOT / raw_p).resolve() if not os.path.isabs(raw_p) else Path(raw_p).resolve()
        if not abs_path.is_file():
            errors.append(f"{raw_p}: file not found")
            continue
        try:
            rel_path = str(abs_path.relative_to(REPO_ROOT)).replace("\\", "/")
        except ValueError:
            rel_path = str(abs_path).replace("\\", "/")
        lines = abs_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        errors.extend(_scan_added_lines_with_context(rel_path, [(i, t) for i, t in enumerate(lines, start=1)]))
        if not _should_skip_path(rel_path):
            limit = baseline.get(rel_path, MAX_NEW_FILE_LINES)
            if len(lines) > limit:
                label = "RATCHET" if rel_path in baseline else "SIZE_LIMIT"
                errors.append(f"{rel_path}: [{label}] {len(lines)} lines (limit {limit}).")

    if errors:
        for e in errors:
            print(f"ERROR {e}")
        return 1
    print(f"PASS  checked {len(paths)} file(s), 0 blocking issues.")
    return 0


def update_baseline() -> int:
    """Record current line counts for existing source files > MAX_NEW_FILE_LINES."""
    files_over: Dict[str, int] = {}
    for root_sub in ("backend", "frontend/src"):
        base_dir = REPO_ROOT / root_sub
        if not base_dir.exists():
            continue
        for dp, dns, fns in os.walk(base_dir):
            dns[:] = [d for d in dns if d not in ("__pycache__", "node_modules", "migrations", "staticfiles", "debug_tracer", "benchmarks")]
            for fn in fns:
                abs_p = Path(dp) / fn
                rel_p = str(abs_p.relative_to(REPO_ROOT)).replace("\\", "/")
                if _should_skip_path(rel_p):
                    continue
                cnt = sum(1 for _ in abs_p.open("r", encoding="utf-8", errors="ignore"))
                if cnt > MAX_NEW_FILE_LINES:
                    files_over[rel_p] = cnt

    sorted_map = dict(sorted(files_over.items(), key=lambda kv: (-kv[1], kv[0])))
    payload = {
        "max_new_file_lines": MAX_NEW_FILE_LINES,
        "note": "Legacy oversized files may shrink, never grow. Run --update-baseline only when removing/shrinking files.",
        "files": sorted_map,
    }
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(sorted_map)} legacy oversized files to {BASELINE_PATH}")
    return 0


def install_git_hook() -> int:
    hook_path = REPO_ROOT / ".git" / "hooks" / "pre-commit"
    hook_content = """#!/usr/bin/env bash
set -euo pipefail
python3 scripts/agent_guardrails.py --check-staged
"""
    hook_path.write_text(hook_content, encoding="utf-8")
    mode = hook_path.stat().st_mode
    hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Installed git pre-commit hook at {hook_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent & Team Engineering Guardrails")
    parser.add_argument("--hook", choices=["pre-tool-use"], help="Run as Antigravity lifecycle hook")
    parser.add_argument("--check-staged", action="store_true", help="Check staged git diff + file-size ratchet")
    parser.add_argument("--check-files", nargs="+", help="Check specific files directly")
    parser.add_argument("--update-baseline", action="store_true", help="Record current oversized files baseline")
    parser.add_argument("--install-git-hook", action="store_true", help="Install local .git/hooks/pre-commit")
    args = parser.parse_args()

    if args.hook == "pre-tool-use":
        return handle_pre_tool_use()
    if args.check_staged:
        return check_staged()
    if args.check_files:
        return check_files(args.check_files)
    if args.update_baseline:
        return update_baseline()
    if args.install_git_hook:
        return install_git_hook()

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
