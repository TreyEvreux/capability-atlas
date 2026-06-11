"""Internal security posture report for Atlas."""

from __future__ import annotations

from typing import Any, Dict, Iterable

from atlas.cost.governor import cost_status
from atlas.research.scheduler import scheduler_status
from atlas.research.task_log import current_tasks, queue_status
from atlas.security.scanners import scan_state
from atlas.security.public_hygiene import public_hygiene_report
from atlas.security.url_policy import validate_external_url
from atlas.store.files import list_objects
from atlas.store.query import atlas_status


MCP_ALLOWED_TOOLS = {
    "atlas_health",
    "search_atlas",
    "get_atlas_object",
    "get_agent_context",
    "request_research",
    "list_research_queue",
    "get_research_task",
    "validate_plan",
    "list_review_items",
    "get_scheduler_status",
}
MCP_FORBIDDEN_TOOLS = {
    "promote_claim",
    "promote_evidence",
    "mark_reviewed",
    "ingest_local_docs",
    "execute_code",
    "install_package",
    "mutate_project",
}


def _risk_counts(items: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        for flag in item.get("risk_flags") or []:
            counts[str(flag)] = counts.get(str(flag), 0) + 1
    return dict(sorted(counts.items()))


def security_audit() -> Dict[str, Any]:
    evidence = list_objects("evidence")
    source_reviews = list_objects("source_review")
    tasks = current_tasks()

    trusted_risky_evidence = [
        item for item in evidence
        if item.get("risk_flags") and item.get("trust_tier") in {"system_verified", "operator_verified"}
    ]
    unknown_license_reviews = [
        item for item in source_reviews
        if str(item.get("license_grade") or "unknown") == "unknown"
    ]
    high_security_reviews = [
        item for item in source_reviews
        if str(item.get("security_grade") or "unknown") == "high"
    ]
    linked_tasks = [
        task for task in tasks
        if task.get("provided_links")
    ]
    hygiene = public_hygiene_report()

    localhost_policy = validate_external_url("http://127.0.0.1:1/private")
    file_policy = validate_external_url("file:///example/secret.txt")
    warnings = []
    if trusted_risky_evidence:
        warnings.append("trusted_evidence_has_risk_flags")
    if high_security_reviews:
        warnings.append("high_security_source_reviews_present")
    if unknown_license_reviews:
        warnings.append("source_reviews_need_license_followup")
    if localhost_policy.ok or file_policy.ok:
        warnings.append("external_url_policy_not_fail_closed")
    if hygiene.get("status") != "clean":
        warnings.append("public_hygiene_attention")

    return {
        "status": "attention_needed" if warnings else "clean",
        "warnings": warnings,
        "atlas_status": atlas_status(),
        "evidence": {
            "total": len(evidence),
            "risk_flag_counts": _risk_counts(evidence),
            "trusted_with_risk_flags": [
                {"id": item.get("id"), "trust_tier": item.get("trust_tier"), "risk_flags": item.get("risk_flags")}
                for item in trusted_risky_evidence
            ],
        },
        "source_reviews": {
            "total": len(source_reviews),
            "unknown_license_count": len(unknown_license_reviews),
            "high_security_count": len(high_security_reviews),
            "decisions": sorted({str(item.get("decision") or "unknown") for item in source_reviews}),
        },
        "task_queue": {
            "status": queue_status(),
            "tasks_with_links": len(linked_tasks),
            "max_links_per_task": max((len(task.get("provided_links") or []) for task in linked_tasks), default=0),
            "security_gate": "task intake and worker execution both call atlas.security.task_gate.check_research_task",
        },
        "scheduler": scheduler_status(),
        "cost": cost_status(),
        "scanners": scan_state(),
        "public_hygiene": {
            "status": hygiene.get("status"),
            "findings_count": hygiene.get("findings_count"),
            "tracked_runtime_file_count": hygiene.get("tracked_runtime_file_count"),
            "findings_by_category": hygiene.get("findings_by_category") or {},
        },
        "mcp_surface": {
            "allowed_tools": sorted(MCP_ALLOWED_TOOLS),
            "forbidden_tools": sorted(MCP_FORBIDDEN_TOOLS),
            "write_tools_exposed": [],
            "policy": "read-only/status/context plus governed task intake; no promotion, review marking, local ingest, code execution, install, or project mutation",
        },
        "url_policy": {
            "localhost_blocked": not localhost_policy.ok,
            "file_url_blocked": not file_policy.ok,
            "localhost_flags": localhost_policy.risk_flags,
            "file_flags": file_policy.risk_flags,
        },
        "security_patterns_reused": [
            "fail-closed allowlist thinking from prior agent-runtime work",
            "path-boundary defense from prior workspace-safety work",
            "no ambient tool discovery without explicit allowlisting",
            "trust-tier and quarantine posture for unverified sources",
            "dependency audit posture before source reuse or promotion",
        ],
    }
