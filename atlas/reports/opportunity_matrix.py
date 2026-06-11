"""Reports for V2 opportunity matrices."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from atlas.paths import repo_root
from atlas.store.files import list_objects


def opportunity_matrix_report() -> Dict[str, Any]:
    try:
        matrices = list_objects("opportunity_matrix")
    except ValueError:
        matrices = []
    return {
        "total": len(matrices),
        "matrices": [
            {
                "id": matrix.get("id"),
                "title": matrix.get("title"),
                "target_project": matrix.get("target_project"),
                "status": matrix.get("status"),
                "row_count": len(matrix.get("rows") or []),
                "top_candidate": (matrix.get("rows") or [{}])[0].get("candidate_name") if matrix.get("rows") else "",
            }
            for matrix in sorted(matrices, key=lambda item: str(item.get("id")))
        ],
    }


def _band(score: int, *, reverse: bool = False) -> str:
    try:
        value = int(score)
    except (TypeError, ValueError):
        return "unknown"
    if reverse:
        if value >= 8:
            return "High"
        if value >= 5:
            return "Med"
        return "Low"
    if value >= 8:
        return "High"
    if value >= 5:
        return "Med"
    return "Low"


def _items(items: List[Any], empty: str) -> List[str]:
    cleaned = [str(item or "").strip() for item in items if str(item or "").strip()]
    if not cleaned:
        return [f"- {empty}"]
    return [f"- {item}" for item in cleaned]


def _bucket_rows(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    buckets: Dict[str, List[Dict[str, Any]]] = {
        "Do First": [],
        "Prototype Next": [],
        "Research Only": [],
        "Avoid For Now": [],
    }
    for row in rows:
        effect = str(row.get("plan_effect") or "").lower()
        risk = int(row.get("risk_score") or 0)
        confidence = float(row.get("confidence") or 0.0)
        gap_confidence = str(row.get("gap_confidence") or "").lower()
        if effect == "warns_against_current_plan" or gap_confidence == "weak":
            buckets["Avoid For Now"].append(row)
        elif effect == "needs_more_research" or risk >= 8 or confidence < 0.6:
            buckets["Research Only"].append(row)
        elif effect in {"adds_required_gate", "supports_existing_plan"} and confidence >= 0.75:
            buckets["Do First"].append(row)
        else:
            buckets["Prototype Next"].append(row)
    return buckets


def _short_action(row: Dict[str, Any]) -> str:
    effect = str(row.get("plan_effect") or "")
    if effect == "adds_required_gate":
        return "Gate/prototype"
    if effect == "needs_more_research":
        return "Research first"
    if effect == "warns_against_current_plan":
        return "Avoid for now"
    if effect == "changes_plan_sequence":
        return "Sequence review"
    return "Prototype"


def render_opportunity_matrix_markdown(matrix: Dict[str, Any], *, include_agent_appendix: bool = False) -> str:
    rows = matrix.get("rows") or []
    title = str(matrix.get("title") or "Opportunity Matrix")
    buckets = _bucket_rows(rows)
    lines = [
        f"# {title}",
        "",
        f"Project: {matrix.get('target_project') or 'unknown'}",
        f"Status: {matrix.get('status') or 'needs_review'}",
        "",
        "## Human Bottom Line",
        "",
        str(matrix.get("summary") or "Atlas ranked candidate opportunities against project reality, plan intent, and research evidence."),
        "",
        "This report is advisory. Treat every row as review material until the missing proof is resolved.",
        "",
        "## Recommended Order",
        "",
    ]
    for bucket, bucket_rows in buckets.items():
        if not bucket_rows:
            continue
        lines.extend([f"### {bucket}", ""])
        for row in bucket_rows[:5]:
            rationale = row.get("fit_rationale") or row.get("recommended_next_action") or "No fit rationale recorded."
            lines.append(f"- **{row.get('candidate_name')}**: {_short_action(row)}. {rationale}")
        lines.append("")

    lines.extend([
        "## Ranked Opportunities",
        "",
        "| Rank | Candidate | Improves | Impact | Effort | Risk | Reuse | Confidence | Action |",
        "|---:|---|---|---|---|---|---|---:|---|",
    ])
    for row in rows:
        lines.append(
            "| {rank} | {candidate} | {improves} | {impact} | {effort} | {risk} | {reuse} | {confidence:.2f} | {next} |".format(
                rank=row.get("rank"),
                candidate=str(row.get("candidate_name") or "").replace("|", "/"),
                improves=str(row.get("improves") or "").replace("|", "/"),
                impact=_band(row.get("impact_score")),
                effort=_band(row.get("effort_score"), reverse=True),
                risk=_band(row.get("risk_score"), reverse=True),
                reuse=str(row.get("reuse_tier") or "unknown").replace("|", "/"),
                confidence=float(row.get("confidence") or 0.0),
                next=_short_action(row),
            )
        )

    lines.extend(["", "## Decision Notes", ""])
    for row in rows:
        lines.extend([
            f"### {row.get('rank')}. {row.get('candidate_name')}",
            "",
            f"- Plain-English fit: {row.get('fit_rationale') or 'No fit rationale recorded.'}",
            f"- Capability area links: {', '.join(row.get('capability_area_refs') or []) or 'none'}",
            f"- Project gap: {row.get('project_gap') or 'unknown'}",
            f"- Gap confidence: {row.get('gap_confidence') or 'unknown'}",
            f"- Plan effect: {row.get('plan_effect') or 'unknown'}",
            f"- Security: {row.get('security_notes') or 'unknown'}",
            f"- License: {row.get('license_notes') or 'unknown'}",
            f"- Next action: {row.get('recommended_next_action') or 'unknown'}",
            f"- Validation: {row.get('validation_plan') or 'unknown'}",
            "",
            "Missing proof:",
            "",
            *_items(row.get("missing_proof") or [], "No missing proof recorded."),
            "",
        ])

    if matrix.get("rejected_candidates"):
        lines.extend(["## Rejected Or Deferred Candidates", ""])
        for item in matrix.get("rejected_candidates") or []:
            lines.append(f"- {item.get('candidate_name')}: {item.get('reason')}")
        lines.append("")

    if include_agent_appendix:
        lines.extend(["## Agent Appendix", ""])
        lines.append(f"- Project reality packet: `{matrix.get('project_reality_ref')}`")
        lines.append(f"- Plan intent packet: `{matrix.get('plan_intent_ref')}`")
        lines.append("")
        for row in rows:
            lines.append(f"- `{row.get('candidate_ref')}` -> capability areas {row.get('capability_area_refs') or []}; project refs {row.get('project_evidence_refs') or []}; plan refs {row.get('plan_evidence_refs') or []}; research refs {row.get('research_evidence_refs') or []}")
        lines.append("")

    if matrix.get("assumptions"):
        lines.extend(["## Assumptions", ""])
        lines.extend(_items(matrix.get("assumptions") or [], "No assumptions recorded."))
        lines.append("")
    return "\n".join(lines)


def write_opportunity_matrix_markdown(matrix: Dict[str, Any], *, include_agent_appendix: bool = False) -> str:
    reports_dir = repo_root() / "generated" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    matrix_id = re.sub(r"[^a-zA-Z0-9_.-]+", "-", str(matrix.get("id") or "opportunity-matrix")).strip("-")
    path = reports_dir / f"{matrix_id}.md"
    path.write_text(render_opportunity_matrix_markdown(matrix, include_agent_appendix=include_agent_appendix), encoding="utf-8")
    return str(path)
