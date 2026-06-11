"""Security gate for research task intake and execution."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.security.url_policy import validate_external_url


MAX_TASK_TEXT_CHARS = 1000
MAX_PROVIDED_LINKS = 10


def _text_check(task: Dict[str, Any], field: str, findings: List[Dict[str, Any]], *, required: bool = False) -> None:
    value = str(task.get(field) or "").strip()
    if required and not value:
        findings.append({"field": field, "risk": "missing_required_field"})
    if len(value) > MAX_TASK_TEXT_CHARS:
        findings.append({"field": field, "risk": "text_field_too_long", "max_chars": MAX_TASK_TEXT_CHARS})


def check_research_task(task: Dict[str, Any]) -> Dict[str, Any]:
    """Return a fail-closed security assessment for a research task."""
    findings: List[Dict[str, Any]] = []
    _text_check(task, "topic", findings, required=True)
    _text_check(task, "requested_by", findings)
    _text_check(task, "project_ref", findings)
    _text_check(task, "desired_output", findings)
    _text_check(task, "stop_condition", findings)

    provided_links = [str(link).strip() for link in task.get("provided_links") or [] if str(link).strip()]
    if len(provided_links) > MAX_PROVIDED_LINKS:
        findings.append({
            "field": "provided_links",
            "risk": "too_many_provided_links",
            "max_items": MAX_PROVIDED_LINKS,
            "actual_items": len(provided_links),
        })

    allowed_sources = {str(source) for source in task.get("allowed_sources") or []}
    if provided_links and "provided_links" not in allowed_sources:
        findings.append({
            "field": "allowed_sources",
            "risk": "provided_links_not_allowed",
            "note": "Tasks with provided links must explicitly allow provided_links.",
        })

    for link in provided_links:
        policy = validate_external_url(link)
        if not policy.ok:
            findings.append({
                "field": "provided_links",
                "risk": "blocked_url",
                "url": link[:250],
                "risk_flags": policy.risk_flags,
                "error": policy.error,
            })

    return {
        "ok": not findings,
        "findings": findings,
        "policy": {
            "max_text_chars": MAX_TASK_TEXT_CHARS,
            "max_provided_links": MAX_PROVIDED_LINKS,
            "url_fetch": "http/https external-only; blocks localhost, private IPs, embedded credentials, and unsafe redirects",
        },
    }
