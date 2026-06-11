"""Reports for the Master Capability Registry."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.capabilities.registry import ranking_freshness_status, stale_capability_rankings
from atlas.paths import generated_dir, ensure_dir
from atlas.store.files import list_objects, read_object


def _safe_list(kind: str) -> List[Dict[str, Any]]:
    try:
        return list_objects(kind)
    except ValueError:
        return []


def capability_registry_report() -> Dict[str, Any]:
    areas = _safe_list("capability_area")
    rankings = _safe_list("capability_ranking")
    profiles = _safe_list("system_profile")
    profiles_by_id = {str(profile.get("id") or ""): profile for profile in profiles}
    latest_by_area: Dict[str, Dict[str, Any]] = {}
    for ranking in sorted(rankings, key=lambda item: str(item.get("generated_at") or "")):
        latest_by_area[str(ranking.get("capability_area_ref") or "")] = ranking
    stale_rankings = stale_capability_rankings()
    area_summaries = []
    for area in sorted(areas, key=lambda item: str(item.get("name") or item.get("id"))):
        latest = latest_by_area.get(str(area.get("id") or "")) or {}
        candidates = latest.get("ranked_candidates") or []
        area_summaries.append({
            "id": area.get("id"),
            "name": area.get("name"),
            "category": area.get("category"),
            "keywords": area.get("keywords") or [],
            "latest_ranking": latest.get("id"),
            "freshness": ranking_freshness_status(latest),
            "top_candidate": candidates[0].get("candidate_name") if candidates else "",
            "top_candidates": [
                {
                    "rank": candidate.get("rank"),
                    "system_profile_ref": candidate.get("system_profile_ref"),
                    "canonical_key": (profiles_by_id.get(str(candidate.get("system_profile_ref") or "")) or {}).get("canonical_key", ""),
                    "canonical_source": (profiles_by_id.get(str(candidate.get("system_profile_ref") or "")) or {}).get("canonical_source", ""),
                    "candidate_name": candidate.get("candidate_name"),
                    "best_for": candidate.get("best_for") or [],
                    "why": candidate.get("why") or "",
                    "when_it_loses": candidate.get("when_it_loses") or "",
                    "proof_level": candidate.get("proof_level") or "unknown",
                    "security_status": candidate.get("security_status") or "unknown",
                    "license_status": candidate.get("license_status") or "unknown",
                    "reuse_tier": candidate.get("reuse_tier") or "unknown",
                    "missing_proof": candidate.get("missing_proof") or [],
                    "risk_flags": candidate.get("risk_flags") or [],
                }
                for candidate in candidates[:3]
            ],
            "context_winners": latest.get("context_winners") or {},
            "status": area.get("status"),
        })
    return {
        "total_areas": len(areas),
        "total_rankings": len(rankings),
        "total_system_profiles": len(profiles),
        "stale_ranking_count": len(stale_rankings),
        "stale_rankings": stale_rankings,
        "areas": area_summaries,
    }


def _first_missing_proof(candidates: List[Dict[str, Any]]) -> str:
    for candidate in candidates:
        missing = candidate.get("missing_proof") or []
        if missing:
            return str(missing[0])
    return "Review current source, security, license, and project-fit evidence before adoption."


def _table_cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def render_capability_registry_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Master Capability Registry",
        "",
        "## Bottom Line",
        "",
        (
            f"Atlas currently tracks {report.get('total_areas', 0)} capability areas, "
            f"{report.get('total_system_profiles', 0)} system profiles, and "
            f"{report.get('total_rankings', 0)} saved rankings."
        ),
    ]
    stale_count = int(report.get("stale_ranking_count") or 0)
    if stale_count:
        lines.append(f"{stale_count} capability ranking(s) are stale and should be refreshed before confident use.")
    else:
        lines.append("No current capability rankings are stale.")
    lines.extend(["", "## Recommended Review Order", ""])
    areas = report.get("areas") or []
    if not areas:
        lines.append("No capability areas captured yet. Seed or create capability areas before relying on the registry.")
        return "\n".join(lines)

    for index, area in enumerate(areas, start=1):
        freshness = area.get("freshness") or {}
        stale_label = "stale" if freshness.get("stale") else "fresh"
        top = area.get("top_candidate") or "none"
        lines.append(f"{index}. **{area.get('name')}** - top candidate: **{top}**; freshness: `{stale_label}`.")
        if freshness.get("stale_reason"):
            lines.append(f"   Refresh reason: {freshness.get('stale_reason')}")
    lines.extend(["", "## Capability Areas", ""])

    for area in areas:
        candidates = area.get("top_candidates") or []
        freshness = area.get("freshness") or {}
        lines.append(f"### {area.get('name')}")
        lines.append("")
        lines.append(f"Capability area: `{area.get('id')}`")
        lines.append(f"Latest ranking: `{area.get('latest_ranking') or 'none'}`")
        lines.append(f"Freshness: `{'stale' if freshness.get('stale') else 'fresh'}`; refresh after `{freshness.get('refresh_after') or 'unknown'}`")
        if area.get("keywords"):
            lines.append(f"Keywords: {', '.join(str(item) for item in area.get('keywords') or [])}")
        lines.append("")
        if not candidates:
            lines.append("No ranked candidates yet.")
            lines.append("")
            continue
        lines.append("| Rank | Candidate | Best For | Review State | Main Gap |")
        lines.append("|---:|---|---|---|---|")
        for candidate in candidates:
            best_for = ", ".join(str(item) for item in (candidate.get("best_for") or [])[:3]) or "fit review"
            review_state = (
                f"proof={candidate.get('proof_level')}; "
                f"security={candidate.get('security_status')}; "
                f"license={candidate.get('license_status')}; "
                f"reuse={candidate.get('reuse_tier')}"
            )
            gap = (candidate.get("missing_proof") or [candidate.get("when_it_loses") or "needs review"])[0]
            lines.append(
                f"| {_table_cell(candidate.get('rank'))} | {_table_cell(candidate.get('candidate_name'))} | "
                f"{_table_cell(best_for)} | {_table_cell(review_state)} | {_table_cell(gap)} |"
            )
        lines.append("")
        top = candidates[0]
        lines.append(f"Current first choice: **{top.get('candidate_name')}**.")
        if top.get("canonical_key"):
            lines.append(f"Canonical identity: `{top.get('canonical_key')}`")
        lines.append(f"Why: {top.get('why')}")
        lines.append(f"When it loses: {top.get('when_it_loses')}")
        lines.append(f"Next proof step: {_first_missing_proof(candidates)}")
        if any(candidate.get("risk_flags") for candidate in candidates):
            risks = sorted({str(flag) for candidate in candidates for flag in (candidate.get("risk_flags") or [])})
            lines.append(f"Visible risk flags: {', '.join(risks)}")
        lines.append("")

    if report.get("stale_rankings"):
        lines.extend(["## Stale Rankings", ""])
        for ranking in report.get("stale_rankings") or []:
            lines.append(
                f"- **{ranking.get('capability_area_name')}** "
                f"({ranking.get('ranking_id')}): {ranking.get('stale_reason')}. "
                "Run `atlas schedule stale-rankings` then `atlas worker run-loop --max-tasks 1`."
            )
        lines.append("")

    lines.extend([
        "## Use Boundary",
        "",
        "These rankings are advisory. They do not verify claims, promote evidence, authorize source reuse, install packages, load models, or mutate target projects.",
    ])
    return "\n".join(lines)


def write_capability_registry_markdown(report: Dict[str, Any]) -> str:
    out_dir = ensure_dir(generated_dir() / "reports")
    path = out_dir / "capability_registry.md"
    path.write_text(render_capability_registry_markdown(report), encoding="utf-8")
    return str(path)


def render_capability_ranking_markdown(ranking: Dict[str, Any]) -> str:
    area = {}
    try:
        area = read_object("capability_area", str(ranking.get("capability_area_ref") or ""))
    except (FileNotFoundError, ValueError):
        pass

    lines = [
        f"# {ranking.get('title') or 'Capability Ranking'}",
        "",
        "## Bottom Line",
        "",
    ]
    candidates = ranking.get("ranked_candidates") or []
    if not candidates:
        lines.append("No ranked candidates yet. Queue or save source candidates for this capability area.")
        return "\n".join(lines)

    top = candidates[0]
    lines.append(
        f"Current first choice is **{top.get('candidate_name')}** for "
        f"**{area.get('name') or ranking.get('capability_area_ref')}**, but this is advisory until proof gates clear."
    )
    lines.append("")

    winners = ranking.get("context_winners") or {}
    if winners:
        lines.extend(["## Context Winners", ""])
        profile_names = {}
        for candidate in candidates:
            profile_names[str(candidate.get("system_profile_ref") or "")] = candidate.get("candidate_name")
        for label, profile_ref in winners.items():
            lines.append(f"- **{label.replace('_', ' ').title()}**: {profile_names.get(str(profile_ref), profile_ref)}")
        lines.append("")

    lines.extend(["## Ranked Shortlist", ""])
    for candidate in candidates:
        lines.append(f"### {candidate.get('rank')}. {candidate.get('candidate_name')}")
        lines.append("")
        lines.append(f"**Best for:** {', '.join(candidate.get('best_for') or ['fit review'])}")
        lines.append(f"**Why:** {candidate.get('why')}")
        lines.append(f"**When it loses:** {candidate.get('when_it_loses')}")
        lines.append(
            "**Review state:** "
            f"proof={candidate.get('proof_level')}; "
            f"security={candidate.get('security_status')}; "
            f"license={candidate.get('license_status')}; "
            f"freshness={candidate.get('freshness')}; "
            f"reuse={candidate.get('reuse_tier')}"
        )
        if candidate.get("missing_proof"):
            lines.append("**Missing proof:**")
            for item in candidate.get("missing_proof") or []:
                lines.append(f"- {item}")
        if candidate.get("risk_flags"):
            lines.append(f"**Risk flags:** {', '.join(candidate.get('risk_flags') or [])}")
        lines.append("")

    lines.extend(["## Refresh", ""])
    freshness = ranking_freshness_status(ranking)
    lines.append(f"Refresh after: `{freshness.get('refresh_after') or 'unknown'}`")
    lines.append(f"Stale: `{freshness.get('stale')}`")
    if freshness.get("stale_reason"):
        lines.append(f"Reason: {freshness.get('stale_reason')}")
    if ranking.get("notes"):
        lines.append("")
        for note in ranking.get("notes") or []:
            lines.append(f"- {note}")
    return "\n".join(lines)


def write_capability_ranking_markdown(ranking: Dict[str, Any]) -> str:
    out_dir = ensure_dir(generated_dir() / "reports")
    path = out_dir / f"{ranking.get('id')}.md"
    path.write_text(render_capability_ranking_markdown(ranking), encoding="utf-8")
    return str(path)
