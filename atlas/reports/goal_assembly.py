"""Human reports for goal assembly artifacts."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from atlas.paths import repo_root
from atlas.store.files import list_objects


def goal_assembly_report() -> Dict[str, Any]:
    try:
        assemblies = list_objects("goal_assembly")
    except ValueError:
        assemblies = []
    return {
        "total": len(assemblies),
        "assemblies": [
            {
                "id": item.get("id"),
                "target_project": item.get("target_project"),
                "target_capability": item.get("target_capability"),
                "confidence": item.get("confidence"),
                "candidate_count": len(item.get("recommended_candidates") or []),
                "missing_piece_count": len(item.get("missing_pieces") or []),
                "status": item.get("status"),
            }
            for item in sorted(assemblies, key=lambda row: str(row.get("id")))
        ],
    }


def _items(items: List[Any], empty: str) -> List[str]:
    cleaned = [str(item or "").strip() for item in items if str(item or "").strip()]
    if not cleaned:
        return [f"- {empty}"]
    return [f"- {item}" for item in cleaned]


def render_goal_assembly_markdown(assembly: Dict[str, Any]) -> str:
    lines = [
        f"# Goal Assembly: {assembly.get('target_capability')}",
        "",
        f"Project: {assembly.get('target_project')}",
        f"Confidence: {assembly.get('confidence')}",
        f"Status: {assembly.get('status')}",
        "",
        "## Bottom Line",
        "",
        str(assembly.get("summary") or "Atlas assembled a candidate path from project reality and capability rankings."),
        "",
        "## Assembly Path",
        "",
    ]
    lines.extend(_items(assembly.get("assembly_steps") or [], "No assembly steps recorded."))
    lines.append("")

    lines.extend(["## Existing Project Pieces", ""])
    pieces = assembly.get("existing_project_pieces") or []
    if not pieces:
        lines.append("- No matching existing project pieces found in the current project reality packet.")
    else:
        for piece in pieces:
            lines.append(f"- **{piece.get('name')}**: {piece.get('summary')}")
    lines.append("")

    lines.extend(["## Candidate Pieces", ""])
    candidates = assembly.get("recommended_candidates") or []
    if not candidates:
        lines.append("- No ranked candidates available yet.")
    else:
        for candidate in candidates[:6]:
            lines.append(f"### {candidate.get('candidate_name')}")
            lines.append("")
            if candidate.get("why"):
                lines.append(f"- Why: {candidate.get('why')}")
            if candidate.get("fit_rationale"):
                lines.append(f"- Project fit: {candidate.get('fit_rationale')}")
            if candidate.get("when_it_loses"):
                lines.append(f"- When it loses: {candidate.get('when_it_loses')}")
            if candidate.get("best_for"):
                lines.append(f"- Best for: {', '.join(candidate.get('best_for') or [])}")
            lines.append(f"- Source: {candidate.get('source')}")
            lines.append("")

    lines.extend(["## Missing Pieces", ""])
    lines.extend(_items(assembly.get("missing_pieces") or [], "No missing pieces recorded."))
    lines.append("")

    lines.extend(["## Proof Gates", ""])
    lines.extend(_items(assembly.get("proof_gates") or [], "No proof gates recorded."))
    lines.append("")

    lines.extend(["## Security Gates", ""])
    lines.extend(_items(assembly.get("security_gates") or [], "No security gates recorded."))
    lines.append("")

    if assembly.get("suggested_research_tasks"):
        lines.extend(["## Suggested Research Tasks", ""])
        for task in assembly.get("suggested_research_tasks") or []:
            lines.append(f"- **{task.get('priority')} / {task.get('type')}**: {task.get('topic')}")
        lines.append("")

    lines.extend(["## References", ""])
    lines.append(f"- Project reality: `{assembly.get('project_reality_ref')}`")
    lines.append(f"- Plan intent: `{assembly.get('plan_intent_ref')}`")
    lines.append(f"- Opportunity matrices: `{', '.join(assembly.get('opportunity_matrix_refs') or []) or 'none'}`")
    lines.append(f"- Capability areas: `{', '.join(assembly.get('capability_area_refs') or []) or 'none'}`")
    return "\n".join(lines)


def write_goal_assembly_markdown(assembly: Dict[str, Any]) -> str:
    reports_dir = repo_root() / "generated" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    assembly_id = re.sub(r"[^a-zA-Z0-9_.-]+", "-", str(assembly.get("id") or "goal-assembly")).strip("-")
    path = reports_dir / f"{assembly_id}.md"
    path.write_text(render_goal_assembly_markdown(assembly), encoding="utf-8")
    return str(path)

