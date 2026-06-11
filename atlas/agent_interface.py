"""Project/agent-facing Atlas interface.

This is a CLI-callable contract that can later be wrapped by MCP tools. It keeps
read/context operations separate from task intake writes.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from atlas.cost.governor import authorize_spend, cost_status
from atlas.promotion import promotion_candidates
from atlas.reports.planning import decision_packet_report, gap_report, opportunity_report
from atlas.reports.research_brief import research_brief_report
from atlas.research.task_log import enqueue_task, queue_status
from atlas.research.task_types import ResearchTask, TaskPriority, TaskType
from atlas.review import review_queue
from atlas.security.task_gate import MAX_PROVIDED_LINKS, MAX_TASK_TEXT_CHARS, check_research_task
from atlas.store.files import read_object
from atlas.store.query import atlas_status, in_project_scope, search
from atlas.validation.plan_reality import validate_plan_reality


def _bounded_text(value: Optional[str], *, field: str, required: bool = False) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise ValueError(f"{field} is required")
    if len(text) > MAX_TASK_TEXT_CHARS:
        raise ValueError(f"{field} exceeds {MAX_TASK_TEXT_CHARS} characters")
    return text


def _bounded_list(values: Optional[List[str]], *, field: str, max_items: int) -> List[str]:
    if not values:
        return []
    if len(values) > max_items:
        raise ValueError(f"{field} exceeds {max_items} items")
    return [_bounded_text(value, field=field) for value in values]


def _object_for_result(result: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return read_object(str(result["kind"]), str(result["id"]))
    except Exception:
        return {}


def _unverified_marker(kind: str, obj: Dict[str, Any]) -> str:
    if kind == "claim":
        return str(obj.get("tier") or "unknown")
    if kind in {"capability", "evidence"}:
        return str(obj.get("trust_tier") or "unknown")
    if kind == "source_review" and obj.get("reviewed_by") == "Atlas worker":
        return "worker_review"
    if kind == "opportunity":
        return str(obj.get("decision_status") or "unknown")
    if kind == "decision_packet":
        return str(obj.get("status") or "unknown")
    if kind == "research_brief":
        return str(obj.get("status") or "unknown")
    return "unknown"


def _is_unverified(kind: str, obj: Dict[str, Any]) -> bool:
    if kind == "claim":
        return obj.get("tier") == "unverified"
    if kind in {"capability", "evidence"}:
        return obj.get("trust_tier") == "unverified"
    if kind == "source_review":
        return obj.get("reviewed_by") == "Atlas worker"
    return False


def _project_scoped_report_items(items: List[Dict[str, Any]], project_ref: str) -> List[Dict[str, Any]]:
    scoped = []
    for item in items:
        if in_project_scope(item, project_ref, include_global=True):
            scoped.append(item)
    return scoped


def _project_scoped_promotion_candidates(project_ref: Optional[str]) -> Dict[str, Any]:
    payload = promotion_candidates()
    if not project_ref:
        return payload
    items = []
    for item in payload.get("items", []):
        obj = _object_for_result({"kind": item.get("kind"), "id": item.get("id")})
        if obj and in_project_scope(obj, project_ref, include_global=True):
            items.append(item)
    return {"total": len(items), "items": items}


def agent_context(
    query: str,
    *,
    project_ref: Optional[str] = None,
    include_unverified: bool = False,
    limit: int = 10,
) -> Dict[str, Any]:
    raw_results = search(
        query,
        limit=max(limit * 3, limit),
        project_ref=project_ref,
        include_global=True,
    )
    results: List[Dict[str, Any]] = []
    excluded = 0
    for result in raw_results:
        obj = _object_for_result(result)
        if not include_unverified and _is_unverified(str(result["kind"]), obj):
            excluded += 1
            continue
        enriched = dict(result)
        enriched["trust_marker"] = _unverified_marker(str(result["kind"]), obj)
        results.append(enriched)
        if len(results) >= limit:
            break

    gaps = gap_report()
    opportunities = opportunity_report()
    if project_ref:
        gaps["gaps"] = [gap for gap in gaps.get("gaps", []) if gap.get("project") == project_ref]
        opportunities["opportunities"] = [
            opp for opp in opportunities.get("opportunities", [])
            if opp.get("project") in {project_ref, "unknown"}
        ]
        gaps["total_goals"] = len(gaps.get("gaps", []))
        opportunities["total"] = len(opportunities.get("opportunities", []))

    decision_packets = decision_packet_report()
    research_briefs = research_brief_report()
    if project_ref:
        decision_packets["packets"] = _project_scoped_report_items(decision_packets.get("packets", []), project_ref)
        decision_packets["total"] = len(decision_packets.get("packets", []))
        research_briefs["briefs"] = _project_scoped_report_items(research_briefs.get("briefs", []), project_ref)
        research_briefs["total"] = len(research_briefs.get("briefs", []))

    return {
        "query": query,
        "project_ref": project_ref,
        "visibility": {
            "include_unverified": include_unverified,
            "unverified_results_excluded": excluded,
            "note": "Context is advisory. Promotion requires governed evidence/claim review.",
        },
        "status": atlas_status(),
        "cost": cost_status(),
        "search_results": results,
        "opportunities": opportunities,
        "gaps": gaps,
        "decision_packets": decision_packets,
        "research_briefs": research_briefs,
        "plan_reality": validate_plan_reality(project_ref=project_ref),
        "queue": queue_status(),
        "review": review_queue(),
        "promotion": _project_scoped_promotion_candidates(project_ref),
    }


def request_research_task(
    topic: str,
    *,
    task_type: str = "custom",
    priority: str = "normal",
    requested_by: str = "project-agent",
    project_ref: Optional[str] = None,
    allowed_sources: Optional[List[str]] = None,
    provided_links: Optional[List[str]] = None,
    desired_output: str = "decision_packet",
    max_cost_usd: float = 0.0,
) -> Dict[str, Any]:
    try:
        clean_topic = _bounded_text(topic, field="topic", required=True)
        clean_requested_by = _bounded_text(requested_by, field="requested_by") or "project-agent"
        clean_project_ref = _bounded_text(project_ref, field="project_ref") or None
        clean_output = _bounded_text(desired_output, field="desired_output") or "decision_packet"
        clean_sources = _bounded_list(allowed_sources, field="allowed_sources", max_items=10)
        clean_links = _bounded_list(provided_links, field="provided_links", max_items=MAX_PROVIDED_LINKS)
        task_type_enum = TaskType(task_type)
        priority_enum = TaskPriority(priority)
        clean_max_cost = max(0.0, float(max_cost_usd or 0.0))
    except ValueError as exc:
        return {"success": False, "error": str(exc)}

    sources = clean_sources
    if not sources and clean_links:
        sources = ["provided_links"]
    task = ResearchTask.create(
        type=task_type_enum,
        topic=clean_topic,
        requested_by=clean_requested_by,
        priority=priority_enum,
        project_ref=clean_project_ref,
        allowed_sources=sources,
        provided_links=clean_links,
        desired_output=clean_output,
        budget={
            "max_runtime_minutes": 30,
            "max_sources": 20,
            "max_cost_usd": clean_max_cost,
        },
    )
    security_gate = check_research_task(task.to_dict())
    if not security_gate["ok"]:
        return {"success": False, "error": "security gate blocked task intake", "security_gate": security_gate}
    cost_gate = authorize_spend(
        lane="free",
        estimated_cost_usd=0.0,
        task=task.to_dict(),
        reason="Research task intake permits free/local queueing only by default.",
    )
    if not cost_gate["ok"]:
        return {"success": False, "error": "cost gate blocked task intake", "cost_gate": cost_gate}
    result = enqueue_task(task)
    result["task"] = task.to_dict()
    result["security_gate"] = security_gate
    result["cost_gate"] = cost_gate
    result["queue"] = queue_status()
    return result
