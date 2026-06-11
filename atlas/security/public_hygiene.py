"""Public repository hygiene checks for tracked Atlas files."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec B404
from pathlib import Path
from typing import Any, Dict, Iterable, List, Pattern, Tuple

from atlas.paths import code_root


MAX_FILE_BYTES = 512_000
MAX_EXCERPT_CHARS = 160
RUNTIME_PREFIXES = ("data/", "generated/")
SKIP_SCAN_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "dist", "build", "htmlcov"}

LOCAL_PATTERN_CATEGORIES = {
    "personal_identifier",
    "local_path",
    "private_project_ref",
    "environment_ref",
    "secret_like",
}


PatternSpec = Tuple[str, str, Pattern[str]]


def _join(*parts: str) -> str:
    # Pattern fragments are split so this scanner's own source does not trigger
    # its own findings when the repository is scanned.
    return "".join(parts)


PATTERNS: List[PatternSpec] = [
    ("local_path", "windows_user_path", re.compile(r"[A-Z]:\\" + _join("Us", "ers") + r"\\", re.IGNORECASE)),
    ("local_path", "users_path_fragment", re.compile(r"\b" + _join("Us", "ers") + r"\\", re.IGNORECASE)),
    ("secret_like", "openai_key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("secret_like", "github_token", re.compile(r"(?:ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}")),
    ("secret_like", "huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}")),
    ("secret_like", "aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret_like", "private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


LOCAL_PATTERNS_ENV = "ATLAS_HYGIENE_LOCAL_PATTERNS"


def local_patterns_path() -> Path:
    configured = os.environ.get(LOCAL_PATTERNS_ENV)
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".capability-atlas" / "hygiene_local_patterns.json"


def load_local_patterns(path: Path | None = None) -> Tuple[List[PatternSpec], List[str]]:
    """Load operator-specific hygiene patterns from outside the repository.

    Operator-identifying strings (usernames, real names, private project
    codenames, timezones) belong in this per-user file, which lives outside
    the project tree so the product directory carries no operator-specific
    content at all. The file is a JSON list of entries:
    {"category": ..., "id": ..., "regex": ..., "case_insensitive": true}.
    Invalid entries are reported as errors so a malformed config cannot
    silently disable protection.
    """
    target = path or local_patterns_path()
    if not target.exists():
        return [], []
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"unreadable local hygiene patterns file: {exc}"]
    if not isinstance(payload, list):
        return [], ["local hygiene patterns file must contain a JSON list"]
    specs: List[PatternSpec] = []
    errors: List[str] = []
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            errors.append(f"entry {index} is not an object")
            continue
        category = str(item.get("category") or "")
        pattern_id = str(item.get("id") or "")
        regex = item.get("regex")
        if category not in LOCAL_PATTERN_CATEGORIES:
            errors.append(f"entry {index} has unsupported category {category!r}")
            continue
        if not pattern_id or not isinstance(regex, str) or not regex:
            errors.append(f"entry {index} needs non-empty 'id' and 'regex'")
            continue
        flags = re.IGNORECASE if item.get("case_insensitive", True) else 0
        try:
            compiled = re.compile(regex, flags)
        except re.error as exc:
            errors.append(f"entry {index} ({pattern_id}) has invalid regex: {exc}")
            continue
        specs.append((category, pattern_id, compiled))
    return specs, errors


def _tracked_files(root: Path) -> List[str]:
    git_exe = shutil.which("git")
    if not git_exe:
        return []
    try:
        completed = subprocess.run(  # nosec B603
            [git_exe, "ls-files", "-z"],
            cwd=str(root),
            text=False,
            capture_output=True,
            timeout=30,
            check=False,
        )
    except Exception:
        return []
    if completed.returncode != 0:
        return []
    raw = completed.stdout.split(b"\0")
    return [item.decode("utf-8", errors="replace") for item in raw if item]


def export_tree_files(root: Path) -> List[str]:
    """Return all regular files under an exported tree, excluding local tool state."""
    files: List[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(root).parts
        if any(part in SKIP_SCAN_DIRS for part in relative_parts):
            continue
        files.append(path.relative_to(root).as_posix())
    return sorted(files)


def _line_excerpt(line: str, match: re.Match[str]) -> str:
    start = max(0, match.start() - 50)
    end = min(len(line), match.end() + 50)
    excerpt = line[start:end].strip()
    if len(excerpt) > MAX_EXCERPT_CHARS:
        excerpt = excerpt[: MAX_EXCERPT_CHARS - 3].rstrip() + "..."
    if "secret_like" in excerpt.lower():
        return excerpt
    return excerpt


def _scan_text(relative_path: str, text: str, patterns: List[PatternSpec]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for category, pattern_id, pattern in patterns:
            match = pattern.search(line)
            if not match:
                continue
            excerpt = _line_excerpt(line, match)
            if category == "secret_like":
                excerpt = pattern.sub("[REDACTED]", excerpt)
            findings.append({
                "category": category,
                "pattern_id": pattern_id,
                "path": relative_path,
                "line": line_number,
                "excerpt": excerpt,
            })
    return findings


def _read_tracked_text(root: Path, relative_path: str) -> str | None:
    path = root / relative_path
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="replace")


def public_hygiene_report(
    *,
    root: Path | None = None,
    tracked_files: Iterable[str] | None = None,
    local_patterns_file: Path | None = None,
) -> Dict[str, Any]:
    scan_root = root or code_root()
    local_specs, local_pattern_errors = load_local_patterns(local_patterns_file)
    patterns = PATTERNS + local_specs
    tracked = sorted(str(path).replace("\\", "/") for path in (tracked_files or _tracked_files(scan_root)))
    findings: List[Dict[str, Any]] = []
    skipped_large_or_binary: List[str] = []

    for relative_path in tracked:
        text = _read_tracked_text(scan_root, relative_path)
        if text is None:
            skipped_large_or_binary.append(relative_path)
            continue
        findings.extend(_scan_text(relative_path, text, patterns))

    tracked_runtime_files = [
        path for path in tracked
        if path.startswith(RUNTIME_PREFIXES)
    ]
    by_category: Dict[str, int] = {}
    for finding in findings:
        category = str(finding.get("category") or "unknown")
        by_category[category] = by_category.get(category, 0) + 1

    status = "attention_needed" if findings or tracked_runtime_files or local_pattern_errors else "clean"
    return {
        "status": status,
        "tracked_file_count": len(tracked),
        "findings_count": len(findings),
        "findings_by_category": dict(sorted(by_category.items())),
        "findings": findings,
        "tracked_runtime_file_count": len(tracked_runtime_files),
        "tracked_runtime_files": tracked_runtime_files,
        "skipped_large_or_binary_count": len(skipped_large_or_binary),
        "skipped_large_or_binary": skipped_large_or_binary,
        "local_pattern_count": len(local_specs),
        "local_pattern_errors": local_pattern_errors,
        "checks": {
            "no_personal_identifiers": not any(item.get("category") == "personal_identifier" for item in findings),
            "no_local_paths": not any(item.get("category") == "local_path" for item in findings),
            "no_private_project_refs": not any(item.get("category") == "private_project_ref" for item in findings),
            "no_environment_refs": not any(item.get("category") == "environment_ref" for item in findings),
            "no_secret_like_tokens": not any(item.get("category") == "secret_like" for item in findings),
            "no_tracked_runtime_data": not tracked_runtime_files,
            "no_local_pattern_errors": not local_pattern_errors,
        },
        "rule": "Public hygiene scans tracked Git files only. Local untracked runtime data is allowed but must not be committed. Operator-specific patterns load from ~/.capability-atlas/hygiene_local_patterns.json outside the repository (override with ATLAS_HYGIENE_LOCAL_PATTERNS).",
    }


def render_public_hygiene_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Public Repository Hygiene",
        "",
        f"Status: `{report.get('status')}`",
        f"Tracked files scanned: `{report.get('tracked_file_count')}`",
        f"Findings: `{report.get('findings_count')}`",
        f"Tracked runtime files: `{report.get('tracked_runtime_file_count')}`",
        "",
        "## Checks",
        "",
    ]
    for key, passed in (report.get("checks") or {}).items():
        lines.append(f"- {'pass' if passed else 'attention'} `{key}`")
    lines.append("")
    if report.get("local_pattern_errors"):
        lines.extend(["## Local Pattern Errors", ""])
        for error in report.get("local_pattern_errors") or []:
            lines.append(f"- {error}")
        lines.append("")
    if report.get("tracked_runtime_files"):
        lines.extend(["## Tracked Runtime Files", ""])
        for path in report.get("tracked_runtime_files") or []:
            lines.append(f"- `{path}`")
        lines.append("")
    lines.extend(["## Findings", ""])
    if not report.get("findings"):
        lines.append("No tracked public hygiene findings.")
    for finding in report.get("findings") or []:
        lines.append(
            f"- **{finding.get('category')}:{finding.get('pattern_id')}** "
            f"`{finding.get('path')}:{finding.get('line')}` - {finding.get('excerpt')}"
        )
    lines.extend(["", "## Boundary", "", report.get("rule") or "Tracked-file hygiene scan only."])
    return "\n".join(lines)
