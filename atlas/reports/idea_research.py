"""Turn idea-alignment briefs into governed follow-up research tasks."""

from __future__ import annotations

from urllib.parse import urlparse
from typing import Any, Dict, List

from atlas.agent_interface import request_research_task
from atlas.reports.idea_alignment import idea_alignment_report
from atlas.research.task_log import current_tasks


ACTIVE_STATUSES = {"queued", "running", "blocked"}
MAX_TOPIC_CHARS = 950


def _short(value: str, *, limit: int = MAX_TOPIC_CHARS) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _unique(values: List[str]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def _task_type_for_candidate(candidate: Dict[str, Any]) -> str:
    proof_text = " ".join(candidate.get("missing_proof") or []).lower()
    risks = " ".join(candidate.get("risk_flags") or []).lower()
    if "dependency" in proof_text or "vulnerab" in proof_text:
        return "dependency_review"
    if "security" in proof_text or "pickle" in risks or "binary" in risks:
        return "security_review"
    return "source_review"


def _is_external_link(source_ref: str) -> bool:
    parsed = urlparse(source_ref)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _candidate_task(idea: str, candidate: Dict[str, Any], *, project_ref: str, priority: str) -> Dict[str, Any]:
    title = str(candidate.get("title") or candidate.get("source_ref") or "source candidate")
    missing = "; ".join(candidate.get("missing_proof") or []) or "specific adoption proof still needs review"
    risks = "; ".join(candidate.get("risk_flags") or []) or "no adapter-level risk flags"
    topic = _short(
        "Review source candidate "
        f"{title} for idea '{idea}'. Confirm project fit, exact reuse tier, licensing/security posture, "
        f"and missing proof. Missing proof: {missing}. Current risk flags: {risks}."
    )
    source_ref = str(candidate.get("source_ref") or "").strip()
    external_link = _is_external_link(source_ref)
    return {
        "topic": topic,
        "task_type": _task_type_for_candidate(candidate),
        "priority": priority,
        "requested_by": "Atlas idea alignment",
        "project_ref": project_ref or None,
        "allowed_sources": ["provided_links"] if external_link else ["atlas_only"],
        "provided_links": [source_ref] if external_link else [],
        "desired_output": "research_brief",
        "reason": "Promising saved source candidate needs proof-aware review before adoption.",
        "source_ref": source_ref,
        "candidate_id": candidate.get("candidate_id"),
    }


def suggested_idea_research_tasks(
    report: Dict[str, Any],
    *,
    priority: str = "background",
    max_tasks: int = 3,
) -> List[Dict[str, Any]]:
    """Build task specs from an idea-alignment report without queueing them."""
    idea = str(report.get("idea") or "")
    project_ref = str(report.get("project_ref") or "")
    tasks: List[Dict[str, Any]] = []

    for candidate in report.get("best_fit_candidates") or []:
        tasks.append(_candidate_task(idea, candidate, project_ref=project_ref, priority=priority))
        if len(tasks) >= max_tasks:
            return tasks

    posture = str(report.get("posture") or "")
    if len(tasks) < max_tasks and posture != "strong_starting_point":
        tasks.append({
            "topic": _short(
                f"Run an Atlas-only gap scan for idea '{idea}'. Identify missing capabilities, missing evidence, "
                "source categories to research next, and the highest-leverage next source-review targets."
            ),
            "task_type": "opportunity_scan",
            "priority": priority,
            "requested_by": "Atlas idea alignment",
            "project_ref": project_ref or None,
            "allowed_sources": ["atlas_only"],
            "provided_links": [],
            "desired_output": "decision_packet",
            "reason": "Idea coverage is not strong enough for an implementation plan.",
            "source_ref": "",
            "candidate_id": "",
        })

    if len(tasks) < max_tasks and report.get("missing_proof"):
        proof_items = "; ".join(_unique(list(report.get("missing_proof") or []))[:5])
        tasks.append({
            "topic": _short(
                f"Create a proof plan for idea '{idea}'. Convert these missing-proof items into concrete checks, "
                f"acceptance criteria, and source targets: {proof_items}."
            ),
            "task_type": "plan_validation",
            "priority": priority,
            "requested_by": "Atlas idea alignment",
            "project_ref": project_ref or None,
            "allowed_sources": ["atlas_only"],
            "provided_links": [],
            "desired_output": "decision_packet",
            "reason": "Idea has useful signals but needs explicit proof gates before build planning.",
            "source_ref": "",
            "candidate_id": "",
        })

    return tasks[:max_tasks]


def idea_research_plan(
    idea: str,
    *,
    project_ref: str = "",
    priority: str = "background",
    limit: int = 8,
    max_tasks: int = 3,
) -> Dict[str, Any]:
    report = idea_alignment_report(idea, project_ref=project_ref, limit=limit)
    return {
        "queue_enabled": False,
        "report": report,
        "suggested_tasks": suggested_idea_research_tasks(report, priority=priority, max_tasks=max_tasks),
    }


def queue_idea_research(
    idea: str,
    *,
    project_ref: str = "",
    priority: str = "background",
    limit: int = 8,
    max_tasks: int = 3,
    queue: bool = False,
) -> Dict[str, Any]:
    plan = idea_research_plan(
        idea,
        project_ref=project_ref,
        priority=priority,
        limit=limit,
        max_tasks=max_tasks,
    )
    if not queue:
        return plan

    active_topics = {
        str(task.get("topic") or "")
        for task in current_tasks()
        if str(task.get("status") or "") in ACTIVE_STATUSES
    }
    created: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for spec in plan["suggested_tasks"]:
        if spec["topic"] in active_topics:
            skipped.append({"topic": spec["topic"], "reason": "matching active task already exists"})
            continue
        result = request_research_task(
            spec["topic"],
            task_type=spec["task_type"],
            priority=spec["priority"],
            requested_by=spec["requested_by"],
            project_ref=spec.get("project_ref"),
            allowed_sources=spec.get("allowed_sources") or ["atlas_only"],
            provided_links=spec.get("provided_links") or [],
            desired_output=spec["desired_output"],
            max_cost_usd=0.0,
        )
        if result.get("success"):
            created.append(result)
            active_topics.add(spec["topic"])
        else:
            skipped.append({"topic": spec["topic"], "reason": "task intake rejected", "result": result})

    payload = dict(plan)
    payload["queue_enabled"] = True
    payload["created_count"] = len(created)
    payload["skipped_count"] = len(skipped)
    payload["created_tasks"] = created
    payload["skipped_tasks"] = skipped
    return payload
