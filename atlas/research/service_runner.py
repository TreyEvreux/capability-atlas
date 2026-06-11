"""Bounded service runner for persistent Atlas research work."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List

from atlas.cost.governor import cost_status
from atlas.paths import data_dir, ensure_dir
from atlas.research.service_control import is_worker_paused, worker_control_status
from atlas.research.task_log import queue_status
from atlas.research.worker import run_loop
from atlas.schemas.core import now_utc


CONTROL_DIR = data_dir() / "control"
LOG_DIR = data_dir() / "logs"
STOP_FILE = CONTROL_DIR / "service_stop.json"
HEALTH_FILE = LOG_DIR / "service_health.json"
RUN_LOG_FILE = LOG_DIR / "service_runs.jsonl"


def _append_run_log(payload: Dict[str, Any]) -> None:
    ensure_dir(RUN_LOG_FILE.parent)
    with RUN_LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def request_service_stop(reason: str = "") -> Dict[str, Any]:
    ensure_dir(STOP_FILE.parent)
    payload = {"stop_requested": True, "reason": reason[:1000], "requested_at": now_utc()}
    STOP_FILE.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def clear_service_stop() -> Dict[str, Any]:
    if STOP_FILE.exists():
        STOP_FILE.unlink()
    return {"stop_requested": False}


def service_status() -> Dict[str, Any]:
    stop_payload: Dict[str, Any] = {}
    if STOP_FILE.exists():
        try:
            stop_payload = json.loads(STOP_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stop_payload = {"stop_requested": True, "reason": "stop file unreadable"}
    health: Dict[str, Any] = {}
    if HEALTH_FILE.exists():
        try:
            health = json.loads(HEALTH_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            health = {"error": "health file unreadable"}
    return {
        "stop": stop_payload or {"stop_requested": False},
        "worker": worker_control_status(),
        "cost": cost_status(),
        "queue": queue_status(),
        "health": health,
        "run_log": str(RUN_LOG_FILE),
    }


def run_service_cycle(*, max_tasks: int = 1) -> Dict[str, Any]:
    started = now_utc()
    if STOP_FILE.exists():
        result = {"success": True, "status": "stopped", "attempted": 0, "results": []}
    elif is_worker_paused():
        result = {
            "success": True,
            "status": "paused",
            "attempted": 0,
            "results": [],
            "control": worker_control_status(),
        }
    else:
        result = run_loop(max_tasks=max_tasks)
    payload = {
        "started_at": started,
        "finished_at": now_utc(),
        "max_tasks": max_tasks,
        "result": result,
        "queue": queue_status(),
    }
    ensure_dir(HEALTH_FILE.parent)
    HEALTH_FILE.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _append_run_log(payload)
    return payload


def run_bounded_service(
    *,
    cycles: int = 1,
    max_tasks_per_cycle: int = 1,
    sleep_seconds: float = 0.0,
) -> Dict[str, Any]:
    if cycles < 1:
        return {"success": False, "error": "cycles must be at least 1"}
    results: List[Dict[str, Any]] = []
    for index in range(cycles):
        cycle = run_service_cycle(max_tasks=max_tasks_per_cycle)
        results.append(cycle)
        if cycle.get("result", {}).get("status") == "stopped":
            break
        if sleep_seconds > 0 and index < cycles - 1:
            time.sleep(sleep_seconds)
    return {
        "success": True,
        "cycles_requested": cycles,
        "cycles_completed": len(results),
        "results": results,
        "status": service_status(),
    }
