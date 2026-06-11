"""Human-facing operator dashboard for Atlas."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.capabilities.registry import stale_capability_rankings
from atlas.cost.governor import cost_status
from atlas.research.scheduler import scheduler_status
from atlas.research.service_runner import service_status
from atlas.research.task_log import queue_status
from atlas.review import review_queue
from atlas.schemas.core import now_utc
from atlas.security.audit import security_audit
from atlas.security.scanners import scan_state
from atlas.store.query import atlas_status


ACTIVE_STATUSES = {"queued", "running", "blocked"}
REQUIRED_SCANS = {"placeholder", "bandit", "pip-audit"}
PRIMARY_REVIEW_KINDS = {"decision_packet", "opportunity", "research_brief", "source_review"}


def _action(priority: int, title: str, command: str, why: str) -> Dict[str, Any]:
    return {
        "priority": priority,
        "title": title,
        "command": command,
        "why": why,
    }


def _scan_attention(scans: Dict[str, Any]) -> List[str]:
    state = scans.get("scans") or {}
    missing = sorted(REQUIRED_SCANS - set(state))
    not_clean = sorted(
        name for name, payload in state.items()
        if name in REQUIRED_SCANS and payload.get("status") != "clean"
    )
    return [f"missing:{name}" for name in missing] + [f"not_clean:{name}" for name in not_clean]


def _compact_next_task(task: Dict[str, Any] | None) -> Dict[str, Any] | None:
    if not task:
        return None
    return {
        "id": task.get("id"),
        "status": task.get("status"),
        "priority": task.get("priority"),
        "type": task.get("type"),
        "project_ref": task.get("project_ref"),
        "topic": task.get("topic"),
        "provided_link_count": len(task.get("provided_links") or []),
        "desired_output": task.get("desired_output"),
    }


def _review_counts(items: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        kind = str(item.get("kind") or "unknown")
        counts[kind] = counts.get(kind, 0) + 1
    return dict(sorted(counts.items()))


def _format_counts(counts: Dict[str, Any]) -> str:
    if not counts:
        return "none"
    return ", ".join(f"{key}: {value}" for key, value in sorted(counts.items()))


def _format_list(items: List[Any]) -> str:
    if not items:
        return "none"
    return ", ".join(str(item) for item in items)


def operator_dashboard_report() -> Dict[str, Any]:
    """Return a compact, human-oriented state summary for operating Atlas."""
    status = atlas_status()
    queue = queue_status()
    reviews = review_queue()
    service = service_status()
    cost = cost_status()
    audit = security_audit()
    scans = scan_state()
    scheduler = scheduler_status()
    stale_rankings = stale_capability_rankings()
    stale_claims = scheduler.get("stale_claim_candidates") or []

    by_status = queue.get("by_status") or {}
    active_queue_count = sum(int(by_status.get(status_name) or 0) for status_name in ACTIVE_STATUSES)
    review_items = list(reviews.get("items") or [])
    review_by_kind = _review_counts(review_items)
    review_count = int(reviews.get("total") or len(review_items))
    primary_review_count = sum(
        count for kind, count in review_by_kind.items()
        if kind in PRIMARY_REVIEW_KINDS
    )
    paused = bool((service.get("worker") or {}).get("paused"))
    stop_requested = bool((service.get("stop") or {}).get("stop_requested"))
    paid_api_enabled = bool((cost.get("policy") or {}).get("paid_api_enabled"))
    scan_attention = _scan_attention(scans)
    security_warnings = list(audit.get("warnings") or [])
    attention_items: List[str] = []
    actions: List[Dict[str, Any]] = []

    if stop_requested:
        attention_items.append("service_stop_requested")
        actions.append(_action(
            1,
            "Clear the service stop flag",
            "python -m atlas.cli service clear-stop",
            "The bounded service will not continue while a stop request is present.",
        ))
    if paused:
        attention_items.append("worker_paused")
        actions.append(_action(
            2,
            "Resume the worker",
            "python -m atlas.cli worker resume",
            "The worker is paused and will not start new tasks.",
        ))
    if active_queue_count:
        attention_items.append("active_queue_items")
        actions.append(_action(
            3,
            "Run one bounded worker cycle",
            "python -m atlas.cli worker run-loop --max-tasks 1",
            "There are queued, running, or blocked tasks that need operator attention.",
        ))
    if primary_review_count or review_count:
        attention_items.append("review_backlog")
        actions.append(_action(
            4,
            "Review generated artifacts",
            "python -m atlas.cli review list",
            "Atlas has generated decisions, opportunities, briefs, or unverified evidence waiting for review.",
        ))
    if stale_rankings:
        attention_items.append("stale_capability_rankings")
        actions.append(_action(
            5,
            "Queue stale capability-ranking refreshes",
            "python -m atlas.cli schedule stale-rankings --limit 3",
            "Capability rankings should not remain authoritative after their freshness window expires.",
        ))
    if stale_claims:
        attention_items.append("stale_claims")
        actions.append(_action(
            6,
            "Queue stale claim rechecks",
            "python -m atlas.cli schedule stale-rechecks --limit 3",
            "Stale claims should be rechecked before confident reuse.",
        ))
    if audit.get("status") != "clean" or security_warnings:
        attention_items.append("security_attention")
        actions.append(_action(
            7,
            "Inspect the security posture",
            "python -m atlas.cli security audit",
            "The internal security audit has warnings or needs review.",
        ))
    if scan_attention:
        attention_items.append("scanner_attention")
        actions.append(_action(
            8,
            "Refresh required security scans",
            "python -m atlas.cli security scan placeholder",
            "One or more required scanner states are missing or not clean.",
        ))
    if paid_api_enabled:
        attention_items.append("paid_api_enabled")
        actions.append(_action(
            9,
            "Review the cost policy",
            "python -m atlas.cli cost status",
            "Atlas is not in the default free-only mode.",
        ))
    if not actions:
        actions.append(_action(
            10,
            "Run a real project proof pass",
            "python -m atlas.cli report operator-dashboard --markdown",
            "The operating surface is quiet; the next finish-line item is proving the full loop on a real project.",
        ))

    actions.sort(key=lambda item: int(item.get("priority") or 99))
    return {
        "generated_at": now_utc(),
        "status": "attention_needed" if attention_items else "steady",
        "attention_items": attention_items,
        "summary": {
            "objects": status.get("counts") or {},
            "queue_total": queue.get("total"),
            "queue_by_status": queue.get("by_status") or {},
            "queue_by_priority": queue.get("by_priority") or {},
            "review_backlog": review_count,
            "primary_review_backlog": primary_review_count,
            "review_by_kind": review_by_kind,
            "stale_capability_rankings": len(stale_rankings),
            "stale_claims": len(stale_claims),
            "security_status": audit.get("status"),
            "security_warnings": security_warnings,
            "scan_attention": scan_attention,
            "cost_mode": cost.get("mode"),
            "estimated_spend_usd": cost.get("estimated_spend_usd"),
            "paid_api_enabled": paid_api_enabled,
            "worker_paused": paused,
            "service_stop_requested": stop_requested,
        },
        "next_task": _compact_next_task(queue.get("next_task")),
        "review_sample": sorted(
            review_items,
            key=lambda item: (
                0 if str(item.get("kind") or "") in PRIMARY_REVIEW_KINDS else 1,
                str(item.get("kind") or ""),
                str(item.get("id") or ""),
            ),
        )[:8],
        "stale_capability_rankings": stale_rankings[:8],
        "stale_claims": stale_claims[:8],
        "service": {
            "paused": paused,
            "stop_requested": stop_requested,
            "last_health": service.get("health") or {},
            "run_log": service.get("run_log"),
        },
        "cost": {
            "mode": cost.get("mode"),
            "estimated_spend_usd": cost.get("estimated_spend_usd"),
            "blocked_events": cost.get("blocked_events"),
            "spend_by_lane_usd": cost.get("spend_by_lane_usd") or {},
        },
        "recommended_actions": actions[:10],
        "rule": (
            "The operator dashboard is a control-room summary. It does not promote evidence, "
            "verify claims, run tasks, install packages, execute code, or mutate target projects."
        ),
    }


def render_operator_dashboard_markdown(report: Dict[str, Any]) -> str:
    summary = report.get("summary") or {}
    lines = [
        "# Atlas Operator Dashboard",
        "",
        f"Status: `{report.get('status')}`",
        f"Generated: `{report.get('generated_at')}`",
        "",
        "## At A Glance",
        "",
        f"- Queue: {summary.get('queue_total')} total; status: {_format_counts(summary.get('queue_by_status') or {})}",
        f"- Review backlog: {summary.get('review_backlog')} total; primary: {summary.get('primary_review_backlog')}; by kind: {_format_counts(summary.get('review_by_kind') or {})}",
        f"- Stale capability rankings: {summary.get('stale_capability_rankings')}",
        f"- Stale claims: {summary.get('stale_claims')}",
        f"- Security: {summary.get('security_status')}; warnings: {_format_list(summary.get('security_warnings') or [])}",
        f"- Cost: {summary.get('cost_mode')}; estimated spend ${summary.get('estimated_spend_usd')}",
        f"- Worker paused: {summary.get('worker_paused')}; service stop requested: {summary.get('service_stop_requested')}",
        "",
        "## Recommended Actions",
        "",
    ]
    for index, action in enumerate(report.get("recommended_actions") or [], start=1):
        lines.append(f"{index}. **{action.get('title')}**")
        lines.append(f"   Priority: {action.get('priority')}")
        lines.append(f"   Command: `{action.get('command')}`")
        lines.append(f"   Why: {action.get('why')}")
    lines.append("")

    next_task = report.get("next_task")
    lines.extend(["## Next Task", ""])
    if next_task:
        lines.append(f"- `{next_task.get('id')}` {next_task.get('priority')} {next_task.get('type')}: {next_task.get('topic')}")
        if next_task.get("project_ref"):
            lines.append(f"  Project: {next_task.get('project_ref')}")
        lines.append(f"  Links: {next_task.get('provided_link_count')}; output: {next_task.get('desired_output')}")
    else:
        lines.append("No queued next task.")
    lines.append("")

    lines.extend(["## Review Sample", ""])
    review_sample = report.get("review_sample") or []
    if not review_sample:
        lines.append("No review items currently surfaced.")
    for item in review_sample:
        lines.append(f"- **{item.get('kind')}:{item.get('id')}** `{item.get('status')}` - {item.get('title')}")
    lines.append("")

    lines.extend(["## Stale Items", ""])
    stale_rankings = report.get("stale_capability_rankings") or []
    stale_claims = report.get("stale_claims") or []
    if not stale_rankings and not stale_claims:
        lines.append("No stale rankings or claims currently surfaced.")
    for item in stale_rankings:
        lines.append(f"- Ranking `{item.get('ranking_id')}` for {item.get('capability_area_name')}: {item.get('stale_reason')}")
    for item in stale_claims:
        lines.append(f"- Claim `{item.get('id')}`: {item.get('statement')}")
    lines.extend(["", "## Boundary", "", report.get("rule") or "Advisory dashboard only."])
    return "\n".join(lines)
