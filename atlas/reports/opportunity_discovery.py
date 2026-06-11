"""Deterministic opportunity discovery over saved Atlas objects."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List

from atlas.capabilities.registry import stale_capability_rankings
from atlas.schemas.core import now_utc
from atlas.store.files import list_objects


def _safe_list(kind: str) -> List[Dict[str, Any]]:
    try:
        return list_objects(kind)
    except ValueError:
        return []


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


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:10]


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60] or "item"


def _priority_value(priority: str) -> int:
    return {"P0": 0, "P1": 1, "P2": 2, "P3": 3}.get(priority, 9)


def _discovery(
    *,
    kind: str,
    priority: str,
    title: str,
    why: str,
    next_action: str,
    evidence_refs: List[str] | None = None,
    project_ref: str = "",
    confidence: str = "reviewable",
    metadata: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    basis = "|".join([kind, priority, title, project_ref, _flatten(evidence_refs or [])])
    return {
        "id": f"discovery-{_slug(kind)}-{_digest(basis)}",
        "type": kind,
        "priority": priority,
        "title": title,
        "why": why,
        "next_action": next_action,
        "project_ref": project_ref,
        "confidence": confidence,
        "evidence_refs": evidence_refs or [],
        "metadata": metadata or {},
        "status": "needs_review",
    }


def _latest_rankings_by_area(rankings: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    latest: Dict[str, Dict[str, Any]] = {}
    for ranking in sorted(rankings, key=lambda item: str(item.get("generated_at") or item.get("id") or "")):
        latest[str(ranking.get("capability_area_ref") or "")] = ranking
    return latest


def _registry_gap_discoveries() -> List[Dict[str, Any]]:
    areas = _safe_list("capability_area")
    rankings = _safe_list("capability_ranking")
    latest_by_area = _latest_rankings_by_area(rankings)
    discoveries = []
    for area in sorted(areas, key=lambda item: str(item.get("name") or item.get("id"))):
        area_id = str(area.get("id") or "")
        latest = latest_by_area.get(area_id)
        if not latest:
            discoveries.append(_discovery(
                kind="registry_gap",
                priority="P2",
                title=f"Create first ranking for {area.get('name') or area_id}",
                why="This capability area exists, but Atlas has no ranked options for it yet.",
                next_action=f"Gather reviewed source candidates, then run `atlas registry rank {area_id} --save --markdown`.",
                evidence_refs=[area_id],
                confidence="high",
                metadata={"capability_area_ref": area_id},
            ))
            continue
        candidates = latest.get("ranked_candidates") or []
        if not candidates:
            discoveries.append(_discovery(
                kind="registry_gap",
                priority="P2",
                title=f"Fill empty ranking for {area.get('name') or area_id}",
                why="Atlas has a ranking object for this capability area, but it contains no usable candidates.",
                next_action=f"Add or refresh source candidates for `{area_id}`, then rebuild the ranking.",
                evidence_refs=[area_id, str(latest.get("id") or "")],
                confidence="high",
                metadata={"capability_area_ref": area_id, "ranking_ref": latest.get("id")},
            ))
    return discoveries


def _stale_ranking_discoveries() -> List[Dict[str, Any]]:
    discoveries = []
    for item in stale_capability_rankings():
        area_name = item.get("capability_area_name") or item.get("capability_area_ref") or "capability area"
        discoveries.append(_discovery(
            kind="stale_ranking",
            priority="P1" if int(item.get("days_overdue") or 0) >= 14 else "P2",
            title=f"Refresh stale ranking for {area_name}",
            why=str(item.get("stale_reason") or "This ranking is past its freshness window."),
            next_action="Run `atlas schedule stale-rankings --limit 1`, then run a bounded worker cycle and review the result.",
            evidence_refs=[str(item.get("ranking_id") or ""), str(item.get("capability_area_ref") or "")],
            confidence="high",
            metadata=item,
        ))
    return discoveries


def _matrix_discoveries(project_ref: str = "") -> List[Dict[str, Any]]:
    discoveries = []
    matrices = _safe_list("opportunity_matrix")
    for matrix in matrices:
        target_project = str(matrix.get("target_project") or "")
        if project_ref and target_project.lower() != project_ref.lower():
            continue
        for row in matrix.get("rows") or []:
            impact = int(row.get("impact_score") or 0)
            risk = int(row.get("risk_score") or 0)
            confidence = float(row.get("confidence") or 0.0)
            if impact < 7 and confidence < 0.65:
                continue
            candidate = row.get("candidate_name") or row.get("candidate_ref") or "candidate"
            plan_effect = str(row.get("plan_effect") or "needs_review")
            priority = "P1" if impact >= 8 and risk <= 6 else "P2"
            discoveries.append(_discovery(
                kind="project_candidate_match",
                priority=priority,
                title=f"Review {candidate} for {target_project}",
                why=str(row.get("fit_rationale") or row.get("improves") or "High-fit project candidate found."),
                next_action=str(row.get("recommended_next_action") or "Review proof, security, and license gaps before adoption."),
                project_ref=target_project,
                evidence_refs=[
                    str(matrix.get("id") or ""),
                    str(row.get("candidate_ref") or ""),
                    *[str(item) for item in (row.get("capability_area_refs") or [])],
                ],
                confidence="medium" if confidence >= 0.65 else "reviewable",
                metadata={
                    "impact_score": impact,
                    "effort_score": row.get("effort_score"),
                    "risk_score": risk,
                    "plan_effect": plan_effect,
                    "reuse_tier": row.get("reuse_tier"),
                    "missing_proof": row.get("missing_proof") or [],
                },
            ))
    return discoveries


def _goal_assembly_task_discoveries(project_ref: str = "") -> List[Dict[str, Any]]:
    discoveries = []
    for assembly in _safe_list("goal_assembly"):
        target_project = str(assembly.get("target_project") or "")
        if project_ref and target_project.lower() != project_ref.lower():
            continue
        target_capability = assembly.get("target_capability") or "target capability"
        tasks = assembly.get("suggested_research_tasks") or []
        if tasks:
            for task in tasks:
                priority = "P1" if str(task.get("priority") or "").lower() in {"urgent", "stale_recheck"} else "P2"
                discoveries.append(_discovery(
                    kind="suggested_research_task",
                    priority=priority,
                    title=f"Research next step for {target_capability}",
                    why=f"Goal assembly `{assembly.get('id')}` identified a follow-up needed before confident adoption.",
                    next_action=str(task.get("topic") or "Queue or complete the suggested research task."),
                    project_ref=target_project,
                    evidence_refs=[str(assembly.get("id") or "")],
                    confidence="medium",
                    metadata={"task": task, "target_capability": target_capability},
                ))
        missing = [str(item) for item in (assembly.get("missing_pieces") or []) if str(item).strip()]
        if missing:
            discoveries.append(_discovery(
                kind="assembly_proof_gap",
                priority="P2",
                title=f"Resolve proof gaps for {target_capability}",
                why=f"Goal assembly `{assembly.get('id')}` still has {len(missing)} missing piece(s).",
                next_action=missing[0],
                project_ref=target_project,
                evidence_refs=[str(assembly.get("id") or "")],
                confidence="high",
                metadata={"missing_piece_count": len(missing), "sample_missing_pieces": missing[:5]},
            ))
    return discoveries


def _candidate_overlap_discoveries(project_ref: str = "") -> List[Dict[str, Any]]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for evidence in _safe_list("evidence"):
        if project_ref and str(evidence.get("project_ref") or "").lower() != project_ref.lower():
            continue
        candidate = evidence.get("source_candidate") or {}
        if not candidate:
            continue
        source_ref = str(candidate.get("source_ref") or "").strip().lower()
        title = str(candidate.get("title") or evidence.get("summary") or "").strip().lower()
        if not source_ref and not title:
            continue
        key = source_ref or re.sub(r"[^a-z0-9]+", " ", title).strip()
        groups.setdefault(key, []).append({"evidence": evidence, "candidate": candidate})

    discoveries = []
    for key, records in sorted(groups.items()):
        if len(records) < 2:
            continue
        title = records[0]["candidate"].get("title") or records[0]["evidence"].get("summary") or key
        projects = sorted({str(record["evidence"].get("project_ref") or "") for record in records if record["evidence"].get("project_ref")})
        discoveries.append(_discovery(
            kind="candidate_overlap",
            priority="P3",
            title=f"Consolidate repeated source candidate: {title}",
            why=(
                f"Atlas has {len(records)} saved evidence records that appear to point to the same source. "
                "Consolidating them can reduce duplicate review and preserve the best proof."
            ),
            next_action="Review the duplicate records, keep the strongest evidence, and link or supersede weaker duplicates.",
            project_ref=", ".join(projects),
            evidence_refs=[str(record["evidence"].get("id") or "") for record in records],
            confidence="medium",
            metadata={"overlap_key": key, "record_count": len(records)},
        ))
    return discoveries


def opportunity_discovery_report(*, project_ref: str = "", limit: int = 25) -> Dict[str, Any]:
    """Return a bounded next-opportunities report from existing Atlas data only."""
    discoveries = []
    discoveries.extend(_stale_ranking_discoveries())
    discoveries.extend(_registry_gap_discoveries())
    discoveries.extend(_matrix_discoveries(project_ref=project_ref))
    discoveries.extend(_goal_assembly_task_discoveries(project_ref=project_ref))
    discoveries.extend(_candidate_overlap_discoveries(project_ref=project_ref))
    discoveries.sort(key=lambda item: (
        _priority_value(str(item.get("priority") or "")),
        str(item.get("type") or ""),
        str(item.get("title") or ""),
    ))
    discoveries = discoveries[:limit]
    by_type: Dict[str, int] = {}
    by_priority: Dict[str, int] = {}
    for item in discoveries:
        by_type[str(item.get("type") or "unknown")] = by_type.get(str(item.get("type") or "unknown"), 0) + 1
        by_priority[str(item.get("priority") or "unknown")] = by_priority.get(str(item.get("priority") or "unknown"), 0) + 1
    return {
        "generated_at": now_utc(),
        "project_ref": project_ref,
        "status": "opportunities_found" if discoveries else "quiet",
        "total": len(discoveries),
        "discovery_types": dict(sorted(by_type.items())),
        "priority_counts": dict(sorted(by_priority.items())),
        "discoveries": discoveries,
        "rule": (
            "Opportunity discovery is deterministic and advisory. It only reads saved Atlas objects; "
            "it does not browse, clone, install, execute code, load models, mutate projects, or promote claims."
        ),
    }


def render_opportunity_discovery_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Atlas Opportunity Discovery",
        "",
        f"Status: `{report.get('status')}`",
        f"Generated: `{report.get('generated_at')}`",
    ]
    if report.get("project_ref"):
        lines.append(f"Project: `{report.get('project_ref')}`")
    lines.extend([
        "",
        "## Bottom Line",
        "",
    ])
    total = int(report.get("total") or 0)
    if not total:
        lines.append("No immediate opportunities were surfaced from saved Atlas data.")
    else:
        types = ", ".join(f"{key}: {value}" for key, value in (report.get("discovery_types") or {}).items()) or "none"
        priorities = ", ".join(f"{key}: {value}" for key, value in (report.get("priority_counts") or {}).items()) or "none"
        lines.append(f"Atlas surfaced {total} reviewable opportunity item(s). Types: {types}. Priorities: {priorities}.")
    lines.extend(["", "## Recommended Review Order", ""])
    if not report.get("discoveries"):
        lines.append("No review items.")
    for index, item in enumerate(report.get("discoveries") or [], start=1):
        lines.append(f"{index}. **{item.get('title')}**")
        lines.append(f"   Priority: `{item.get('priority')}`; type: `{item.get('type')}`; confidence: `{item.get('confidence')}`")
        if item.get("project_ref"):
            lines.append(f"   Project: {item.get('project_ref')}")
        lines.append(f"   Why: {item.get('why')}")
        lines.append(f"   Next: {item.get('next_action')}")
        refs = [str(ref) for ref in (item.get("evidence_refs") or []) if str(ref)]
        if refs:
            lines.append(f"   Evidence: `{', '.join(refs[:8])}`")
    lines.extend([
        "",
        "## Boundary",
        "",
        report.get("rule") or "Advisory report only.",
    ])
    return "\n".join(lines)
