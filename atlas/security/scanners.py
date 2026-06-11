"""Security scanner state for Atlas."""

from __future__ import annotations

import json
import re
import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any, Dict, List, Pattern

from atlas.paths import code_root, data_dir, ensure_dir, repo_root
from atlas.schemas.core import now_utc


SCAN_STATE_FILE = data_dir() / "security" / "scan_state.json"
RESIDUE_PATTERNS: List[Pattern[str]] = [
    re.compile(r"\bTODO\b"),
    re.compile(r"\bFIXME\b"),
    re.compile(r"\bNotImplemented\b"),
    re.compile(r"raise\s+NotImplemented"),
    re.compile(r"\bplaceholder\s+(data|value|implementation|logic|response|content|record)\b", re.IGNORECASE),
    re.compile(r"\b(stub|mock|fake)\s+(data|implementation|response|result|client|server|function|logic)\b", re.IGNORECASE),
]
IGNORED_SCAN_DIRS = {"__pycache__", ".git", ".pytest_cache"}
IGNORED_DATA_DIRS = {"security", "logs", "control"}
IGNORED_SCAN_SUFFIXES = {".pyc", ".pyo", ".png", ".jpg", ".jpeg", ".gif", ".zip"}


def _load_state() -> Dict[str, Any]:
    if not SCAN_STATE_FILE.exists():
        return {"scans": {}}
    try:
        return json.loads(SCAN_STATE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"scans": {}, "error": "scan state unreadable"}


def _save_scan(name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    state = _load_state()
    state.setdefault("scans", {})[name] = payload
    ensure_dir(SCAN_STATE_FILE.parent)
    SCAN_STATE_FILE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def scan_state() -> Dict[str, Any]:
    return _load_state()


def _relative_parts(path: Path, base: Path) -> tuple[str, ...]:
    try:
        return path.relative_to(base).parts
    except ValueError:
        return path.parts


def _should_scan_path(path: Path, base: Path) -> bool:
    parts = _relative_parts(path, base)
    if set(parts) & IGNORED_SCAN_DIRS:
        return False
    if base == data_dir() and parts and parts[0] in IGNORED_DATA_DIRS:
        return False
    if len(parts) >= 2 and parts[0] == "data" and parts[1] in IGNORED_DATA_DIRS:
        return False
    return path.suffix.lower() not in IGNORED_SCAN_SUFFIXES


def _is_rule_definition(path: Path, line: str) -> bool:
    return path.name == "scanners.py" and "re.compile(" in line


def run_placeholder_scan() -> Dict[str, Any]:
    roots = [code_root() / "atlas", code_root() / "README.md", data_dir()]
    hits: List[Dict[str, Any]] = []
    for root in roots:
        base = data_dir() if root == data_dir() else code_root()
        if root.is_file():
            paths = [root] if _should_scan_path(root, base) else []
        elif root.is_dir():
            paths = [path for path in root.rglob("*") if path.is_file() and _should_scan_path(path, base)]
        else:
            paths = []
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for lineno, line in enumerate(text.splitlines(), start=1):
                if _is_rule_definition(path, line):
                    continue
                if any(pattern.search(line) for pattern in RESIDUE_PATTERNS):
                    hits.append({
                        "path": str(path),
                        "line": lineno,
                        "text": line[:240],
                    })
    return _save_scan("placeholder", {
        "ran_at": now_utc(),
        "status": "clean" if not hits else "findings",
        "findings": hits,
    })


def _run_python_module_scan(name: str, args: List[str]) -> Dict[str, Any]:
    command = [sys.executable, "-m", *args]
    try:
        completed = subprocess.run(  # nosec B603
            command,
            cwd=str(code_root()),
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        status = "clean" if completed.returncode == 0 else "findings_or_error"
        try:
            parsed_stdout = json.loads(completed.stdout or "{}")
            if parsed_stdout.get("errors"):
                status = "findings_or_error"
        except json.JSONDecodeError:
            pass
        payload = {
            "ran_at": now_utc(),
            "status": status,
            "returncode": completed.returncode,
            "command": command,
            "stdout": completed.stdout[-8000:],
            "stderr": completed.stderr[-4000:],
        }
    except Exception as exc:
        payload = {
            "ran_at": now_utc(),
            "status": "error",
            "command": command,
            "error": str(exc),
        }
    return _save_scan(name, payload)


def run_scanner(name: str) -> Dict[str, Any]:
    if name == "placeholder":
        return run_placeholder_scan()
    if name == "bandit":
        return _run_python_module_scan("bandit", ["bandit", "-r", "atlas", "-f", "json"])
    if name == "pip-audit":
        return _run_python_module_scan("pip-audit", ["pip_audit", ".", "--format", "json", "--desc", "off", "--aliases", "off"])
    if name == "semgrep":
        executable = shutil.which("semgrep")
        if not executable:
            return _save_scan("semgrep", {
                "ran_at": now_utc(),
                "status": "unavailable",
                "error": "semgrep executable not found on PATH",
            })
        try:
            completed = subprocess.run(  # nosec B603
                [executable, "scan", "--config", "auto", "atlas"],
                cwd=str(code_root()),
                text=True,
                capture_output=True,
                timeout=120,
                check=False,
            )
            return _save_scan("semgrep", {
                "ran_at": now_utc(),
                "status": "clean" if completed.returncode == 0 else "findings_or_error",
                "returncode": completed.returncode,
                "stdout": completed.stdout[-8000:],
                "stderr": completed.stderr[-4000:],
            })
        except Exception as exc:
            return _save_scan("semgrep", {"ran_at": now_utc(), "status": "error", "error": str(exc)})
    raise ValueError(f"unsupported scanner: {name}")
