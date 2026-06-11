"""Plan-vs-reality validation.

This validator is deliberately conservative: it reports missing or unproven
mechanical proof as unknown instead of treating modeled intent as implementation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import repo_root
from atlas.store.files import list_objects


def _words(text: str) -> List[str]:
    return [part for part in text.replace("-", " ").lower().split() if part]


def _matches_need(need: str, capability: Dict[str, Any]) -> bool:
    haystack = " ".join(str(capability.get(field, "")) for field in ["id", "name", "category", "summary"]).lower()
    exact = need.lower() in haystack
    loose = all(part in haystack for part in _words(need))
    return exact or loose


def _source_path_status(source_ref: str) -> Dict[str, Any]:
    if not source_ref:
        return {"exists": "unknown", "reason": "no source_ref"}
    source = source_ref.strip()
    if source.startswith("atlas/") or source.startswith("atlas\\"):
        path = repo_root() / source
    elif ":\\" in source or source.startswith("/"):
        path = Path(source)
    else:
        return {"exists": "unknown", "reason": "source_ref is descriptive, not a mechanical path"}
    return {
        "exists": path.exists(),
        "path": str(path),
        "reason": "mechanical path checked",
    }


def _capability_status(capability: Dict[str, Any]) -> str:
    path_status = _source_path_status(str(capability.get("source_ref") or ""))
    active = capability.get("status") == "active"
    trusted = capability.get("trust_tier") in {"system_verified", "operator_verified"}
    if active and trusted and path_status["exists"] is True:
        return "mechanically_proven"
    if active and trusted and capability.get("evidence_refs"):
        return "evidence_backed"
    if active:
        return "modeled"
    return "unknown"


def validate_plan_reality(*, project_ref: Optional[str] = None) -> Dict[str, Any]:
    capabilities = list_objects("capability")
    goals = list_objects("goal")
    if project_ref:
        goals = [goal for goal in goals if goal.get("project") == project_ref]

    goal_results: List[Dict[str, Any]] = []
    for goal in goals:
        needs = []
        for need in goal.get("needed_capabilities", []):
            matches = [cap for cap in capabilities if _matches_need(str(need), cap)]
            if not matches:
                status = "missing"
            elif any(_capability_status(cap) == "mechanically_proven" for cap in matches):
                status = "mechanically_proven"
            elif any(_capability_status(cap) == "evidence_backed" for cap in matches):
                status = "evidence_backed"
            elif any(_capability_status(cap) == "modeled" for cap in matches):
                status = "modeled"
            else:
                status = "unknown"
            needs.append({
                "need": need,
                "status": status,
                "matched_capability_ids": [cap.get("id") for cap in matches],
            })
        goal_results.append({
            "goal_id": goal.get("id"),
            "project": goal.get("project"),
            "goal": goal.get("goal"),
            "needs": needs,
        })

    capability_results: List[Dict[str, Any]] = []
    for capability in capabilities:
        if capability.get("kind") != "internal":
            continue
        path_status = _source_path_status(str(capability.get("source_ref") or ""))
        if path_status["exists"] is True:
            mechanical_status = "proven_exists"
        elif path_status["exists"] is False:
            mechanical_status = "missing_path"
        else:
            mechanical_status = "unknown"
        capability_results.append({
            "capability_id": capability.get("id"),
            "name": capability.get("name"),
            "declared_status": capability.get("status"),
            "trust_tier": capability.get("trust_tier"),
            "source_ref": capability.get("source_ref"),
            "mechanical_status": mechanical_status,
            "mechanical_check": path_status,
        })

    summary = {
        "goals_checked": len(goal_results),
        "needs_missing": sum(1 for goal in goal_results for need in goal["needs"] if need["status"] == "missing"),
        "needs_unknown": sum(1 for goal in goal_results for need in goal["needs"] if need["status"] == "unknown"),
        "needs_mechanically_proven": sum(1 for goal in goal_results for need in goal["needs"] if need["status"] == "mechanically_proven"),
        "needs_evidence_backed": sum(1 for goal in goal_results for need in goal["needs"] if need["status"] == "evidence_backed"),
        "internal_capabilities_checked": len(capability_results),
        "internal_capabilities_unknown": sum(1 for cap in capability_results if cap["mechanical_status"] == "unknown"),
        "internal_capabilities_missing_path": sum(1 for cap in capability_results if cap["mechanical_status"] == "missing_path"),
    }
    return {
        "project_ref": project_ref,
        "summary": summary,
        "goals": goal_results,
        "internal_capabilities": capability_results,
        "rule": "Missing mechanical proof is reported as unknown, not passed.",
    }
