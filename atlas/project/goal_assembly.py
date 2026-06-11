"""V4-lite goal assembly from project reality and capability rankings."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List

from atlas.capabilities.registry import latest_ranking_for_area, match_capability_areas
from atlas.errors import MissingPlanIntentError, MissingProjectRealityError
from atlas.schemas.core import GoalAssembly
from atlas.store.files import list_objects, read_object, write_object


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:12]


def _flatten(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        return " ".join(_flatten(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten(item) for item in value)
    return str(value)


def _unique(values: List[str]) -> List[str]:
    seen: set[str] = set()
    result: List[str] = []
    for value in values:
        item = str(value or "").strip()
        if not item:
            continue
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _latest_object(kind: str, project_ref: str) -> Dict[str, Any]:
    candidates = [
        item for item in list_objects(kind)
        if str(item.get("project_ref") or item.get("target_project") or "").lower() == project_ref.lower()
    ]
    if not candidates:
        if kind == "project_reality":
            raise MissingProjectRealityError(project_ref)
        if kind == "plan_intent":
            raise MissingPlanIntentError(project_ref)
        return {}
    candidates.sort(key=lambda item: str(item.get("created_at") or item.get("generated_at") or item.get("id") or ""), reverse=True)
    return candidates[0]


def _latest_matrix(project_ref: str) -> Dict[str, Any]:
    matrices = [
        item for item in list_objects("opportunity_matrix")
        if str(item.get("target_project") or "").lower() == project_ref.lower()
    ]
    matrices.sort(key=lambda item: str(item.get("created_at") or item.get("id") or ""), reverse=True)
    return matrices[0] if matrices else {}


def _existing_pieces(project: Dict[str, Any], target: str, area_matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    target_text = target.lower()
    keywords = {
        str(keyword).lower()
        for match in area_matches
        for keyword in ((match.get("area") or {}).get("keywords") or [])
    }
    pieces = []
    for item in project.get("capability_inventory") or []:
        text = _flatten(item).lower()
        score = 0
        if target_text and target_text in text:
            score += 10
        score += sum(3 for keyword in keywords if keyword and keyword in text)
        if score > 0:
            pieces.append({
                "name": item.get("name") or item.get("title") or item.get("path") or "project capability",
                "source": item.get("source") or item.get("file_path") or item.get("path") or "",
                "score": score,
                "summary": item.get("summary") or _flatten(item)[:240],
            })
    pieces.sort(key=lambda item: (-int(item["score"]), str(item["name"])))
    return pieces[:6]


def _ranking_candidates(area_refs: List[str]) -> List[Dict[str, Any]]:
    candidates = []
    for area_ref in area_refs:
        ranking = latest_ranking_for_area(area_ref)
        if not ranking:
            continue
        for row in ranking.get("ranked_candidates") or []:
            candidate = dict(row)
            candidate["capability_area_ref"] = area_ref
            candidate["capability_ranking_ref"] = ranking.get("id")
            candidates.append(candidate)
    candidates.sort(key=lambda item: (int(item.get("rank") or 99), -int(item.get("score") or 0), str(item.get("candidate_name"))))
    return candidates[:6]


def _matrix_candidates(matrix: Dict[str, Any], area_refs: List[str], target: str) -> List[Dict[str, Any]]:
    target_lower = target.lower()
    results = []
    for row in matrix.get("rows") or []:
        row_area_refs = {str(item) for item in row.get("capability_area_refs") or []}
        text = _flatten(row).lower()
        if not (row_area_refs & set(area_refs)) and target_lower not in text:
            continue
        results.append({
            "candidate_name": row.get("candidate_name"),
            "candidate_ref": row.get("candidate_ref"),
            "capability_area_refs": list(row_area_refs),
            "plan_effect": row.get("plan_effect"),
            "recommended_next_action": row.get("recommended_next_action"),
            "fit_rationale": row.get("fit_rationale"),
            "confidence": row.get("confidence"),
            "missing_proof": row.get("missing_proof") or [],
        })
    return results[:6]


def _matrix_candidate_order(matrix: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    effect_priority = {
        "supports_existing_plan": 0,
        "adds_required_gate": 1,
        "changes_plan_sequence": 2,
        "needs_more_research": 3,
        "warns_against_current_plan": 4,
    }
    order = {}
    for fallback_index, row in enumerate(matrix.get("rows") or [], start=1):
        name = str(row.get("candidate_name") or "").strip().lower()
        if not name:
            continue
        effect = str(row.get("plan_effect") or "")
        order[name] = {
            "effect_priority": effect_priority.get(effect, 5),
            "rank": int(row.get("rank") or fallback_index),
        }
    return order


def _sort_recommended_candidates(candidates: List[Dict[str, Any]], matrix: Dict[str, Any]) -> List[Dict[str, Any]]:
    matrix_order = _matrix_candidate_order(matrix)
    indexed = list(enumerate(candidates))

    def sort_key(item: Any) -> tuple[int, int, int]:
        original_index, candidate = item
        name = str(candidate.get("candidate_name") or "").strip().lower()
        matrix_match = matrix_order.get(name)
        if matrix_match:
            return (
                int(matrix_match.get("effect_priority") or 0),
                int(matrix_match.get("rank") or 99),
                original_index,
            )
        return (6, 99, original_index)

    return [candidate for _, candidate in sorted(indexed, key=sort_key)]


def build_goal_assembly(
    *,
    project_ref: str,
    target_capability: str,
    project_reality_id: str | None = None,
    plan_intent_id: str | None = None,
    opportunity_matrix_id: str | None = None,
) -> GoalAssembly:
    project = read_object("project_reality", project_reality_id) if project_reality_id else _latest_object("project_reality", project_ref)
    plan = read_object("plan_intent", plan_intent_id) if plan_intent_id else _latest_object("plan_intent", project_ref)
    matrix = read_object("opportunity_matrix", opportunity_matrix_id) if opportunity_matrix_id else _latest_matrix(project_ref)
    context_text = " ".join([
        target_capability,
        _flatten(plan.get("active_goals") or []),
        _flatten(plan.get("known_gaps") or []),
        _flatten(matrix.get("rows") or []),
    ])
    area_matches = match_capability_areas(context_text, limit=4)
    area_refs = _unique([str(item.get("id") or "") for item in area_matches])
    existing = _existing_pieces(project, target_capability, area_matches)
    ranking_candidates = _ranking_candidates(area_refs)
    matrix_candidates = _matrix_candidates(matrix, area_refs, target_capability) if matrix else []

    recommended_candidates = []
    for candidate in ranking_candidates:
        recommended_candidates.append({
            "source": "capability_ranking",
            "candidate_name": candidate.get("candidate_name"),
            "system_profile_ref": candidate.get("system_profile_ref"),
            "capability_area_ref": candidate.get("capability_area_ref"),
            "capability_ranking_ref": candidate.get("capability_ranking_ref"),
            "best_for": candidate.get("best_for") or [],
            "why": candidate.get("why"),
            "when_it_loses": candidate.get("when_it_loses"),
            "proof_level": candidate.get("proof_level"),
            "security_status": candidate.get("security_status"),
            "license_status": candidate.get("license_status"),
            "missing_proof": candidate.get("missing_proof") or [],
        })
    for candidate in matrix_candidates:
        key = str(candidate.get("candidate_name") or "").lower()
        if any(str(item.get("candidate_name") or "").lower() == key for item in recommended_candidates):
            continue
        candidate["source"] = "opportunity_matrix"
        recommended_candidates.append(candidate)
    recommended_candidates = _sort_recommended_candidates(recommended_candidates, matrix)

    missing_pieces = []
    if not area_refs:
        missing_pieces.append("No matching capability area exists yet; create or research one before confident assembly.")
    if area_refs and not ranking_candidates:
        missing_pieces.append("Matching capability area exists, but no current capability ranking is available.")
    if not existing:
        missing_pieces.append("No matching existing project capability was found in the latest project reality packet.")
    for candidate in recommended_candidates[:3]:
        for proof in candidate.get("missing_proof") or []:
            missing_pieces.append(str(proof))
    missing_pieces = _unique(missing_pieces)[:10]

    proof_gates = [
        "Confirm the latest Inspector project reality packet is current for the target project.",
        "Prototype only the smallest adapter path before adopting a ranked candidate.",
        "Record before/after evidence and promote only reviewed claims.",
    ]
    security_gates = [
        "Do not execute, install, or copy outside code until source review and security checks pass.",
        "Resolve license status and dependency audit for the exact adoption surface.",
    ]
    for candidate in recommended_candidates[:3]:
        if candidate.get("security_status") not in {"not_reviewed", "", None}:
            security_gates.append(f"Review security flags for {candidate.get('candidate_name')}: {candidate.get('security_status')}.")
        if candidate.get("license_status") in {"not_reviewed", "NOASSERTION", "unknown", "", None}:
            security_gates.append(f"Resolve license posture for {candidate.get('candidate_name')}.")
    security_gates = _unique(security_gates)

    top_name = recommended_candidates[0]["candidate_name"] if recommended_candidates else "no ranked candidate yet"
    assembly_steps = [
        f"Start from current {project_ref} reality packet `{project.get('id')}` and plan intent `{plan.get('id')}`.",
        f"Use capability area(s): {', '.join(area_refs) if area_refs else 'none yet'}; refresh or create rankings if missing.",
        f"Evaluate `{top_name}` as the first candidate path, while preserving lower-ranked/context options.",
        "Run a bounded prototype or review against one specific project gap.",
        "Update Atlas with the outcome: accepted, rejected, deferred, superseded, or needs deeper research.",
    ]
    suggested_tasks = []
    if area_refs and not ranking_candidates:
        suggested_tasks.append({
            "type": "capability_review",
            "priority": "stale_recheck",
            "topic": f"Refresh capability ranking for {', '.join(area_refs)} before assembling {target_capability}.",
        })
    if missing_pieces:
        suggested_tasks.append({
            "type": "source_review",
            "priority": "normal",
            "topic": f"Resolve proof/security/license gaps for {target_capability} in {project_ref}.",
        })

    confidence = "medium" if area_refs and recommended_candidates and existing else "reviewable_with_blockers"
    summary = (
        f"Assembly path for {target_capability} in {project_ref}: "
        f"{top_name} is the current first candidate from Atlas rankings, with "
        f"{len(missing_pieces)} missing proof/security items to resolve."
    )
    return GoalAssembly(
        id=f"assembly-{project_ref.lower().replace(' ', '-')}-{_digest(target_capability, project.get('id', ''), plan.get('id', ''))}",
        target_project=project_ref,
        target_capability=target_capability,
        capability_area_refs=area_refs,
        project_reality_ref=str(project.get("id") or ""),
        plan_intent_ref=str(plan.get("id") or ""),
        opportunity_matrix_refs=[str(matrix.get("id"))] if matrix else [],
        existing_project_pieces=existing,
        recommended_candidates=recommended_candidates[:8],
        missing_pieces=missing_pieces,
        assembly_steps=assembly_steps,
        proof_gates=proof_gates,
        security_gates=security_gates,
        suggested_research_tasks=suggested_tasks,
        confidence=confidence,
        summary=summary,
    )


def save_goal_assembly(assembly: GoalAssembly) -> Dict[str, Any]:
    payload = assembly.to_dict()
    path = write_object("goal_assembly", assembly.id, payload)
    return {"id": assembly.id, "path": str(path), "assembly": payload}
