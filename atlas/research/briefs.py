"""Research brief v2 construction helpers."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.schemas.core import ResearchBriefV2


def _unique(values: List[str]) -> List[str]:
    seen = set()
    out = []
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def _status_from_flags(flags: List[str]) -> str:
    if not flags:
        return "no_known_flags"
    if any("prompt_injection" in flag or "private_or_local" in flag for flag in flags):
        return "needs_security_review"
    return "flags_present"


def _candidate_intelligence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    candidates = [
        record.get("source_candidate") or {}
        for record in records
        if record.get("source_candidate")
    ]
    if not candidates:
        return {}
    candidates.sort(
        key=lambda item: int((item.get("intelligence") or {}).get("score") or 0),
        reverse=True,
    )
    return candidates[0].get("intelligence") or {}


def _source_label(record: Dict[str, Any]) -> str:
    source_ref = str(record.get("source_ref") or record.get("id") or "source").strip()
    normalized = source_ref.replace("\\", "/").rstrip("/")
    return normalized.rsplit("/", 1)[-1] or normalized


def _wants_gap_review(task: Dict[str, Any]) -> bool:
    topic = str(task.get("topic") or "").lower()
    return any(term in topic for term in ("gap", "proof", "verify", "verification", "source"))


def _proof_check_actions(records: List[Dict[str, Any]]) -> List[str]:
    actions: List[str] = []
    for record in records:
        label = _source_label(record)
        haystack = f"{label} {record.get('summary') or ''}".lower()
        label_text = label.lower()
        flags = [str(flag) for flag in record.get("risk_flags") or []]
        if flags:
            actions.append(f"{label}: review as untrusted input before using claims because risk flags are present: {', '.join(flags)}.")
        if "source" in haystack or "triage" in haystack:
            actions.append(f"{label}: verify each cited source/link, then promote only the claims with confirmed source, date, and quote/page context.")
        if "data" in haystack or "verification" in haystack:
            actions.append(f"{label}: close unresolved data rows by recording source URL, publication date, metric definition, and whether the figure is current.")
        if "research" in haystack or "dossier" in haystack:
            actions.append(f"{label}: split strong citations from speculative material and assign a confidence level to each major support claim.")
        if ("argument" in haystack or "outline" in haystack) and not ("data" in label_text or "verification" in label_text):
            actions.append(f"{label}: map every major thesis step to at least one promoted evidence record or mark the step as an argument gap.")
    if records and not actions:
        actions.append("Review each captured source and promote only claims with clear provenance, date, and fit to the active project.")
    return _unique(actions)[:8]


def build_research_brief_v2(
    *,
    brief_id: str,
    task: Dict[str, Any],
    evidence_records: List[Dict[str, Any]],
    source_reviews: List[Dict[str, Any]],
    fit_brief: Dict[str, Any],
    related_search_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    evidence_refs = _unique([str(record.get("id") or "") for record in evidence_records])
    source_refs = _unique(
        [str(record.get("source_ref") or "") for record in evidence_records]
        + [str(link or "") for link in task.get("provided_links") or []]
    )
    source_review_refs = _unique([str(review.get("id") or "") for review in source_reviews])
    capability_refs = _unique(
        [str(ref or "") for ref in fit_brief.get("linked_capability_refs") or []]
        +
        [
            str(result.get("id") or "")
            for result in related_search_results
            if result.get("kind") == "capability"
        ][:5]
    )
    risk_flags = _unique(
        [
            str(flag or "")
            for record in evidence_records
            for flag in (record.get("risk_flags") or [])
        ]
    )
    intelligence = _candidate_intelligence(evidence_records)
    intelligence_next_actions = [
        str(item)
        for item in (intelligence.get("next_actions") or [])
    ]
    intelligence_strengths = [
        str(item)
        for item in (intelligence.get("strengths") or [])
    ]
    license_status = "not_reviewed"
    for record in evidence_records:
        metadata = ((record.get("source_candidate") or {}).get("metadata") or {})
        license_value = str(metadata.get("license") or "").strip().lower()
        if license_value and license_value != "unknown":
            license_status = "known"
            break
    missing_proof = []
    if not evidence_refs:
        missing_proof.append("No external evidence was captured for this task.")
    if not source_reviews:
        missing_proof.append("No source-review record exists yet.")
    if not capability_refs:
        missing_proof.append("No matched Atlas capability has been confirmed.")
    proof_check_actions = _proof_check_actions(evidence_records) if _wants_gap_review(task) else []
    missing_proof.extend(proof_check_actions[:4])
    missing_proof.extend([
        "No benchmark or before/after outcome measurement exists yet.",
        "License and maintenance posture are not fully reviewed.",
    ])

    implementation_path = [
        "Review the generated evidence and source-review records.",
        "Decide whether the finding should be accepted, deepened, deferred, or rejected.",
        "Promote only specific evidence or claims after governed review.",
    ]
    if source_reviews:
        implementation_path.insert(1, "Complete copy/adapt/reference/reject review before reuse.")

    source_summaries = _unique(
        [
            str(record.get("summary") or (record.get("fetched") or {}).get("title") or "")
            for record in evidence_records
        ]
    )
    source_finding = (
        f"Captured source evidence for this task. Primary source signal: {source_summaries[0]}"
        if source_summaries
        else str(fit_brief.get("summary") or task.get("topic") or "Research finding needs review.")
    )
    if proof_check_actions:
        labels = ", ".join(_source_label(record) for record in evidence_records[:5])
        source_finding = (
            f"Top review targets: {labels}. "
            f"Initial proof gaps: {' '.join(proof_check_actions[:3])}"
        )
    if intelligence:
        source_finding = (
            f"{source_finding} Intelligence score: {intelligence.get('score')}/100 "
            f"({intelligence.get('confidence')} confidence)."
        )

    brief = ResearchBriefV2(
        id=brief_id,
        title=str(fit_brief.get("title") or f"Research task: {task.get('topic')}"),
        finding=source_finding,
        affected_project=str(task.get("project_ref") or "unknown"),
        linked_goal_refs=[],
        linked_capability_refs=capability_refs,
        source_refs=source_refs,
        evidence_refs=evidence_refs,
        source_review_refs=source_review_refs,
        benefit_hypothesis=str(
            fit_brief.get("improves")
            or "May improve a project or planning decision if review confirms fit."
        ),
        benefit_type="planning_quality",
        benefit_status="hypothesis",
        baseline="Current state before adoption or implementation has not been measured.",
        assumptions=[
            "Generated worker output is advisory until reviewed.",
            "Captured evidence accurately represents the provided source.",
            "No copied/adapted code is used before source-review approval.",
        ],
        benefit_method="Compare reviewed output against project goals and future implementation outcomes.",
        confidence=str(fit_brief.get("confidence") or "low"),
        evidence_quality="captured_source" if evidence_refs else "missing",
        security_status=_status_from_flags(risk_flags),
        license_status=license_status,
        reuse_tier=str((source_reviews[0] or {}).get("reuse_tier") if source_reviews else "reference_only"),
        risk_summary=(
            "; ".join(risk_flags)
            if risk_flags
            else "No known high-risk flags, but source remains unverified."
        ),
        implementation_path=implementation_path,
        recommended_next_action=(
            intelligence_next_actions[0]
            if intelligence_next_actions
            else proof_check_actions[0]
            if proof_check_actions
            else "Review this brief, its evidence, and source-review records before planning or reuse."
        ),
        validation_plan=(
            "If acted on, record the chosen action, promote only supported claims, and re-check the outcome after implementation."
        ),
        missing_proof=_unique(missing_proof),
        follow_up_tasks=_unique(intelligence_next_actions[1:] + proof_check_actions[1:] + [
            "Verify license, maintenance, and security posture before copy/adapt.",
            "Map this finding to a specific project goal if it remains relevant.",
            "Capture before/after evidence if a forecasted benefit is pursued.",
        ]),
        status="needs_review",
    )
    payload = brief.to_dict()
    if intelligence:
        payload["source_intelligence"] = {
            "score": intelligence.get("score"),
            "confidence": intelligence.get("confidence"),
            "strengths": intelligence_strengths,
            "weaknesses": intelligence.get("weaknesses") or [],
            "next_actions": intelligence_next_actions,
            "rule": intelligence.get("rule"),
        }
    return payload
