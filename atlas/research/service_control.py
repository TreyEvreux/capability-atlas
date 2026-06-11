"""File-backed controls for Atlas worker operation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from atlas.paths import data_dir, ensure_dir
from atlas.research.task_types import now_utc


def control_dir() -> Path:
    return data_dir() / "control"


def pause_file() -> Path:
    return control_dir() / "worker_pause.json"


def pause_worker(*, reason: str = "", paused_by: str = "operator") -> Dict[str, Any]:
    ensure_dir(control_dir())
    payload = {
        "paused": True,
        "paused_at": now_utc(),
        "paused_by": paused_by,
        "reason": reason[:500],
    }
    pause_file().write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def resume_worker() -> Dict[str, Any]:
    path = pause_file()
    existed = path.exists()
    if existed:
        path.unlink()
    return {"paused": False, "resumed_at": now_utc(), "removed_pause_file": existed}


def worker_control_status() -> Dict[str, Any]:
    path = pause_file()
    if not path.exists():
        return {"paused": False, "pause_file": str(path)}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        payload = {"paused": True, "reason": "Pause file exists but is malformed."}
    payload["paused"] = True
    payload["pause_file"] = str(path)
    return payload


def is_worker_paused() -> bool:
    return bool(worker_control_status().get("paused"))
