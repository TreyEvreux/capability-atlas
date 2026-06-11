"""Shared filesystem paths for Capability Atlas."""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    configured = os.environ.get("CAPABILITY_ATLAS_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    return code_root()


def code_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return here.parents[1]


def data_dir() -> Path:
    return repo_root() / "data"


def generated_dir() -> Path:
    return repo_root() / "generated"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
