"""Minimal repository inventory generator for P0."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any, Dict, List

from atlas.paths import generated_dir, ensure_dir


SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "tmp",
    "temp",
    "artifacts",
    "generated",
    "dist",
    "build",
    ".mypy_cache",
    ".ruff_cache",
    "validation_external",
    "proving_gate_corpus",
    "workspaces",
    "clones",
}


def _iter_python_files(root: Path) -> List[Path]:
    files: List[Path] = []
    for path in root.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def _parse_python(path: Path, root: Path) -> Dict[str, Any]:
    rel = path.relative_to(root).as_posix()
    result: Dict[str, Any] = {
        "path": rel,
        "imports": [],
        "functions": [],
        "classes": [],
        "parse_error": "",
    }
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:
        result["parse_error"] = str(exc)
        return result
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.FunctionDef):
            result["functions"].append(node.name)
        elif isinstance(node, ast.AsyncFunctionDef):
            result["functions"].append(node.name)
        elif isinstance(node, ast.ClassDef):
            result["classes"].append(node.name)
    result["imports"] = sorted(imports)
    return result


def inventory_repo(repo_path: str, *, project_id: str = "repo") -> Dict[str, Any]:
    root = Path(repo_path).resolve()
    py_files = _iter_python_files(root)
    modules = [_parse_python(path, root) for path in py_files]
    tests = [module["path"] for module in modules if module["path"].startswith("tests/") or "/tests/" in module["path"]]
    skills = []
    for skill_path in sorted(root.rglob("SKILL.md")):
        if any(part in SKIP_DIRS for part in skill_path.parts):
            continue
        parent = skill_path.parent
        if parent.parent.name in {"skills", ".codex"} or parent.parent.parent.name == ".codex":
            skills.append(parent.name)
    cli_surfaces = []
    for entry_path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in entry_path.parts):
            continue
        if entry_path.name not in {"boot.py", "cli.py", "main.py", "__main__.py"}:
            continue
        text = entry_path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if "add_parser(" in line:
                rel = entry_path.relative_to(root).as_posix()
                cli_surfaces.append(f"{rel}: {line.strip()[:160]}")

    inventory = {
        "project_id": project_id,
        "repo_path": str(root),
        "module_count": len(modules),
        "test_file_count": len(tests),
        "skills": skills,
        "cli_surface_samples": cli_surfaces[:80],
        "modules": modules,
    }
    return inventory


def write_inventory(repo_path: str, *, project_id: str = "repo") -> str:
    inventory = inventory_repo(repo_path, project_id=project_id)
    out_dir = ensure_dir(generated_dir() / "inventories" / project_id)
    out_path = out_dir / "inventory.json"
    out_path.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return str(out_path)
