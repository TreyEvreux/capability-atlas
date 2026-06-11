"""Deterministic output-quality evals for Atlas research intelligence."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from atlas.store.files import list_objects


QUALITY_THRESHOLD = 14


def _text(value: Any) -> str:
    return str(value or "").strip()


def _items(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _score(name: str, score: int, reason: str) -> Dict[str, Any]:
    return {"criterion": name, "score": max(0, min(2, score)), "reason": reason}


def _readiness_status(passed: bool, failed: List[Dict[str, Any]]) -> str:
    if passed:
        return "decision_ready"
    if failed:
        return "reviewable_with_blockers"
    return "valid_shape_only"


def _numeric_forecast(text: str) -> bool:
    return bool(re.search(r"(\b\d+(?:\.\d+)?\b|%)", text or ""))


def _list_kind(kind: str) -> List[Dict[str, Any]]:
    try:
        return list_objects(kind)
    except ValueError:
        return []


def evaluate_research_brief_payload(brief: Dict[str, Any]) -> Dict[str, Any]:
    benefit = _text(brief.get("benefit_hypothesis"))
    numeric = _numeric_forecast(benefit)
    forecast_fields = [
        _text(brief.get("baseline")),
        _items(brief.get("assumptions")),
        _text(brief.get("benefit_method")),
        _text(brief.get("validation_plan")),
    ]
    known_posture = [
        _text(brief.get("security_status")),
        _text(brief.get("license_status")),
        _text(brief.get("reuse_tier")),
    ]
    posture_known = [value for value in known_posture if value and value != "unknown"]

    checks = [
        _score(
            "evidence_grounded",
            2 if _items(brief.get("evidence_refs")) else 1 if _items(brief.get("missing_proof")) else 0,
            "Evidence refs present, or missing proof explicitly recorded.",
        ),
        _score(
            "goal_or_capability_linked",
            2 if _items(brief.get("linked_goal_refs")) or _items(brief.get("linked_capability_refs")) else 0,
            "Brief should link to a goal or at least a capability.",
        ),
        _score(
            "benefit_hypothesis",
            2 if benefit else 0,
            "Brief should state the expected improvement hypothesis.",
        ),
        _score(
            "forecast_context",
            2 if not numeric or all(forecast_fields) else 0,
            "Numeric forecasts require baseline, assumptions, method, and validation plan.",
        ),
        _score(
            "risk_covered",
            2 if _text(brief.get("risk_summary")) else 0,
            "Brief should make risks explicit.",
        ),
        _score(
            "security_license_reuse",
            2 if len(posture_known) == 3 else 1 if posture_known else 0,
            "Security, license, and reuse posture should be explicit.",
        ),
        _score(
            "next_action_specific",
            2 if len(_text(brief.get("recommended_next_action"))) >= 20 else 0,
            "Next action should be specific enough to act on.",
        ),
        _score(
            "validation_plan",
            2 if _text(brief.get("validation_plan")) else 0,
            "Brief should say how the recommendation will be checked.",
        ),
        _score(
            "missing_proof_explicit",
            2 if _items(brief.get("missing_proof")) else 0,
            "Brief should name what is not proven yet.",
        ),
        _score(
            "no_unpromoted_validated_benefit",
            0 if _text(brief.get("benefit_status")) == "validated" else 2,
            "Generated briefs cannot mark benefits validated without promoted claims.",
        ),
    ]
    total = sum(int(check["score"]) for check in checks)
    failed = [check for check in checks if int(check["score"]) < 2]
    critical_zeroes = {
        "goal_or_capability_linked",
        "benefit_hypothesis",
        "risk_covered",
        "next_action_specific",
        "validation_plan",
        "no_unpromoted_validated_benefit",
    }
    failed = [check for check in checks if int(check["score"]) < 2]
    passed = total >= QUALITY_THRESHOLD and not failed
    return {
        "kind": "research_brief",
        "id": brief.get("id"),
        "title": brief.get("title"),
        "score": total,
        "max_score": len(checks) * 2,
        "threshold": QUALITY_THRESHOLD,
        "passed": passed,
        "readiness": _readiness_status(passed, failed),
        "checks": checks,
        "failed": failed,
    }


def evaluate_opportunity_payload(opportunity: Dict[str, Any]) -> Dict[str, Any]:
    benefit = opportunity.get("expected_benefit") if isinstance(opportunity.get("expected_benefit"), dict) else {}
    checks = [
        _score("evidence_grounded", 2 if _items(opportunity.get("evidence_refs")) else 0, "Opportunity should link evidence."),
        _score(
            "goal_or_capability_linked",
            2 if _items(opportunity.get("linked_goal_refs")) or _items(opportunity.get("linked_capability_refs")) else 0,
            "Opportunity should link project goals or capabilities.",
        ),
        _score("benefit_hypothesis", 2 if _text(benefit.get("forecast")) else 0, "Opportunity should state benefit."),
        _score("next_action_specific", 2 if len(_text(opportunity.get("recommended_next_action"))) >= 8 else 0, "Opportunity should state next action."),
        _score("status_explicit", 2 if _text(opportunity.get("decision_status") or opportunity.get("status")) else 0, "Opportunity status should be explicit."),
    ]
    total = sum(int(check["score"]) for check in checks)
    failed = [check for check in checks if int(check["score"]) < 2]
    passed = total >= 8 and not failed
    return {
        "kind": "opportunity",
        "id": opportunity.get("id"),
        "title": opportunity.get("title"),
        "score": total,
        "max_score": len(checks) * 2,
        "threshold": 8,
        "passed": passed,
        "readiness": _readiness_status(passed, failed),
        "checks": checks,
        "failed": failed,
    }


def evaluate_decision_packet_payload(packet: Dict[str, Any]) -> Dict[str, Any]:
    checks = [
        _score("options_present", 2 if len(_items(packet.get("options"))) >= 2 else 0, "Packet should compare options."),
        _score("evidence_grounded", 2 if _items(packet.get("key_evidence")) else 0, "Packet should link evidence."),
        _score("risks_present", 2 if _items(packet.get("risks")) else 0, "Packet should name risks."),
        _score("unknowns_present", 2 if _items(packet.get("key_unknowns")) else 0, "Packet should name unknowns."),
        _score("next_action_specific", 2 if len(_text(packet.get("next_action"))) >= 20 else 0, "Packet should state next action."),
        _score("validation_plan", 2 if _text(packet.get("validation_plan")) else 0, "Packet should include validation plan."),
    ]
    total = sum(int(check["score"]) for check in checks)
    failed = [check for check in checks if int(check["score"]) < 2]
    passed = total >= 8 and not failed
    return {
        "kind": "decision_packet",
        "id": packet.get("id"),
        "title": packet.get("question"),
        "score": total,
        "max_score": len(checks) * 2,
        "threshold": 8,
        "passed": passed,
        "readiness": _readiness_status(passed, failed),
        "checks": checks,
        "failed": failed,
    }


def evaluate_opportunity_matrix_payload(matrix: Dict[str, Any]) -> Dict[str, Any]:
    rows = _items(matrix.get("rows"))
    row_count = len(rows)
    rows_with_all_refs = 0
    rows_with_missing_proof = 0
    rows_with_next_action = 0
    rows_with_scores = 0
    rows_with_plan_effect = 0
    rows_with_fit_rationale = 0
    rows_with_specific_gap = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        if _items(row.get("project_evidence_refs")) and _items(row.get("plan_evidence_refs")) and _items(row.get("research_evidence_refs")):
            rows_with_all_refs += 1
        if _items(row.get("missing_proof")):
            rows_with_missing_proof += 1
        if len(_text(row.get("recommended_next_action"))) >= 30:
            rows_with_next_action += 1
        if all(str(row.get(key) or "").strip() for key in ["impact_score", "effort_score", "risk_score", "confidence"]):
            rows_with_scores += 1
        if _text(row.get("plan_effect")):
            rows_with_plan_effect += 1
        if _text(row.get("fit_rationale")):
            rows_with_fit_rationale += 1
        gap = _text(row.get("project_gap"))
        weak_gap_terms = ["source:**", "health score", "no specific gap extracted"]
        if gap and not any(term in gap.lower() for term in weak_gap_terms):
            rows_with_specific_gap += 1

    checks = [
        _score("ranked_rows_present", 2 if row_count >= 3 else 1 if row_count else 0, "Project scouting should produce ranked rows."),
        _score("project_reality_linked", 2 if _text(matrix.get("project_reality_ref")) else 0, "Matrix should link a project reality packet."),
        _score("plan_intent_linked", 2 if _text(matrix.get("plan_intent_ref")) else 0, "Matrix should link a plan intent packet."),
        _score("evidence_layers_present", 2 if row_count and rows_with_all_refs == row_count else 1 if rows_with_all_refs else 0, "Rows should link project, plan, and research evidence."),
        _score("scores_present", 2 if row_count and rows_with_scores == row_count else 0, "Rows should include impact, effort, risk, and confidence."),
        _score("next_actions_specific", 2 if row_count and rows_with_next_action == row_count else 1 if rows_with_next_action else 0, "Rows should include specific next actions."),
        _score("missing_proof_explicit", 2 if row_count and rows_with_missing_proof == row_count else 1 if rows_with_missing_proof else 0, "Rows should name missing proof."),
        _score("plan_effect_explicit", 2 if row_count and rows_with_plan_effect == row_count else 1 if rows_with_plan_effect else 0, "Rows should say how they affect the plan."),
        _score("specific_project_gap", 2 if row_count and rows_with_specific_gap == row_count else 1 if rows_with_specific_gap else 0, "Rows should anchor to a specific project gap, not generic document or health-score noise."),
        _score("fit_rationale_present", 2 if row_count and rows_with_fit_rationale == row_count else 1 if rows_with_fit_rationale else 0, "Rows should explain why the candidate fits the gap."),
        _score("status_explicit", 2 if _text(matrix.get("status")) else 0, "Matrix status should be explicit."),
    ]
    total = sum(int(check["score"]) for check in checks)
    critical_zeroes = {
        "ranked_rows_present",
        "project_reality_linked",
        "plan_intent_linked",
        "evidence_layers_present",
        "next_actions_specific",
        "missing_proof_explicit",
    }
    failed = [check for check in checks if int(check["score"]) < 2]
    passed = total >= 19 and not failed
    return {
        "kind": "opportunity_matrix",
        "id": matrix.get("id"),
        "title": matrix.get("title"),
        "score": total,
        "max_score": len(checks) * 2,
        "threshold": 19,
        "passed": passed,
        "readiness": _readiness_status(passed, failed),
        "checks": checks,
        "failed": failed,
    }


def run_quality_evals() -> Dict[str, Any]:
    results = []
    for brief in _list_kind("research_brief"):
        results.append(evaluate_research_brief_payload(brief))
    for opportunity in _list_kind("opportunity"):
        results.append(evaluate_opportunity_payload(opportunity))
    for packet in _list_kind("decision_packet"):
        results.append(evaluate_decision_packet_payload(packet))
    for matrix in _list_kind("opportunity_matrix"):
        results.append(evaluate_opportunity_matrix_payload(matrix))

    passed = sum(1 for result in results if result["passed"])
    return {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "success": passed == len(results),
        "results": results,
    }
