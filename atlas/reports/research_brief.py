"""Markdown and summary reports for research briefs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from atlas.paths import repo_root
from atlas.store.files import list_objects


def research_brief_report() -> Dict[str, Any]:
    briefs = list_objects("research_brief")
    return {
        "total": len(briefs),
        "briefs": [
            {
                "id": brief.get("id"),
                "title": brief.get("title"),
                "affected_project": brief.get("affected_project"),
                "confidence": brief.get("confidence"),
                "status": brief.get("status"),
                "recommended_next_action": brief.get("recommended_next_action"),
                "missing_proof_count": len(brief.get("missing_proof") or []),
            }
            for brief in sorted(briefs, key=lambda item: str(item.get("id")))
        ],
    }


def render_research_brief_markdown(brief: Dict[str, Any]) -> str:
    def value(key: str, default: str = "unknown") -> str:
        text = str(brief.get(key) or "").strip()
        return text or default

    def lines_for(items: List[Any], empty: str) -> List[str]:
        cleaned = [str(item).strip() for item in items if str(item or "").strip()]
        if not cleaned:
            return [f"- {empty}"]
        return [f"- {item}" for item in cleaned]

    lines = [
        f"# {value('title', 'Research Brief')}",
        "",
        "## Finding",
        "",
        value("finding"),
        "",
        "## Project And Goal Fit",
        "",
        f"- Project: {value('affected_project')}",
        *lines_for(brief.get("linked_goal_refs") or [], "No linked goals yet."),
        *lines_for(brief.get("linked_capability_refs") or [], "No linked capabilities yet."),
        "",
        "## Evidence",
        "",
        *lines_for(brief.get("evidence_refs") or [], "No evidence captured yet."),
        *lines_for(brief.get("source_refs") or [], "No source references captured yet."),
        *lines_for(brief.get("source_review_refs") or [], "No source-review references yet."),
        "",
        "## Benefit Hypothesis",
        "",
        value("benefit_hypothesis", "No benefit hypothesis recorded."),
        "",
        f"- Type: {value('benefit_type')}",
        f"- Status: {value('benefit_status')}",
        f"- Baseline: {value('baseline')}",
        f"- Confidence: {value('confidence')}",
        "",
        "## Security, License, And Reuse",
        "",
        f"- Security: {value('security_status')}",
        f"- License: {value('license_status')}",
        f"- Reuse tier: {value('reuse_tier')}",
        f"- Evidence quality: {value('evidence_quality')}",
        "",
        "## Risks",
        "",
        value("risk_summary", "No risk summary recorded."),
        "",
        "## Implementation Path",
        "",
        *lines_for(brief.get("implementation_path") or [], "No implementation path recorded."),
        "",
        "## Missing Proof",
        "",
        *lines_for(brief.get("missing_proof") or [], "No missing proof recorded."),
        "",
        "## Recommended Next Action",
        "",
        value("recommended_next_action"),
        "",
        "## Validation Plan",
        "",
        value("validation_plan"),
        "",
        "## Follow-Up Tasks",
        "",
        *lines_for(brief.get("follow_up_tasks") or [], "No follow-up tasks recorded."),
        "",
    ]
    return "\n".join(lines)


def _clean_items(items: List[Any]) -> List[str]:
    out = []
    seen = set()
    for item in items:
        text = str(item or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def _source_name(source_ref: str) -> str:
    text = str(source_ref or "").replace("\\", "/").rstrip("/")
    return text.rsplit("/", 1)[-1] if "/" in text else text


def _plain_title(title: str) -> str:
    text = str(title or "Research brief").strip()
    text = re.sub(r"^Research task:\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(Final V1 proof|Clean V1 check|Grounded pass):\s*", "", text, flags=re.IGNORECASE)
    if len(text) <= 120:
        return text
    return text[:117].rstrip() + "..."


def _split_finding(finding: str) -> Dict[str, List[str] | str]:
    text = str(finding or "").strip()
    if "Top review targets:" not in text or "Initial proof gaps:" not in text:
        return {"summary": text, "targets": [], "checks": []}

    target_part, checks_part = text.split("Initial proof gaps:", 1)
    target_part = target_part.replace("Top review targets:", "", 1).strip().rstrip(".")
    targets = _clean_items([item.strip() for item in target_part.split(",")])

    if not targets:
        return {"summary": text, "targets": [], "checks": []}
    pattern = re.compile(
        r"(?P<label>" + "|".join(re.escape(target) for target in targets) + r"):\s*",
        re.IGNORECASE,
    )
    matches = list(pattern.finditer(checks_part))
    checks = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(checks_part)
        label = match.group("label").strip()
        detail = checks_part[start:end].strip().strip(".")
        if detail:
            checks.append(f"{label}: {detail}.")
    return {"summary": "", "targets": targets, "checks": _clean_items(checks)}


def _human_caveats(brief: Dict[str, Any]) -> List[str]:
    caveats = []
    risk = str(brief.get("risk_summary") or "").strip()
    if risk and risk.lower() not in {"no known high-risk flags, but source remains unverified.", "unknown"}:
        caveats.append(f"Risk flag to respect: {risk}.")
    if not brief.get("source_review_refs"):
        caveats.append("No human review has approved these claims yet, so treat this as guidance rather than verified truth.")
    source_refs = [str(item).lower() for item in brief.get("source_refs") or []]
    code_like = any(item.endswith((".py", ".js", ".ts", ".go", ".rs")) for item in source_refs)
    if code_like and str(brief.get("license_status") or "").lower() in {"unknown", ""}:
        caveats.append("License/maintenance status is still unknown where code reuse would matter.")
    elif not code_like:
        caveats.append("Citation strength, source dates, and metric definitions still need a human check before claims are promoted.")
    return _clean_items(caveats)


def _human_follow_up_items(items: List[str], *, code_like: bool) -> List[str]:
    out = []
    for item in items:
        lowered = item.lower()
        if "data_verification" in lowered and "map every major thesis step" in lowered:
            continue
        if not code_like and ("license" in lowered or "copy/adapt" in lowered):
            continue
        if "project goal" in lowered or "before/after" in lowered:
            continue
        out.append(item)
    return out


def render_human_research_brief_markdown(brief: Dict[str, Any]) -> str:
    """Render a person-readable brief while preserving the structured object separately."""
    title = _plain_title(str(brief.get("title") or brief.get("id") or "Research brief"))
    finding = _split_finding(str(brief.get("finding") or ""))
    targets = finding.get("targets") if isinstance(finding.get("targets"), list) else []
    checks = finding.get("checks") if isinstance(finding.get("checks"), list) else []
    summary = str(finding.get("summary") or "").strip()
    if not targets:
        targets = _clean_items([_source_name(item) for item in brief.get("source_refs") or []])[:6]
    if not checks:
        checks = _clean_items(brief.get("missing_proof") or [])[:6]

    next_action = str(brief.get("recommended_next_action") or "").strip()
    raw_follow_up = _clean_items(brief.get("follow_up_tasks") or [])
    check_set = set(checks + ([next_action] if next_action else []))
    source_refs = [str(item) for item in brief.get("source_refs") or []]
    code_like = any(item.lower().endswith((".py", ".js", ".ts", ".go", ".rs")) for item in source_refs)
    follow_up = _human_follow_up_items([item for item in raw_follow_up if item not in check_set], code_like=code_like)[:5]
    caveats = _human_caveats(brief)
    evidence = _clean_items([_source_name(item) for item in source_refs])[:8]
    if checks and targets:
        file_word = "file" if len(targets) == 1 else "files"
        bottom_line = (
            f"Atlas found {len(targets)} project {file_word} worth reviewing. "
            "The useful next move is to turn them into promoted, traceable claims: "
            "verify cited sources first, map thesis steps to evidence, then close data rows that still need source/date/metric context."
        )
    else:
        bottom_line = summary or next_action or "Atlas found reviewable material, but the result still needs a human pass before promotion."

    lines = [
        f"# {title}",
        "",
        f"Project: {brief.get('affected_project') or 'Unknown'}",
        f"Confidence: {brief.get('confidence') or 'unknown'}",
        "",
        "## Bottom Line",
        "",
        bottom_line,
    ]

    if targets:
        lines.extend(["", "## What Atlas Looked At", ""])
        lines.extend(f"- {item}" for item in targets)

    if checks:
        lines.extend(["", "## Concrete Checks", ""])
        lines.extend(f"- {item}" for item in checks)

    if next_action:
        lines.extend(["", "## Best Next Move", "", next_action])

    if follow_up:
        lines.extend(["", "## Follow-Up Queue", ""])
        lines.extend(f"- {item}" for item in follow_up)

    if caveats:
        lines.extend(["", "## Caveats", ""])
        lines.extend(f"- {item}" for item in caveats)

    if evidence:
        lines.extend(["", "## Source Files", ""])
        lines.extend(f"- {item}" for item in evidence)

    lines.append("")
    return "\n".join(lines)


def write_human_research_brief_markdown(brief: Dict[str, Any]) -> str:
    reports_dir = repo_root() / "generated" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    brief_id = re.sub(r"[^a-zA-Z0-9_.-]+", "-", str(brief.get("id") or "research-brief")).strip("-")
    path = reports_dir / f"human_{brief_id}.md"
    path.write_text(render_human_research_brief_markdown(brief), encoding="utf-8")
    return str(path)
