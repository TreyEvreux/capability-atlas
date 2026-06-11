"""V3 Master Capability Registry.

This module turns saved source candidates into canonical system profiles and
ranked capability shortlists. The first pass is deterministic and advisory: it
does not verify claims, download code, execute tools, or promote anything.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Tuple
from urllib.parse import unquote, urlparse

from atlas.schemas.core import CapabilityArea, CapabilityRanking, CandidatePosition, SystemProfile, now_utc
from atlas.store.files import list_objects, read_object, write_object


PERMISSIVE_LICENSE_MARKERS = {"apache", "mit", "bsd", "mpl", "isc"}
REUSE_BONUS = {
    "full_copy": 8,
    "copy_edit": 6,
    "adapt_pattern": 5,
    "reference_only": -6,
    "reject": -30,
}
SOURCE_TYPE_BONUS = {
    "github": 14,
    "huggingface": 8,
    "document": 1,
    "web": 0,
}


def _slug(value: str, *, default: str = "item") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:90] or default


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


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


def _unique(values: Iterable[str]) -> List[str]:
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


def _normalize_words(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _word_tokens(value: str) -> set[str]:
    return {part for part in _normalize_words(value).split() if part}


def _clean_repo_part(value: str) -> str:
    text = unquote(str(value or "")).strip().strip("/")
    if text.lower().endswith(".git"):
        text = text[:-4]
    return text


def _url_identity(source_ref: str) -> Tuple[str, str]:
    parsed = urlparse(str(source_ref or "").strip())
    host = (parsed.hostname or "").lower()
    parts = [_clean_repo_part(part) for part in parsed.path.split("/") if _clean_repo_part(part)]
    if not host:
        return "", ""

    if host in {"github.com", "www.github.com"} and len(parts) >= 2:
        owner = parts[0].lower()
        repo = parts[1].lower()
        return f"github:{owner}/{repo}", "github"

    if host in {"huggingface.co", "www.huggingface.co"} and parts:
        repo_type = "model"
        repo_parts = parts
        if parts[0].lower() in {"datasets", "spaces"}:
            repo_type = "dataset" if parts[0].lower() == "datasets" else "space"
            repo_parts = parts[1:]
        if repo_parts:
            repo_id = "/".join(part.lower() for part in repo_parts[:2])
            return f"huggingface:{repo_type}:{repo_id}", f"huggingface_{repo_type}"

    normalized_path = "/".join(part.lower() for part in parts)
    key = f"web:{host}/{normalized_path}".rstrip("/")
    return key, "web"


def canonical_system_identity(candidate: Dict[str, Any]) -> Dict[str, str]:
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    source_ref = str(candidate.get("source_ref") or "")
    source_type = str(candidate.get("source_type") or "source_candidate")

    owner = _clean_repo_part(str(metadata.get("owner") or ""))
    repo = _clean_repo_part(str(metadata.get("repo") or ""))
    if owner and repo:
        key = f"github:{owner.lower()}/{repo.lower()}"
        return {"key": key, "source": "github", "slug": _slug(key.replace(":", "-").replace("/", "-"))}

    repo_id = str(metadata.get("repo_id") or "").strip()
    repo_type = str(metadata.get("repo_type") or "").strip() or source_type.replace("huggingface_", "")
    if repo_id and source_type.startswith("huggingface"):
        normalized_repo_type = repo_type if repo_type in {"model", "dataset", "space"} else "model"
        key = f"huggingface:{normalized_repo_type}:{repo_id.lower()}"
        return {"key": key, "source": f"huggingface_{normalized_repo_type}", "slug": _slug(key.replace(":", "-").replace("/", "-"))}

    url_key, url_source = _url_identity(source_ref)
    if url_key:
        return {"key": url_key, "source": url_source, "slug": _slug(url_key.replace(":", "-").replace("/", "-"))}

    title = str(candidate.get("title") or candidate.get("id") or "system")
    key = f"{source_type}:{_slug(title, default='system')}"
    return {"key": key, "source": source_type, "slug": _slug(key.replace(":", "-").replace("/", "-"))}


def _parse_time(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ["%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"]:
        try:
            parsed = datetime.strptime(text[:20], fmt)
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _refresh_after(days: int) -> str:
    return (_now() + timedelta(days=max(1, days))).strftime("%Y-%m-%dT%H:%M:%SZ")


def ranking_freshness_status(ranking: Dict[str, Any], *, now: datetime | None = None) -> Dict[str, Any]:
    """Return dynamic freshness status for a saved capability ranking."""
    now_value = now or _now()
    refresh_after = str(ranking.get("refresh_after") or "")
    parsed = _parse_time(refresh_after)
    if ranking.get("stale"):
        return {
            "stale": True,
            "refresh_after": refresh_after,
            "stale_reason": ranking.get("stale_reason") or "ranking marked stale",
            "days_overdue": 0,
        }
    if not parsed:
        return {
            "stale": True,
            "refresh_after": refresh_after,
            "stale_reason": "missing or invalid refresh_after",
            "days_overdue": 0,
        }
    if parsed <= now_value:
        delta = now_value - parsed
        return {
            "stale": True,
            "refresh_after": refresh_after,
            "stale_reason": "refresh_after elapsed",
            "days_overdue": max(0, delta.days),
        }
    return {
        "stale": False,
        "refresh_after": refresh_after,
        "stale_reason": "",
        "days_overdue": 0,
    }


def stale_capability_rankings(*, latest_only: bool = True) -> List[Dict[str, Any]]:
    try:
        rankings = list_objects("capability_ranking")
        areas_list = list_objects("capability_area")
    except ValueError:
        return []
    if latest_only:
        latest_by_area: Dict[str, Dict[str, Any]] = {}
        for ranking in sorted(rankings, key=lambda item: str(item.get("generated_at") or "")):
            latest_by_area[str(ranking.get("capability_area_ref") or "")] = ranking
        rankings = list(latest_by_area.values())

    areas = {str(area.get("id") or ""): area for area in areas_list}
    stale = []
    for ranking in rankings:
        freshness = ranking_freshness_status(ranking)
        if not freshness["stale"]:
            continue
        area = areas.get(str(ranking.get("capability_area_ref") or "")) or {}
        stale.append({
            "ranking_id": ranking.get("id"),
            "capability_area_ref": ranking.get("capability_area_ref"),
            "capability_area_name": area.get("name") or ranking.get("capability_area_ref"),
            "refresh_after": freshness["refresh_after"],
            "stale_reason": freshness["stale_reason"],
            "days_overdue": freshness["days_overdue"],
            "top_candidate": ((ranking.get("ranked_candidates") or [{}])[0] or {}).get("candidate_name", ""),
        })
    stale.sort(key=lambda item: (-int(item.get("days_overdue") or 0), str(item.get("capability_area_name") or "")))
    return stale


def create_capability_area(
    *,
    area_id: str,
    name: str,
    description: str,
    keywords: Iterable[str],
    category: str = "software",
    freshness_days: int = 30,
    required_terms: Iterable[str] = (),
    excluded_terms: Iterable[str] = (),
) -> CapabilityArea:
    cleaned_keywords = _unique(keywords)
    if not cleaned_keywords:
        cleaned_keywords = [_slug(name).replace("-", " ")]
    return CapabilityArea(
        id=area_id,
        name=name,
        description=description,
        keywords=cleaned_keywords,
        category=category,
        freshness_days=freshness_days,
        required_terms=_unique(required_terms),
        excluded_terms=_unique(excluded_terms),
    )


def save_capability_area(area: CapabilityArea) -> Dict[str, Any]:
    payload = area.to_dict()
    path = write_object("capability_area", area.id, payload)
    return {"saved": True, "kind": "capability_area", "id": area.id, "path": str(path), "area": payload}


def _source_candidates() -> List[Dict[str, Any]]:
    candidates = []
    for evidence in list_objects("evidence"):
        candidate = evidence.get("source_candidate") or {}
        if not candidate:
            continue
        candidates.append({"evidence": evidence, "candidate": candidate})
    return candidates


def _canonical_system_slug(candidate: Dict[str, Any]) -> str:
    identity = canonical_system_identity(candidate)
    if identity.get("slug"):
        return identity["slug"]
    source_ref = str(candidate.get("source_ref") or "")
    title = str(candidate.get("title") or candidate.get("id") or "system")
    text = f"{title} {source_ref} {candidate.get('id') or ''}".lower()
    if "arize" in text and "phoenix" in text:
        return "arize-phoenix"
    if "openai" in text and "agents" in text and "tracing" in text:
        return "openai-agents-sdk-tracing"
    if "openai" in text and "agents" in text and "guardrails" in text:
        return "openai-agents-sdk-guardrails"
    if "promptfoo" in text:
        return "promptfoo"
    if "pyrit" in text:
        return "microsoft-pyrit"
    if "nemo" in text and "guardrails" in text:
        return "nvidia-nemo-guardrails"
    if "owasp" in text and "large language model" in text:
        return "owasp-llm-top-10"
    return _slug(title, default="system")


def system_profile_id(candidate: Dict[str, Any]) -> str:
    slug = _canonical_system_slug(candidate)
    return f"sys-{slug}-{_digest(slug)}"


def build_system_profile(evidence: Dict[str, Any], candidate: Dict[str, Any]) -> SystemProfile:
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    policy = candidate.get("policy") if isinstance(candidate.get("policy"), dict) else {}
    intelligence = candidate.get("intelligence") if isinstance(candidate.get("intelligence"), dict) else {}
    identity = canonical_system_identity(candidate)
    source_ref = str(candidate.get("source_ref") or evidence.get("source_ref") or "")
    title = str(candidate.get("title") or candidate.get("id") or evidence.get("summary") or "System candidate")
    license_value = str(metadata.get("license") or metadata.get("license_status") or "not_reviewed")
    risk_flags = list(policy.get("risk_flags") or evidence.get("risk_flags") or [])
    security_status = "needs_review" if risk_flags else "not_reviewed"
    if policy.get("ok") is False:
        security_status = "blocked_by_policy"

    tags = _unique(
        list(intelligence.get("strengths") or [])
        + list(candidate.get("tags") or [])
        + [str(candidate.get("source_type") or "")]
    )
    project_refs = _unique([str(evidence.get("project_ref") or "")] + list(evidence.get("project_refs") or []))

    return SystemProfile(
        id=system_profile_id(candidate),
        name=title,
        system_type=str(candidate.get("source_type") or "source_candidate"),
        summary=str(evidence.get("summary") or candidate.get("excerpt") or title),
        canonical_key=identity["key"],
        canonical_source=identity["source"],
        source_refs=_unique([source_ref]),
        evidence_refs=_unique([str(evidence.get("id") or "")]),
        aliases=_unique([str(candidate.get("id") or ""), title]),
        capability_tags=tags,
        project_refs=project_refs,
        maturity=str(metadata.get("maturity") or intelligence.get("maturity") or "unknown"),
        maintenance=str(metadata.get("maintenance") or intelligence.get("maintenance") or "unknown"),
        license_status=license_value,
        security_status=security_status,
        reuse_tier=str(candidate.get("recommended_reuse_tier") or "reference_only"),
        risk_flags=_unique(risk_flags),
        freshness="source_candidate_current",
        last_reviewed=str(evidence.get("captured_at") or now_utc()),
    )


def _merge_system_profiles(primary: SystemProfile, secondary: SystemProfile) -> SystemProfile:
    payload = primary.to_dict()
    other = secondary.to_dict()
    for field_name in ["source_refs", "evidence_refs", "aliases", "capability_tags", "project_refs", "risk_flags", "superseded_by"]:
        payload[field_name] = _unique(list(payload.get(field_name) or []) + list(other.get(field_name) or []))
    if not payload.get("canonical_key"):
        payload["canonical_key"] = other.get("canonical_key", "")
    if not payload.get("canonical_source"):
        payload["canonical_source"] = other.get("canonical_source", "")
    if payload.get("license_status") in {"", "unknown", "not_reviewed"} and other.get("license_status") not in {"", "unknown", "not_reviewed"}:
        payload["license_status"] = other.get("license_status")
    if payload.get("security_status") == "not_reviewed" and other.get("security_status") != "not_reviewed":
        payload["security_status"] = other.get("security_status")
    return SystemProfile(**payload)


def save_system_profile(profile: SystemProfile) -> Dict[str, Any]:
    try:
        existing = read_object("system_profile", profile.id)
    except FileNotFoundError:
        existing = {}
    payload = profile.to_dict()
    if existing:
        payload["canonical_key"] = existing.get("canonical_key") or payload.get("canonical_key", "")
        payload["canonical_source"] = existing.get("canonical_source") or payload.get("canonical_source", "")
        payload["source_refs"] = _unique(list(existing.get("source_refs") or []) + payload["source_refs"])
        payload["evidence_refs"] = _unique(list(existing.get("evidence_refs") or []) + payload["evidence_refs"])
        payload["aliases"] = _unique(list(existing.get("aliases") or []) + payload["aliases"])
        payload["capability_tags"] = _unique(list(existing.get("capability_tags") or []) + payload["capability_tags"])
        payload["project_refs"] = _unique(list(existing.get("project_refs") or []) + payload["project_refs"])
        payload["risk_flags"] = _unique(list(existing.get("risk_flags") or []) + payload["risk_flags"])
        payload["status"] = existing.get("status") or payload["status"]
    path = write_object("system_profile", profile.id, payload)
    return {"saved": True, "kind": "system_profile", "id": profile.id, "path": str(path), "profile": payload}


def _license_allows_open_source(value: str) -> bool:
    lower = value.lower()
    return any(marker in lower for marker in PERMISSIVE_LICENSE_MARKERS)


def _candidate_fit_text(evidence: Dict[str, Any], candidate: Dict[str, Any]) -> str:
    """Return only fields that describe what the candidate is for."""
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    intelligence = candidate.get("intelligence") if isinstance(candidate.get("intelligence"), dict) else {}
    fields: List[Any] = [
        candidate.get("id"),
        candidate.get("title"),
        candidate.get("source_ref"),
        candidate.get("excerpt"),
        evidence.get("summary"),
        metadata.get("description"),
        metadata.get("topics"),
        intelligence.get("strengths"),
        candidate.get("capability_area_refs"),
        candidate.get("tags"),
    ]
    return _flatten(fields).lower()


def _score_candidate(area: CapabilityArea, evidence: Dict[str, Any], candidate: Dict[str, Any]) -> Tuple[int, List[str]]:
    explicit_area_refs = {str(item).strip() for item in candidate.get("capability_area_refs") or [] if str(item).strip()}
    if explicit_area_refs and area.id not in explicit_area_refs:
        return 0, []

    text = _candidate_fit_text(evidence, candidate)
    normalized_text = f" {_normalize_words(text)} "
    tokens = _word_tokens(text)
    title_source_raw = f"{candidate.get('title') or ''} {candidate.get('source_ref') or ''}"
    title_source = f" {_normalize_words(title_source_raw)} "

    def term_present(term: str) -> bool:
        normalized = _normalize_words(term)
        if not normalized:
            return False
        if f" {normalized} " in normalized_text:
            return True
        parts = [part for part in normalized.split() if len(part) > 2]
        return bool(parts) and all(part in tokens for part in parts)

    if any(term_present(term) for term in area.excluded_terms):
        return 0, []
    if area.required_terms and not any(term_present(term) for term in area.required_terms):
        return 0, []

    matched = []
    score = 0
    if area.id in explicit_area_refs:
        score += 30
    for keyword in area.keywords:
        key = _normalize_words(str(keyword).strip())
        if not key:
            continue
        if f" {key} " in normalized_text:
            matched.append(keyword)
            score += 10
            if f" {key} " in title_source:
                score += 10
        else:
            parts = [part for part in key.split() if len(part) > 2]
            part_hits = sum(1 for part in parts if part in tokens)
            required_hits = 1 if len(parts) == 1 else max(2, len(parts) - 1)
            if parts and part_hits >= required_hits:
                matched.append(keyword)
                score += 6

    intelligence = candidate.get("intelligence") if isinstance(candidate.get("intelligence"), dict) else {}
    try:
        score += int(intelligence.get("score") or 0) // 4
    except (TypeError, ValueError):
        pass
    score += SOURCE_TYPE_BONUS.get(str(candidate.get("source_type") or "").lower(), 0)
    score += REUSE_BONUS.get(str(candidate.get("recommended_reuse_tier") or "reference_only"), 0)
    policy = candidate.get("policy") if isinstance(candidate.get("policy"), dict) else {}
    risk_flags = list(policy.get("risk_flags") or evidence.get("risk_flags") or [])
    score -= min(24, len(risk_flags) * 8)
    if policy.get("ok") is False:
        score -= 50
    return score, _unique(matched)


def _best_for(profile: SystemProfile, candidate: Dict[str, Any], matched_keywords: List[str]) -> List[str]:
    labels: List[str] = []
    license_value = profile.license_status
    source_type = profile.system_type.lower()
    reuse_tier = profile.reuse_tier
    if _license_allows_open_source(license_value) or source_type in {"github", "huggingface"}:
        labels.append("open-source evaluation")
    if source_type in {"document", "web"}:
        labels.append("reference research")
    if reuse_tier in {"adapt_pattern", "copy_edit"}:
        labels.append("fast prototype")
    if "local" in _flatten(candidate).lower():
        labels.append("local/offline investigation")
    labels.extend(matched_keywords[:2])
    return _unique(labels)[:4] or ["capability fit review"]


def _why(area: CapabilityArea, score: int, matched_keywords: List[str], candidate: Dict[str, Any]) -> str:
    intelligence = candidate.get("intelligence") if isinstance(candidate.get("intelligence"), dict) else {}
    tier = str(candidate.get("recommended_reuse_tier") or "reference_only")
    pieces = []
    if matched_keywords:
        pieces.append(f"matches {area.name} keywords: {', '.join(matched_keywords[:4])}")
    pieces.append(f"advisory score {score}")
    if intelligence.get("score"):
        pieces.append(f"source-intelligence score {intelligence.get('score')}")
    pieces.append(f"reuse tier {tier}")
    return "; ".join(pieces) + "."


def _when_it_loses(profile: SystemProfile, candidate: Dict[str, Any]) -> str:
    missing = candidate.get("missing_proof") or []
    if profile.security_status != "not_reviewed":
        return "Loses when the project needs low-risk adoption before security review clears the recorded risk flags."
    if profile.reuse_tier == "reference_only":
        return "Loses when the project needs a drop-in implementation rather than a pattern or reference."
    if missing:
        return "Loses until the missing proof is resolved for the target project."
    return "Loses if project constraints favor a narrower, lower-dependency option."


def _proof_level(evidence: Dict[str, Any], candidate: Dict[str, Any]) -> str:
    if evidence.get("trust_tier") in {"system_verified", "operator_verified"}:
        return str(evidence.get("trust_tier"))
    if candidate.get("missing_proof"):
        return "source_candidate_with_missing_proof"
    return "source_candidate_only"


def _context_winners(positions: List[CandidatePosition]) -> Dict[str, str]:
    winners: Dict[str, str] = {}
    if not positions:
        return winners
    winners["overall_first"] = positions[0].system_profile_ref

    def choose(label: str, predicate: Any) -> None:
        for position in positions:
            if predicate(position):
                winners[label] = position.system_profile_ref
                return

    choose("best_open_source", lambda pos: "open-source evaluation" in pos.best_for)
    choose("fastest_prototype", lambda pos: "fast prototype" in pos.best_for or pos.reuse_tier in {"copy_edit", "adapt_pattern"})
    choose("lowest_risk", lambda pos: not pos.risk_flags and pos.security_status == "not_reviewed")
    choose("reference_only", lambda pos: pos.reuse_tier == "reference_only")
    return winners


def build_capability_ranking(
    area: CapabilityArea | Dict[str, Any],
    *,
    max_candidates: int = 3,
    project_ref: str = "",
    minimum_score: int = 20,
) -> Tuple[CapabilityRanking, List[SystemProfile]]:
    area_obj = area if isinstance(area, CapabilityArea) else CapabilityArea(**area)
    best_by_profile: Dict[str, Tuple[int, Dict[str, Any], Dict[str, Any], SystemProfile, List[str]]] = {}
    for item in _source_candidates():
        evidence = item["evidence"]
        if project_ref:
            refs = _unique([str(evidence.get("project_ref") or "")] + list(evidence.get("project_refs") or []))
            if refs and project_ref.lower() not in {ref.lower() for ref in refs}:
                continue
        candidate = item["candidate"]
        score, matched = _score_candidate(area_obj, evidence, candidate)
        if score < minimum_score or not matched:
            continue
        if len(matched) < 2 and score < minimum_score + 20:
            continue
        profile = build_system_profile(evidence, candidate)
        existing = best_by_profile.get(profile.id)
        if existing is None:
            best_by_profile[profile.id] = (score, evidence, candidate, profile, matched)
        else:
            if score > existing[0]:
                merged_profile = _merge_system_profiles(profile, existing[3])
                best_by_profile[profile.id] = (score, evidence, candidate, merged_profile, matched)
            else:
                merged_profile = _merge_system_profiles(existing[3], profile)
                best_by_profile[profile.id] = (existing[0], existing[1], existing[2], merged_profile, existing[4])

    scored = list(best_by_profile.values())
    scored.sort(key=lambda row: (-row[0], row[3].name.lower(), row[3].id))
    positions: List[CandidatePosition] = []
    profiles: List[SystemProfile] = []
    for index, (score, evidence, candidate, profile, matched) in enumerate(scored[:max_candidates], start=1):
        profiles.append(profile)
        positions.append(CandidatePosition(
            rank=index,
            system_profile_ref=profile.id,
            candidate_name=profile.name,
            source_evidence_ref=str(evidence.get("id") or ""),
            score=score,
            best_for=_best_for(profile, candidate, matched),
            why=_why(area_obj, score, matched, candidate),
            when_it_loses=_when_it_loses(profile, candidate),
            proof_level=_proof_level(evidence, candidate),
            freshness=profile.freshness,
            security_status=profile.security_status,
            license_status=profile.license_status,
            reuse_tier=profile.reuse_tier,
            missing_proof=list(candidate.get("missing_proof") or []),
            risk_flags=profile.risk_flags,
            matched_keywords=matched,
        ))

    ranking_id = f"rank-{area_obj.id}-{_digest(now_utc())}"
    evidence_refs = _unique(position.source_evidence_ref for position in positions)
    ranking = CapabilityRanking(
        id=ranking_id,
        capability_area_ref=area_obj.id,
        title=f"{area_obj.name} capability ranking",
        ranked_candidates=[position.to_dict() for position in positions],
        context_winners=_context_winners(positions),
        evidence_refs=evidence_refs,
        refresh_after=_refresh_after(area_obj.freshness_days),
        notes=[
            "Advisory deterministic ranking from saved source candidates.",
            "Does not verify claims, promote evidence, authorize code copy, or replace security/license review.",
        ],
    )
    return ranking, profiles


def save_capability_ranking(ranking: CapabilityRanking, profiles: List[SystemProfile]) -> Dict[str, Any]:
    saved_profiles = [save_system_profile(profile) for profile in profiles]
    payload = ranking.to_dict()
    path = write_object("capability_ranking", ranking.id, payload)
    try:
        area = read_object("capability_area", ranking.capability_area_ref)
    except FileNotFoundError:
        area = {}
    if area:
        refs = _unique(list(area.get("ranking_refs") or []) + [ranking.id])
        area["ranking_refs"] = refs
        area["updated_at"] = now_utc()
        write_object("capability_area", str(area["id"]), area)
    return {
        "saved": True,
        "kind": "capability_ranking",
        "id": ranking.id,
        "path": str(path),
        "ranking": payload,
        "system_profiles": saved_profiles,
    }


def latest_ranking_for_area(area_id: str) -> Dict[str, Any] | None:
    rankings = [
        ranking for ranking in list_objects("capability_ranking")
        if str(ranking.get("capability_area_ref") or "") == area_id
    ]
    if not rankings:
        return None
    rankings.sort(key=lambda item: str(item.get("generated_at") or ""), reverse=True)
    return rankings[0]


def match_capability_areas(text: str, *, limit: int = 3) -> List[Dict[str, Any]]:
    """Return capability areas whose keywords match the supplied text."""
    haystack = str(text or "").lower()
    if not haystack.strip():
        return []
    try:
        areas = list_objects("capability_area")
    except ValueError:
        return []
    matches = []
    for area in areas:
        score = 0
        matched_keywords = []
        for keyword in area.get("keywords") or []:
            key = str(keyword or "").strip().lower()
            if not key:
                continue
            if key in haystack:
                score += 10
                matched_keywords.append(keyword)
                continue
            parts = [part for part in re.split(r"[^a-z0-9]+", key) if len(part) > 2]
            part_hits = sum(1 for part in parts if part in haystack)
            if parts and part_hits >= max(1, len(parts) - 1):
                score += 5
                matched_keywords.append(keyword)
        name = str(area.get("name") or "").lower()
        if name and name in haystack:
            score += 15
        if score > 0:
            matches.append({
                "id": area.get("id"),
                "name": area.get("name"),
                "score": score,
                "matched_keywords": _unique(matched_keywords),
                "area": area,
            })
    matches.sort(key=lambda item: (-int(item["score"]), str(item["id"])))
    return matches[:limit]
