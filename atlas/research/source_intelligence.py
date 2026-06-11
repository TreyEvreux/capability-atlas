"""Normalize source candidates into reviewable decision intelligence."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


SERIOUS_RISK_FLAGS = {
    "blocked_url",
    "domain_not_approved",
    "not_github_repo_url",
    "not_huggingface_url",
    "private_or_local_address",
    "unsupported_scheme",
    "metadata_response_too_large",
    "gated_or_private_repo",
}

UNKNOWN_LICENSE_VALUES = {"unknown", "none", "null", "noassertion", "not_reviewed", ""}
COPY_ADAPT_LICENSE_VALUES = {
    "apache-2.0",
    "mit",
    "bsd-2-clause",
    "bsd-3-clause",
    "isc",
}
RESTRICTIVE_OR_SPECIAL_LICENSE_MARKERS = (
    "agpl",
    "gpl",
    "lgpl",
    "sspl",
    "elastic",
    "polyform",
    "commons clause",
    "noncommercial",
    "non-commercial",
    "open webui",
    "additional condition",
    "additional conditions",
)


def _text(value: Any) -> str:
    return str(value or "").strip()


def _items(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _known(value: Any) -> bool:
    text = _text(value).lower()
    return bool(text and text not in UNKNOWN_LICENSE_VALUES)


def _normalized_license(value: Any) -> str:
    return _text(value).lower()


def _copy_adapt_license_ok(value: Any) -> bool:
    text = _normalized_license(value)
    if not text or text in UNKNOWN_LICENSE_VALUES:
        return False
    if any(marker in text for marker in RESTRICTIVE_OR_SPECIAL_LICENSE_MARKERS):
        return False
    return text in COPY_ADAPT_LICENSE_VALUES


def _license_needs_reference_only(value: Any) -> bool:
    text = _normalized_license(value)
    return not _copy_adapt_license_ok(text)


def _parse_datetime(value: Any) -> datetime | None:
    text = _text(value)
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _recentness_score(value: Any) -> Dict[str, Any]:
    dt = _parse_datetime(value)
    if not dt:
        return {"score": 0, "label": "unknown", "days_old": None}
    now = datetime.now(timezone.utc)
    days = max(0, (now - dt.astimezone(timezone.utc)).days)
    if days <= 365:
        return {"score": 15, "label": "active", "days_old": days}
    if days <= 730:
        return {"score": 8, "label": "somewhat_stale", "days_old": days}
    return {"score": 2, "label": "stale", "days_old": days}


def _adoption_score(metadata: Dict[str, Any]) -> Dict[str, Any]:
    stars = metadata.get("stars") or metadata.get("stargazers_count") or 0
    downloads = metadata.get("downloads") or 0
    likes = metadata.get("likes") or 0
    try:
        stars = int(stars or 0)
        downloads = int(downloads or 0)
        likes = int(likes or 0)
    except (TypeError, ValueError):
        stars = downloads = likes = 0

    score = 0
    signals = []
    if stars >= 1000:
        score += 10
        signals.append("high_github_star_count")
    elif stars >= 100:
        score += 6
        signals.append("moderate_github_star_count")
    elif stars > 0:
        score += 2
        signals.append("some_github_stars")

    if downloads >= 100000:
        score += 10
        signals.append("high_hub_download_count")
    elif downloads >= 1000:
        score += 6
        signals.append("moderate_hub_download_count")
    elif downloads > 0:
        score += 2
        signals.append("some_hub_downloads")

    if likes >= 100:
        score += 4
        signals.append("meaningful_hub_likes")
    elif likes > 0:
        score += 1
        signals.append("some_hub_likes")

    return {"score": min(score, 18), "signals": signals}


def recommend_reuse_tier(candidate: Dict[str, Any], *, score: int, risk_flags: List[str]) -> str:
    source_type = _text(candidate.get("source_type"))
    metadata = candidate.get("metadata") or {}
    policy = candidate.get("policy") or {}
    if not policy.get("ok") or any(flag in SERIOUS_RISK_FLAGS for flag in risk_flags):
        return "reject" if not policy.get("ok") else "reference_only"
    if source_type.startswith("huggingface"):
        return "reference_only"
    if _license_needs_reference_only(metadata.get("license")):
        return "reference_only"
    if source_type == "github" and score >= 82 and _copy_adapt_license_ok(metadata.get("license")):
        return "copy_edit"
    if score >= 68 and _copy_adapt_license_ok(metadata.get("license")):
        return "adapt_pattern"
    return "reference_only"


def source_intelligence(candidate: Dict[str, Any]) -> Dict[str, Any]:
    metadata = candidate.get("metadata") or {}
    policy = candidate.get("policy") or {}
    source_type = _text(candidate.get("source_type"))
    risk_flags = list(dict.fromkeys(_items(policy.get("risk_flags"))))
    missing_proof = list(_items(candidate.get("missing_proof")))

    score = 0
    strengths: List[str] = []
    weaknesses: List[str] = []
    next_actions: List[str] = []

    if policy.get("ok"):
        score += 20
        strengths.append("Source URL policy passed.")
    else:
        weaknesses.append("Source policy did not pass; do not use beyond rejection/reference review.")

    if _known(metadata.get("license")):
        score += 15
        strengths.append(f"License metadata present: {metadata.get('license')}.")
        if _license_needs_reference_only(metadata.get("license")):
            risk_flags.append("license_requires_explicit_review_before_copy_or_adapt")
            weaknesses.append("License is restrictive, special, or outside the copy/adapt allowlist.")
            next_actions.append("Keep this source reference-only until license obligations are explicitly reviewed.")
    else:
        weaknesses.append("License is unknown.")
        next_actions.append("Verify license and usage constraints before copy/adapt or deployment.")

    if risk_flags:
        penalty = min(24, len(risk_flags) * 7)
        score -= penalty
        weaknesses.append(f"Risk flags present: {', '.join(risk_flags)}.")
    else:
        score += 16
        strengths.append("No adapter-level risk flags were found.")

    recentness = _recentness_score(
        metadata.get("pushed_at")
        or metadata.get("last_modified")
        or metadata.get("updated_at")
        or metadata.get("created_at")
    )
    score += int(recentness["score"])
    if recentness["label"] == "active":
        strengths.append("Recent maintenance/update signal present.")
    elif recentness["label"] == "unknown":
        weaknesses.append("Maintenance freshness is unknown.")
        next_actions.append("Check release/update history before relying on this source.")
    else:
        weaknesses.append(f"Maintenance freshness appears {recentness['label']}.")

    adoption = _adoption_score(metadata)
    score += int(adoption["score"])
    if adoption["signals"]:
        strengths.extend(adoption["signals"])
    else:
        weaknesses.append("Adoption signal is weak or unknown.")

    if _known(metadata.get("has_readme")) or metadata.get("description"):
        score += 8
        strengths.append("Documentation or description signal present.")
    else:
        weaknesses.append("Documentation signal is weak or unknown.")

    if source_type == "github":
        file_surface = metadata.get("file_surface") if isinstance(metadata.get("file_surface"), dict) else {}
        if metadata.get("archived"):
            score -= 18
            risk_flags.append("github_repo_archived")
            weaknesses.append("GitHub repository is archived.")
        if metadata.get("open_issues_count") not in {None, ""}:
            strengths.append(f"Open issue count observed: {metadata.get('open_issues_count')}.")
        if file_surface.get("tree_fetch_ok"):
            score += 6
            strengths.append("Repository file surface was inspected through read-only metadata.")
        else:
            weaknesses.append("Repository file surface was not inspected.")
            next_actions.append("Inspect repository file surface before implementation planning.")
        if file_surface.get("dependency_manifests"):
            score += 5
            ecosystems = ", ".join(file_surface.get("package_ecosystems") or [])
            strengths.append(
                f"Dependency manifests observed{f' for {ecosystems}' if ecosystems else ''}."
            )
            next_actions.append("Audit dependency manifests before adopting or copying code.")
        else:
            weaknesses.append("Dependency manifests were not observed.")
        if file_surface.get("has_tests"):
            score += 6
            strengths.append(f"Test surface observed: {file_surface.get('test_files_count')} test-like files.")
        else:
            weaknesses.append("Test surface was not observed.")
            next_actions.append("Confirm test coverage before relying on this implementation.")
        if file_surface.get("has_ci"):
            score += 4
            strengths.append("CI workflow files observed.")
        else:
            weaknesses.append("CI workflow files were not observed.")
        if file_surface.get("has_security_policy"):
            score += 4
            strengths.append("Security policy file observed.")
        if file_surface.get("has_dependabot"):
            score += 3
            strengths.append("Dependabot configuration observed.")
        next_actions.append("Review exact files/functions before copying or adapting any repository code.")

    if source_type.startswith("huggingface"):
        if metadata.get("uses_safetensors"):
            score += 6
            strengths.append("Safetensors signal present.")
        else:
            weaknesses.append("Safetensors usage was not confirmed.")
        if metadata.get("binary_weight_files"):
            next_actions.append("Review model-loading safety before local use; avoid unsafe pickle-like loads.")
        if metadata.get("code_files"):
            next_actions.append("Inspect listed code files as untrusted code before any reuse.")
        next_actions.append("Verify model card limitations, benchmark claims, and deployment fit before use.")

    if missing_proof:
        next_actions.extend(str(item) for item in missing_proof[:4])

    score = max(0, min(100, score))
    if missing_proof:
        score = min(score, 92)
    if any("not been audited" in str(item).lower() for item in missing_proof):
        score = min(score, 88)
    if score >= 80:
        confidence = "high"
    elif score >= 55:
        confidence = "medium"
    else:
        confidence = "low"

    tier = recommend_reuse_tier(candidate, score=score, risk_flags=risk_flags)
    return {
        "score": score,
        "confidence": confidence,
        "recommended_reuse_tier": tier,
        "strengths": list(dict.fromkeys(str(item) for item in strengths if item)),
        "weaknesses": list(dict.fromkeys(str(item) for item in weaknesses if item)),
        "risk_flags": list(dict.fromkeys(str(item) for item in risk_flags if item)),
        "next_actions": list(dict.fromkeys(str(item) for item in next_actions if item)),
        "maintenance": recentness,
        "adoption": adoption,
        "rule": "Advisory only. No candidate becomes verified or reusable without source review and promotion.",
    }
