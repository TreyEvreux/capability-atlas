"""Append-only research task log."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import data_dir, ensure_dir
from atlas.research.task_types import ResearchTask, TaskPriority, TaskStatus, now_utc

logger = logging.getLogger(__name__)

TASK_DIR = data_dir() / "tasks"
TASK_LOG_FILE = TASK_DIR / "task_log.jsonl"


def append_event(event: Dict[str, Any], *, path: Optional[Path] = None) -> None:
    log_path = path or TASK_LOG_FILE
    ensure_dir(log_path.parent)
    payload = dict(event)
    payload.setdefault("at_utc", now_utc())
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def read_log(*, path: Optional[Path] = None) -> List[Dict[str, Any]]:
    log_path = path or TASK_LOG_FILE
    if not log_path.exists():
        return []
    events: List[Dict[str, Any]] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            logger.warning("Skipping malformed task log line")
    return events


def enqueue_task(task: ResearchTask, *, path: Optional[Path] = None) -> Dict[str, Any]:
    event = {
        "event": "TASK_QUEUED",
        "task": task.to_dict(),
        "task_id": task.id,
    }
    append_event(event, path=path)
    return {"success": True, "task_id": task.id, "status": task.status.value}


def update_task_status(
    task_id: str,
    status: TaskStatus,
    *,
    reason: str = "",
    result: Optional[Dict[str, Any]] = None,
    path: Optional[Path] = None,
) -> Dict[str, Any]:
    event = {
        "event": "TASK_STATUS",
        "task_id": task_id,
        "status": status.value,
        "reason": reason[:500],
        "result": result or {},
    }
    append_event(event, path=path)
    return {"success": True, "task_id": task_id, "status": status.value}


def get_task_history(task_id: str, *, path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return [event for event in read_log(path=path) if event.get("task_id") == task_id]


def current_tasks(*, path: Optional[Path] = None) -> List[Dict[str, Any]]:
    tasks: Dict[str, Dict[str, Any]] = {}
    for event in read_log(path=path):
        event_type = event.get("event")
        task_id = event.get("task_id")
        if not task_id:
            continue
        if event_type == "TASK_QUEUED":
            task = dict(event.get("task") or {})
            task.setdefault("id", task_id)
            tasks[task_id] = task
            continue
        if event_type == "TASK_STATUS" and task_id in tasks:
            tasks[task_id]["status"] = event.get("status", tasks[task_id].get("status"))
            tasks[task_id]["updated_at"] = event.get("at_utc")
            if event.get("result"):
                tasks[task_id]["result"] = event.get("result")
            if event.get("reason"):
                tasks[task_id]["status_reason"] = event.get("reason")
    return sorted(tasks.values(), key=_task_sort_key)


def get_task(task_id: str, *, path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    for task in current_tasks(path=path):
        if task.get("id") == task_id:
            return task
    return None


def cancel_task(task_id: str, *, reason: str = "", path: Optional[Path] = None) -> Dict[str, Any]:
    task = get_task(task_id, path=path)
    if not task:
        return {"success": False, "task_id": task_id, "error": "unknown task"}
    return update_task_status(
        task_id,
        TaskStatus.CANCELLED,
        reason=reason or "Task cancelled.",
        path=path,
    )


def requeue_task(task_id: str, *, reason: str = "", path: Optional[Path] = None) -> Dict[str, Any]:
    task = get_task(task_id, path=path)
    if not task:
        return {"success": False, "task_id": task_id, "error": "unknown task"}
    if task.get("status") == TaskStatus.RUNNING.value:
        return {"success": False, "task_id": task_id, "error": "cannot requeue running task"}
    return update_task_status(
        task_id,
        TaskStatus.QUEUED,
        reason=reason or "Task requeued.",
        path=path,
    )


def queue_status(*, path: Optional[Path] = None) -> Dict[str, Any]:
    tasks = current_tasks(path=path)
    by_status: Dict[str, int] = {}
    by_priority: Dict[str, int] = {}
    for task in tasks:
        status = str(task.get("status") or "unknown")
        priority = str(task.get("priority") or "unknown")
        by_status[status] = by_status.get(status, 0) + 1
        by_priority[priority] = by_priority.get(priority, 0) + 1
    return {
        "total": len(tasks),
        "by_status": dict(sorted(by_status.items())),
        "by_priority": dict(sorted(by_priority.items())),
        "next_task": next_task(path=path),
    }


def _task_sort_key(task: Dict[str, Any]) -> tuple[int, str]:
    priority_order = {
        TaskPriority.URGENT.value: 0,
        TaskPriority.STALE_RECHECK.value: 1,
        TaskPriority.NORMAL.value: 2,
        TaskPriority.BACKGROUND.value: 3,
        TaskPriority.IDLE.value: 4,
    }
    status_order = {
        TaskStatus.RUNNING.value: 0,
        TaskStatus.QUEUED.value: 1,
        TaskStatus.BLOCKED.value: 2,
        TaskStatus.NEEDS_REVIEW.value: 3,
        TaskStatus.COMPLETE.value: 4,
        TaskStatus.FAILED.value: 5,
        TaskStatus.CANCELLED.value: 6,
    }
    return (
        status_order.get(str(task.get("status")), 99),
        priority_order.get(str(task.get("priority")), 99),
        str(task.get("created_at", "")),
    )


def next_task(*, path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    for task in current_tasks(path=path):
        if task.get("status") == TaskStatus.QUEUED.value:
            return task
    return None
