"""Planning reports over Atlas truth objects."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from atlas.paths import generated_dir, ensure_dir
from atlas.reports.capability_registry import capability_registry_report, render_capability_registry_markdown
from atlas.reports.goal_assembly import goal_assembly_report
from atlas.reports.opportunity_discovery import opportunity_discovery_report, render_opportunity_discovery_markdown
from atlas.reports.operator_dashboard import operator_dashboard_report, render_operator_dashboard_markdown
from atlas.reports.research_brief import research_brief_report
from atlas.reports.opportunity_matrix import opportunity_matrix_report, render_opportunity_matrix_markdown
from atlas.reports.v1_readiness import render_v1_readiness_markdown, v1_readiness_report
from atlas.security.public_hygiene import public_hygiene_report, render_public_hygiene_markdown
from atlas.store.files import list_objects


def source_reuse_report() -> Dict[str, Any]:
    reviews = list_objects("source_review")
    by_tier: Dict[str, List[Dict[str, Any]]] = {}
    for review in reviews:
        by_tier.setdefault(str(review.get("reuse_tier") or "unknown"), []).append(review)
    return {
        "total": len(reviews),
        "by_tier": {
            tier: [
                {
                    "id": item.get("id"),
                    "source": item.get("source"),
                    "candidate_for": item.get("candidate_for"),
                    "decision": item.get("decision"),
                    "reason": item.get("reason"),
                }
                for item in sorted(items, key=lambda row: str(row.get("id")))
            ]
            for tier, items in sorted(by_tier.items())
        },
    }


def gap_report() -> Dict[str, Any]:
    goals = list_objects("goal")
    capabilities = list_objects("capability")
    capability_text = " ".join(
        " ".join(str(cap.get(field, "")) for field in ["id", "name", "category", "summary"])
        for cap in capabilities
    ).lower()
    gaps = []
    for goal in goals:
        missing = []
        for need in goal.get("needed_capabilities", []):
            needle = str(need).replace("-", " ").lower()
            exact = str(need).lower() in capability_text
            loose = all(part in capability_text for part in needle.split())
            if not (exact or loose):
                missing.append(need)
        if missing:
            gaps.append({
                "goal_id": goal.get("id"),
                "project": goal.get("project"),
                "goal": goal.get("goal"),
                "missing_capabilities": missing,
            })
    return {"total_goals": len(goals), "gaps": gaps}


def opportunity_report() -> Dict[str, Any]:
    opportunities = list_objects("opportunity")
    return {
        "total": len(opportunities),
        "opportunities": [
            {
                "id": opp.get("id"),
                "title": opp.get("title"),
                "project": opp.get("project"),
                "type": opp.get("opportunity_type"),
                "next_action": opp.get("recommended_next_action"),
                "expected_benefit": opp.get("expected_benefit"),
            }
            for opp in sorted(opportunities, key=lambda row: str(row.get("id")))
        ],
    }


def decision_packet_report() -> Dict[str, Any]:
    packets = list_objects("decision_packet")
    return {
        "total": len(packets),
        "packets": [
            {
                "id": packet.get("id"),
                "question": packet.get("question"),
                "recommendation": packet.get("recommendation"),
                "confidence": packet.get("confidence"),
                "next_action": packet.get("next_action"),
                "status": packet.get("status"),
                "project_ref": packet.get("project_ref") or packet.get("affected_project") or packet.get("project"),
            }
            for packet in sorted(packets, key=lambda row: str(row.get("id")))
        ],
    }


def source_intelligence_report() -> Dict[str, Any]:
    evidence = list_objects("evidence")
    candidates = []
    for record in evidence:
        candidate = record.get("source_candidate") or {}
        if not candidate:
            continue
        intelligence = candidate.get("intelligence") or {}
        metadata = candidate.get("metadata") or {}
        file_surface = metadata.get("file_surface") if isinstance(metadata.get("file_surface"), dict) else {}
        candidates.append({
            "evidence_id": record.get("id"),
            "candidate_id": candidate.get("id"),
            "title": candidate.get("title"),
            "source_type": candidate.get("source_type"),
            "source_ref": candidate.get("source_ref"),
            "score": intelligence.get("score"),
            "confidence": intelligence.get("confidence"),
            "recommended_reuse_tier": candidate.get("recommended_reuse_tier"),
            "risk_flags": (candidate.get("policy") or {}).get("risk_flags") or [],
            "strengths": intelligence.get("strengths") or [],
            "weaknesses": intelligence.get("weaknesses") or [],
            "next_actions": intelligence.get("next_actions") or [],
            "missing_proof": candidate.get("missing_proof") or [],
            "file_surface": {
                "inspection_scope": file_surface.get("inspection_scope"),
                "dependency_manifests": file_surface.get("dependency_manifests") or [],
                "package_ecosystems": file_surface.get("package_ecosystems") or [],
                "test_files_count": file_surface.get("test_files_count"),
                "ci_files": file_surface.get("ci_files") or [],
                "security_files": file_surface.get("security_files") or [],
            },
        })
    candidates.sort(key=lambda item: (-(int(item.get("score") or 0)), str(item.get("candidate_id"))))
    return {
        "total": len(candidates),
        "candidates": candidates,
        "rule": "Source intelligence is advisory. It does not promote evidence, verify claims, or authorize code/model execution.",
    }


def all_reports() -> Dict[str, Any]:
    return {
        "source_reuse": source_reuse_report(),
        "source_intelligence": source_intelligence_report(),
        "gaps": gap_report(),
        "opportunities": opportunity_report(),
        "decision_packets": decision_packet_report(),
        "research_briefs": research_brief_report(),
        "capability_registry": capability_registry_report(),
        "goal_assemblies": goal_assembly_report(),
        "opportunity_discovery": opportunity_discovery_report(),
        "opportunity_matrices": opportunity_matrix_report(),
        "operator_dashboard": operator_dashboard_report(),
        "public_hygiene": public_hygiene_report(),
        "v1_readiness": v1_readiness_report(),
    }


def write_report(name: str, payload: Dict[str, Any]) -> str:
    out_dir = ensure_dir(generated_dir() / "reports")
    path = out_dir / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return str(path)


def render_markdown_report(payload: Dict[str, Any]) -> str:
    if "gates" in payload and "blocker_count" in payload:
        return render_v1_readiness_markdown(payload)
    if "rows" in payload and "target_project" in payload:
        return render_opportunity_matrix_markdown(payload)
    if "total_areas" in payload and isinstance(payload.get("areas"), list):
        return render_capability_registry_markdown(payload)
    if "recommended_actions" in payload and "attention_items" in payload:
        return render_operator_dashboard_markdown(payload)
    if "discovery_types" in payload and "discoveries" in payload:
        return render_opportunity_discovery_markdown(payload)
    if "findings_by_category" in payload and "tracked_runtime_file_count" in payload:
        return render_public_hygiene_markdown(payload)

    include_source = "source_reuse" in payload or "by_tier" in payload
    include_gaps = (
        isinstance(payload.get("gaps"), dict)
        or ("total_goals" in payload and isinstance(payload.get("gaps"), list))
    )
    include_opportunities = (
        isinstance(payload.get("opportunities"), dict)
        or ("total" in payload and isinstance(payload.get("opportunities"), list))
    )
    include_packets = (
        isinstance(payload.get("decision_packets"), dict)
        or ("total" in payload and isinstance(payload.get("packets"), list))
    )
    include_source_intelligence = (
        isinstance(payload.get("source_intelligence"), dict)
        or ("total" in payload and isinstance(payload.get("candidates"), list))
    )
    include_opportunity_matrices = (
        isinstance(payload.get("opportunity_matrices"), dict)
        or ("total" in payload and isinstance(payload.get("matrices"), list))
    )
    include_capability_registry = (
        isinstance(payload.get("capability_registry"), dict)
        or ("total_areas" in payload and isinstance(payload.get("areas"), list))
    )
    include_goal_assemblies = (
        isinstance(payload.get("goal_assemblies"), dict)
        or ("total" in payload and isinstance(payload.get("assemblies"), list))
    )
    include_opportunity_discovery = (
        isinstance(payload.get("opportunity_discovery"), dict)
        or ("discovery_types" in payload and isinstance(payload.get("discoveries"), list))
    )
    include_operator_dashboard = (
        isinstance(payload.get("operator_dashboard"), dict)
        or ("recommended_actions" in payload and "attention_items" in payload)
    )
    include_public_hygiene = (
        isinstance(payload.get("public_hygiene"), dict)
        or ("findings_by_category" in payload and "tracked_runtime_file_count" in payload)
    )

    source = payload.get("source_reuse") if isinstance(payload.get("source_reuse"), dict) else {}
    source_intelligence = payload.get("source_intelligence") if isinstance(payload.get("source_intelligence"), dict) else {}
    gaps = payload.get("gaps") if isinstance(payload.get("gaps"), dict) else {}
    opportunities = payload.get("opportunities") if isinstance(payload.get("opportunities"), dict) else {}
    packets = payload.get("decision_packets") if isinstance(payload.get("decision_packets"), dict) else {}
    research_briefs = payload.get("research_briefs") if isinstance(payload.get("research_briefs"), dict) else {}
    v1_readiness = payload.get("v1_readiness") if isinstance(payload.get("v1_readiness"), dict) else {}
    opportunity_matrices = payload.get("opportunity_matrices") if isinstance(payload.get("opportunity_matrices"), dict) else {}
    capability_registry = payload.get("capability_registry") if isinstance(payload.get("capability_registry"), dict) else {}
    goal_assemblies = payload.get("goal_assemblies") if isinstance(payload.get("goal_assemblies"), dict) else {}
    opportunity_discovery = payload.get("opportunity_discovery") if isinstance(payload.get("opportunity_discovery"), dict) else {}
    operator_dashboard = payload.get("operator_dashboard") if isinstance(payload.get("operator_dashboard"), dict) else {}
    public_hygiene = payload.get("public_hygiene") if isinstance(payload.get("public_hygiene"), dict) else {}

    if not source and "by_tier" in payload:
        source = payload
    if not source_intelligence and "candidates" in payload and "total" in payload:
        source_intelligence = payload
    if not gaps and "total_goals" in payload and isinstance(payload.get("gaps"), list):
        gaps = payload
    if not opportunities and "total" in payload and isinstance(payload.get("opportunities"), list):
        opportunities = payload
    if not packets and "total" in payload and isinstance(payload.get("packets"), list):
        packets = payload
    if not research_briefs and "total" in payload and isinstance(payload.get("briefs"), list):
        research_briefs = payload
    if not opportunity_matrices and "total" in payload and isinstance(payload.get("matrices"), list):
        opportunity_matrices = payload
    if not capability_registry and "total_areas" in payload and isinstance(payload.get("areas"), list):
        capability_registry = payload
    if not goal_assemblies and "total" in payload and isinstance(payload.get("assemblies"), list):
        goal_assemblies = payload
    if not opportunity_discovery and "discovery_types" in payload and isinstance(payload.get("discoveries"), list):
        opportunity_discovery = payload
    if not operator_dashboard and "recommended_actions" in payload and "attention_items" in payload:
        operator_dashboard = payload
    if not public_hygiene and "findings_by_category" in payload and "tracked_runtime_file_count" in payload:
        public_hygiene = payload

    lines = ["# Capability Atlas Report", ""]
    if include_public_hygiene:
        lines.extend(["## Public Hygiene", ""])
        lines.append(
            f"Status: `{public_hygiene.get('status')}`; "
            f"findings: `{public_hygiene.get('findings_count')}`; "
            f"tracked runtime files: `{public_hygiene.get('tracked_runtime_file_count')}`"
        )
        lines.append("")
    if include_operator_dashboard:
        lines.extend(["## Operator Dashboard", ""])
        summary = operator_dashboard.get("summary") or {}
        lines.append(f"Status: `{operator_dashboard.get('status')}`")
        lines.append(f"Queue: `{summary.get('queue_total')}` total; review backlog: `{summary.get('review_backlog')}`")
        lines.append(f"Security: `{summary.get('security_status')}`; cost: `{summary.get('cost_mode')}`")
        lines.append("")
        for action in operator_dashboard.get("recommended_actions", [])[:5]:
            lines.append(f"- **{action.get('title')}**: `{action.get('command')}`")
        lines.append("")
    if include_source:
        lines.extend(["## Source Reuse", ""])
        lines.append(f"Total reviewed sources: {source.get('total', 0)}")
        lines.append("")
        for tier, items in (source.get("by_tier") or {}).items():
            lines.append(f"### {tier}")
            lines.append("")
            for item in items:
                lines.append(f"- **{item.get('id')}**: {item.get('decision')} - {item.get('reason')}")
            lines.append("")

    if include_source_intelligence:
        lines.extend(["## Source Intelligence", ""])
        lines.append(source_intelligence.get("rule") or "Advisory source scorecard.")
        lines.append("")
        if not source_intelligence.get("candidates"):
            lines.append("No source intelligence candidates captured yet.")
        else:
            for item in source_intelligence.get("candidates", []):
                lines.append(
                    f"- **{item.get('candidate_id')}**: {item.get('title')} "
                    f"score={item.get('score')} confidence={item.get('confidence')} "
                    f"tier={item.get('recommended_reuse_tier')}"
                )
                if item.get("risk_flags"):
                    lines.append(f"  Risks: {', '.join(item.get('risk_flags') or [])}")
                strengths = item.get("strengths") or []
                if strengths:
                    lines.append(f"  Strengths: {'; '.join(str(value) for value in strengths[:3])}")
                file_surface = item.get("file_surface") or {}
                if file_surface.get("dependency_manifests") or file_surface.get("test_files_count") or file_surface.get("ci_files"):
                    lines.append(
                        "  Surface: "
                        f"deps={len(file_surface.get('dependency_manifests') or [])}, "
                        f"tests={file_surface.get('test_files_count') or 0}, "
                        f"ci={len(file_surface.get('ci_files') or [])}, "
                        f"security={len(file_surface.get('security_files') or [])}"
                    )
                if item.get("next_actions"):
                    lines.append(f"  Next: {item.get('next_actions')[0]}")
        lines.append("")

    if include_gaps:
        lines.extend(["## Gaps", ""])
        if not gaps.get("gaps"):
            lines.append("No current modeled gaps.")
        else:
            for gap in gaps.get("gaps", []):
                lines.append(f"- **{gap.get('goal_id')}** missing: {', '.join(gap.get('missing_capabilities', []))}")
        lines.append("")

    if include_opportunities:
        lines.extend(["## Opportunities", ""])
        if not opportunities.get("opportunities"):
            lines.append("No current opportunities.")
        else:
            for opp in opportunities.get("opportunities", []):
                benefit = opp.get("expected_benefit") or {}
                lines.append(f"- **{opp.get('id')}**: {opp.get('title')} ({opp.get('next_action')})")
                if benefit.get("forecast"):
                    lines.append(f"  Benefit: {benefit.get('forecast')}")
        lines.append("")

    if include_packets:
        lines.extend(["## Decision Packets", ""])
        if not packets.get("packets"):
            lines.append("No current decision packets.")
        else:
            for packet in packets.get("packets", []):
                lines.append(f"- **{packet.get('id')}**: {packet.get('recommendation')}")
                lines.append(f"  Next: {packet.get('next_action')}")
        lines.append("")
    if "research_briefs" in payload or ("briefs" in payload and "total" in payload):
        lines.extend(["## Research Briefs", ""])
        if not research_briefs.get("briefs"):
            lines.append("No current research briefs.")
        else:
            for brief in research_briefs.get("briefs", []):
                lines.append(f"- **{brief.get('id')}**: {brief.get('title')}")
                lines.append(f"  Next: {brief.get('recommended_next_action')}")
        lines.append("")
    if include_opportunity_matrices:
        lines.extend(["## Opportunity Matrices", ""])
        if not opportunity_matrices.get("matrices"):
            lines.append("No current opportunity matrices.")
        else:
            for matrix in opportunity_matrices.get("matrices", []):
                lines.append(
                    f"- **{matrix.get('id')}**: {matrix.get('target_project')} "
                    f"rows={matrix.get('row_count')} top={matrix.get('top_candidate')}"
                )
        lines.append("")
    if include_capability_registry:
        lines.extend(["## Master Capability Registry", ""])
        lines.append(
            f"Areas: {capability_registry.get('total_areas', 0)}; "
            f"rankings: {capability_registry.get('total_rankings', 0)}; "
            f"system profiles: {capability_registry.get('total_system_profiles', 0)}"
        )
        lines.append("")
        if not capability_registry.get("areas"):
            lines.append("No capability areas captured yet.")
        else:
            for area in capability_registry.get("areas", []):
                lines.append(
                    f"- **{area.get('id')}**: {area.get('name')} "
                    f"top={area.get('top_candidate') or 'none'} "
                    f"ranking={area.get('latest_ranking') or 'none'}"
                )
        lines.append("")
    if include_goal_assemblies:
        lines.extend(["## Goal Assemblies", ""])
        if not goal_assemblies.get("assemblies"):
            lines.append("No goal assemblies captured yet.")
        else:
            for assembly in goal_assemblies.get("assemblies", []):
                lines.append(
                    f"- **{assembly.get('id')}**: {assembly.get('target_project')} -> "
                    f"{assembly.get('target_capability')} "
                    f"confidence={assembly.get('confidence')} "
                    f"candidates={assembly.get('candidate_count')}"
                )
        lines.append("")
    if include_opportunity_discovery:
        lines.extend(["## Opportunity Discovery", ""])
        lines.append(f"Status: `{opportunity_discovery.get('status')}`; items: `{opportunity_discovery.get('total')}`")
        if not opportunity_discovery.get("discoveries"):
            lines.append("No opportunity-discovery items currently surfaced.")
        else:
            for item in opportunity_discovery.get("discoveries", [])[:8]:
                lines.append(
                    f"- **{item.get('priority')}** {item.get('title')} "
                    f"({item.get('type')}): {item.get('next_action')}"
                )
        lines.append("")
    if v1_readiness:
        lines.extend(["## V1 Readiness", ""])
        lines.append(f"Status: `{v1_readiness.get('status')}`")
        lines.append(f"Blockers: `{v1_readiness.get('blocker_count')}`")
        lines.append("")
        for gate in v1_readiness.get("gates", []):
            lines.append(f"- **{gate.get('status')}** `{gate.get('id')}`: {gate.get('title')}")
        lines.append("")
    return "\n".join(lines)


def write_markdown_report(name: str, payload: Dict[str, Any]) -> str:
    out_dir = ensure_dir(generated_dir() / "reports")
    path = out_dir / f"{name}.md"
    path.write_text(render_markdown_report(payload), encoding="utf-8")
    return str(path)
