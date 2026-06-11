"""Cost policy, budget checks, and append-only spend ledger."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import data_dir, ensure_dir
from atlas.schemas.core import now_utc


LANE_FREE = "free"
LANE_LOCAL_MODEL = "local_model"
LANE_PAID_API = "paid_api"
VALID_LANES = {LANE_FREE, LANE_LOCAL_MODEL, LANE_PAID_API}


def cost_dir() -> Path:
    return data_dir() / "cost"


def policy_file() -> Path:
    return cost_dir() / "cost_policy.json"


def ledger_file() -> Path:
    return cost_dir() / "cost_ledger.jsonl"


def default_policy() -> Dict[str, Any]:
    return {
        "version": 1,
        "default_lane": LANE_FREE,
        "free_lane_enabled": True,
        "local_model_enabled": True,
        "paid_api_enabled": False,
        "default_task_budget_usd": 0.0,
        "daily_cap_usd": 0.0,
        "weekly_cap_usd": 0.0,
        "monthly_cap_usd": 0.0,
        "require_explicit_task_budget_for_paid_api": True,
        "currency": "USD",
    }


def load_policy() -> Dict[str, Any]:
    path = policy_file()
    if not path.exists():
        return default_policy()
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        loaded = {"policy_error": "cost policy unreadable"}
    policy = default_policy()
    policy.update(loaded)
    return policy


def write_policy(updates: Dict[str, Any]) -> Dict[str, Any]:
    policy = load_policy()
    allowed = set(default_policy())
    for key, value in updates.items():
        if key not in allowed:
            raise ValueError(f"unsupported cost policy field: {key}")
        policy[key] = value
    ensure_dir(policy_file().parent)
    policy_file().write_text(json.dumps(policy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return policy


def read_ledger() -> List[Dict[str, Any]]:
    path = ledger_file()
    if not path.exists():
        return []
    events: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            events.append({"event": "LEDGER_READ_ERROR", "raw": line[:500]})
    return events


def append_ledger_event(event: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(event)
    payload.setdefault("at_utc", now_utc())
    payload.setdefault("currency", "USD")
    ensure_dir(ledger_file().parent)
    with ledger_file().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return payload


def _cost_total(events: List[Dict[str, Any]]) -> float:
    total = 0.0
    for event in events:
        if event.get("event") not in {"COST_AUTHORIZED", "COST_RECORDED"}:
            continue
        try:
            total += float(event.get("estimated_cost_usd") or event.get("actual_cost_usd") or 0)
        except (TypeError, ValueError):
            continue
    return round(total, 6)


def _task_budget(task: Optional[Dict[str, Any]], policy: Dict[str, Any]) -> float:
    budget = (task or {}).get("budget") if isinstance((task or {}).get("budget"), dict) else {}
    try:
        return float(budget.get("max_cost_usd", policy.get("default_task_budget_usd", 0.0)) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def cost_status() -> Dict[str, Any]:
    policy = load_policy()
    events = read_ledger()
    by_lane: Dict[str, float] = {}
    blocked = 0
    for event in events:
        lane = str(event.get("lane") or "unknown")
        if event.get("event") == "COST_BLOCKED":
            blocked += 1
            continue
        if event.get("event") not in {"COST_AUTHORIZED", "COST_RECORDED"}:
            continue
        try:
            amount = float(event.get("estimated_cost_usd") or event.get("actual_cost_usd") or 0)
        except (TypeError, ValueError):
            amount = 0.0
        by_lane[lane] = round(by_lane.get(lane, 0.0) + amount, 6)
    return {
        "policy": policy,
        "ledger_path": str(ledger_file()),
        "total_events": len(events),
        "blocked_events": blocked,
        "estimated_spend_usd": _cost_total(events),
        "spend_by_lane_usd": dict(sorted(by_lane.items())),
        "mode": "free_only" if not policy.get("paid_api_enabled") else "paid_api_allowed",
    }


def authorize_spend(
    *,
    lane: str,
    estimated_cost_usd: float = 0.0,
    task: Optional[Dict[str, Any]] = None,
    reason: str = "",
    units: Optional[Dict[str, Any]] = None,
    record: bool = True,
) -> Dict[str, Any]:
    policy = load_policy()
    normalized_lane = str(lane or "").strip()
    if normalized_lane not in VALID_LANES:
        result = {"ok": False, "reason": "invalid_lane", "lane": normalized_lane}
    else:
        try:
            estimated = float(estimated_cost_usd or 0.0)
        except (TypeError, ValueError):
            estimated = -1.0
        task_budget = _task_budget(task, policy)
        ledger_total = _cost_total(read_ledger())
        result = {
            "ok": True,
            "lane": normalized_lane,
            "estimated_cost_usd": max(0.0, estimated),
            "task_budget_usd": task_budget,
            "policy_mode": "free_only" if not policy.get("paid_api_enabled") else "paid_api_allowed",
            "remaining_daily_budget_usd": max(0.0, float(policy.get("daily_cap_usd") or 0.0) - ledger_total),
        }
        if estimated < 0:
            result.update({"ok": False, "reason": "negative_or_invalid_estimated_cost"})
        elif normalized_lane == LANE_FREE and estimated > 0:
            result.update({"ok": False, "reason": "free_lane_must_be_zero_cost"})
        elif normalized_lane == LANE_FREE and not policy.get("free_lane_enabled", True):
            result.update({"ok": False, "reason": "free_lane_disabled"})
        elif normalized_lane == LANE_LOCAL_MODEL and not policy.get("local_model_enabled", True):
            result.update({"ok": False, "reason": "local_model_lane_disabled"})
        elif normalized_lane == LANE_PAID_API and not policy.get("paid_api_enabled", False):
            result.update({"ok": False, "reason": "paid_api_disabled_by_policy"})
        elif normalized_lane == LANE_PAID_API and policy.get("require_explicit_task_budget_for_paid_api", True) and task_budget <= 0:
            result.update({"ok": False, "reason": "paid_api_requires_explicit_task_budget"})
        elif estimated > task_budget:
            result.update({"ok": False, "reason": "task_budget_exceeded"})
        elif float(policy.get("daily_cap_usd") or 0.0) > 0 and ledger_total + estimated > float(policy.get("daily_cap_usd") or 0.0):
            result.update({"ok": False, "reason": "daily_budget_exceeded"})

    if record:
        event = {
            "event": "COST_AUTHORIZED" if result.get("ok") else "COST_BLOCKED",
            "lane": result.get("lane", lane),
            "estimated_cost_usd": result.get("estimated_cost_usd", estimated_cost_usd),
            "task_id": (task or {}).get("id"),
            "project_ref": (task or {}).get("project_ref"),
            "reason": reason[:1000],
            "units": units or {},
            "decision_reason": result.get("reason", "authorized"),
        }
        result["ledger_event"] = append_ledger_event(event)
    return result


def record_actual_cost(
    *,
    lane: str,
    actual_cost_usd: float,
    task_id: str = "",
    project_ref: str = "",
    reason: str = "",
    units: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    event = append_ledger_event({
        "event": "COST_RECORDED",
        "lane": lane,
        "actual_cost_usd": float(actual_cost_usd or 0.0),
        "task_id": task_id,
        "project_ref": project_ref,
        "reason": reason[:1000],
        "units": units or {},
    })
    return {"success": True, "event": event, "status": cost_status()}
