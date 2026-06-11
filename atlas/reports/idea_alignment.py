"""Idea alignment reports over saved Atlas intelligence."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List

from atlas.paths import ensure_dir, generated_dir
from atlas.store.files import list_objects
from atlas.store.query import object_project_refs, search


STOPWORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "by",
    "for",
    "from",
    "in",
    "into",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}

LOW_SIGNAL_TERMS = {
    "application",
    "applications",
    "build",
    "building",
    "current",
    "existing",
    "project",
    "projects",
    "software",
    "system",
    "systems",
    "tech",
    "technology",
    "tool",
    "tooling",
    "tools",
    "upgrade",
    "upgrades",
    "use",
    "using",
}


def _tokens(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_-]+", str(text or "").lower())
    return [token for token in tokens if token not in STOPWORDS and token not in LOW_SIGNAL_TERMS and len(token) > 2]


def _idea_terms(idea: str, project_ref: str = "") -> List[str]:
    project_terms = set(_tokens(project_ref))
    return [term for term in _tokens(idea) if term not in project_terms]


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
    seen = set()
    out = []
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def _candidate_in_scope(evidence: Dict[str, Any], project_ref: str) -> bool:
    if not project_ref:
        return True
    refs = object_project_refs(evidence)
    if not refs:
        return True
    return project_ref.lower() in refs


def _candidate_rows(idea: str, *, project_ref: str = "", limit: int = 8) -> List[Dict[str, Any]]:
    terms = _idea_terms(idea, project_ref)
    rows = []
    for evidence in list_objects("evidence"):
        candidate = evidence.get("source_candidate") or {}
        if not candidate:
            continue
        if not _candidate_in_scope(evidence, project_ref):
            continue
        intelligence = candidate.get("intelligence") or {}
        metadata = candidate.get("metadata") or {}
        haystack = _flatten({
            "candidate": candidate,
            "project_ref": evidence.get("project_ref"),
        }).lower()
        matched_terms = [term for term in terms if term in haystack]
        if not matched_terms:
            continue
        lexical_score = sum(haystack.count(term) for term in terms)
        source_score = int(intelligence.get("score") or 0)
        alignment_score = min(100, int((source_score * 0.55) + min(lexical_score * 9, 45)))
        if project_ref and str(evidence.get("project_ref") or "").lower() == project_ref.lower():
            alignment_score = min(100, alignment_score + 8)
        missing_proof = candidate.get("missing_proof") or []
        alignment_score = min(alignment_score, source_score + 20)
        if missing_proof:
            alignment_score = min(alignment_score, 92)
        if any("not been audited" in str(item).lower() for item in missing_proof):
            alignment_score = min(alignment_score, 88)
        rows.append({
            "evidence_id": evidence.get("id"),
            "candidate_id": candidate.get("id"),
            "title": candidate.get("title"),
            "source_type": candidate.get("source_type"),
            "source_ref": candidate.get("source_ref"),
            "alignment_score": alignment_score,
            "source_score": source_score,
            "confidence": intelligence.get("confidence", "unknown"),
            "recommended_reuse_tier": candidate.get("recommended_reuse_tier"),
            "matched_terms": _unique(matched_terms),
            "strengths": intelligence.get("strengths") or [],
            "weaknesses": intelligence.get("weaknesses") or [],
            "risk_flags": intelligence.get("risk_flags") or (candidate.get("policy") or {}).get("risk_flags") or [],
            "next_actions": intelligence.get("next_actions") or [],
            "missing_proof": missing_proof,
            "metadata_summary": {
                "license": metadata.get("license"),
                "language": metadata.get("language"),
                "repo_type": metadata.get("repo_type"),
                "pipeline_tag": metadata.get("pipeline_tag"),
                "package_ecosystems": ((metadata.get("file_surface") or {}).get("package_ecosystems") if isinstance(metadata.get("file_surface"), dict) else []),
            },
        })
    rows.sort(key=lambda row: (-int(row["alignment_score"]), -int(row["source_score"]), str(row.get("candidate_id"))))
    return rows[:limit]


def _swot(candidates: List[Dict[str, Any]], related: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    strengths = []
    weaknesses = []
    opportunities = []
    threats = []
    for candidate in candidates[:5]:
        strengths.extend(str(item) for item in candidate.get("strengths", [])[:3])
        weaknesses.extend(str(item) for item in candidate.get("weaknesses", [])[:3])
        opportunities.extend(str(item) for item in candidate.get("next_actions", [])[:2])
        threats.extend(str(item) for item in candidate.get("risk_flags", [])[:3])
        threats.extend(str(item) for item in candidate.get("missing_proof", [])[:2])

    for item in related[:5]:
        kind = str(item.get("kind") or "")
        title = str(item.get("title") or item.get("id") or "")
        if kind == "capability":
            strengths.append(f"Existing Atlas capability may help: {title}.")
        elif kind == "goal":
            opportunities.append(f"Related project goal found: {title}.")
        elif kind == "opportunity":
            opportunities.append(f"Related opportunity exists: {title}.")

    return {
        "strengths": _unique(strengths)[:8],
        "weaknesses": _unique(weaknesses)[:8],
        "opportunities": _unique(opportunities)[:8],
        "threats": _unique(threats)[:8],
    }


def idea_alignment_report(idea: str, *, project_ref: str = "", limit: int = 8) -> Dict[str, Any]:
    candidates = _candidate_rows(idea, project_ref=project_ref, limit=limit)
    related_terms = _idea_terms(idea, project_ref)
    related_query = " ".join(related_terms)
    minimum_related_score = 2 if len(related_terms) > 1 else 1
    related = search(related_query, limit=12, project_ref=project_ref or None, include_global=True) if related_query else []
    related = [item for item in related if int(item.get("score") or 0) >= minimum_related_score]
    top_score = int(candidates[0]["alignment_score"]) if candidates else 0
    if top_score >= 75:
        posture = "strong_starting_point"
    elif top_score >= 45:
        posture = "promising_needs_research"
    else:
        posture = "thin_atlas_coverage"

    recommended_actions = []
    for candidate in candidates[:3]:
        recommended_actions.extend(str(item) for item in candidate.get("next_actions", [])[:2])
    if not candidates:
        recommended_actions.append("Queue targeted research to find comparable systems, tools, datasets, and implementation references.")
    recommended_actions.append("Map the idea to explicit project goals and success metrics before implementation planning.")
    recommended_actions.append("Promote only specific evidence or claims after governed review.")

    missing_proof = []
    for candidate in candidates[:5]:
        missing_proof.extend(str(item) for item in candidate.get("missing_proof", [])[:3])
    if not related:
        missing_proof.append("No related Atlas capabilities, goals, opportunities, or decisions were found.")

    return {
        "idea": idea,
        "project_ref": project_ref,
        "posture": posture,
        "top_alignment_score": top_score,
        "candidate_count": len(candidates),
        "related_count": len(related),
        "best_fit_candidates": candidates,
        "related_atlas_objects": related,
        "swot": _swot(candidates, related),
        "recommended_actions": _unique(recommended_actions)[:10],
        "missing_proof": _unique(missing_proof)[:10],
        "rule": "Idea alignment is advisory. It does not verify market claims, promote evidence, or authorize code/model execution.",
    }


def render_idea_alignment_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Idea Alignment Brief",
        "",
        f"Idea: {report.get('idea')}",
        f"Project: {report.get('project_ref') or 'unspecified'}",
        f"Posture: {report.get('posture')} (top score {report.get('top_alignment_score')})",
        "",
        report.get("rule") or "",
        "",
        "## Best Fit Candidates",
        "",
    ]
    candidates = report.get("best_fit_candidates") or []
    if not candidates:
        lines.append("No saved source candidates matched strongly enough yet.")
    for candidate in candidates:
        lines.append(
            f"- **{candidate.get('title')}** "
            f"alignment={candidate.get('alignment_score')} source={candidate.get('source_score')} "
            f"tier={candidate.get('recommended_reuse_tier')}"
        )
        if candidate.get("matched_terms"):
            lines.append(f"  Matched: {', '.join(candidate.get('matched_terms'))}")
        if candidate.get("risk_flags"):
            lines.append(f"  Risks: {', '.join(candidate.get('risk_flags'))}")
        if candidate.get("next_actions"):
            lines.append(f"  Next: {candidate.get('next_actions')[0]}")
    lines.append("")

    swot = report.get("swot") or {}
    lines.append("## SWOT Lens")
    lines.append("")
    for section in ["strengths", "weaknesses", "opportunities", "threats"]:
        lines.append(f"### {section.title()}")
        items = swot.get(section) or []
        if not items:
            lines.append("- none captured yet")
        else:
            for item in items:
                lines.append(f"- {item}")
        lines.append("")

    lines.append("## Recommended Actions")
    lines.append("")
    for action in report.get("recommended_actions") or []:
        lines.append(f"- {action}")
    lines.append("")
    lines.append("## Missing Proof")
    lines.append("")
    for item in report.get("missing_proof") or []:
        lines.append(f"- {item}")
    if not report.get("missing_proof"):
        lines.append("- none recorded")
    lines.append("")

    related = report.get("related_atlas_objects") or []
    lines.append("## Related Atlas Objects")
    lines.append("")
    if not related:
        lines.append("No related Atlas objects found.")
    for item in related[:8]:
        lines.append(f"- **{item.get('kind')}:{item.get('id')}** {item.get('title')}")
    return "\n".join(lines)


def idea_alignment_slug(idea: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", idea.lower()).strip("-")[:48] or "idea"
    digest = hashlib.sha256(idea.encode("utf-8")).hexdigest()[:8]
    return f"{cleaned}-{digest}"


def write_idea_alignment_report(report: Dict[str, Any], *, markdown: bool = False) -> str:
    out_dir = ensure_dir(generated_dir() / "reports")
    slug = idea_alignment_slug(str(report.get("idea") or "idea"))
    suffix = "md" if markdown else "json"
    path = out_dir / f"idea_alignment_{slug}.{suffix}"
    if markdown:
        path.write_text(render_idea_alignment_markdown(report), encoding="utf-8")
    else:
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return str(path)
