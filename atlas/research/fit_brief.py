"""Research fit briefs and opportunity conversion."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from atlas.store import opportunities

ROUTE_MEMORY_ONLY = "memory_only"
ROUTE_OPPORTUNITY = "opportunity"
ROUTE_SECURITY_REVIEW = "security_review"
ROUTE_SOURCE_REVIEW = "source_review"
ROUTE_PLAN_REVIEW = "plan_review"
ROUTE_DECISION_PACKET = "decision_packet"

VALID_ROUTES = {
    ROUTE_MEMORY_ONLY,
    ROUTE_OPPORTUNITY,
    ROUTE_SECURITY_REVIEW,
    ROUTE_SOURCE_REVIEW,
    ROUTE_PLAN_REVIEW,
    ROUTE_DECISION_PACKET,
}

ROUTES_THAT_ENTER_OPPORTUNITY_STORE = {
    ROUTE_OPPORTUNITY,
    ROUTE_SOURCE_REVIEW,
    ROUTE_PLAN_REVIEW,
    ROUTE_DECISION_PACKET,
}

_SECURITY_TERMS = {
    "credential",
    "cve",
    "exploit",
    "malware",
    "phishing",
    "secret",
    "secrets",
    "security",
    "supply-chain",
    "supply chain",
    "token",
    "vulnerability",
}

_SOURCE_REVIEW_TERMS = {
    "adopt",
    "copy",
    "dependency",
    "framework",
    "library",
    "license",
    "oss",
    "package",
    "repo",
    "reuse",
    "source",
    "tool",
}

_PLAN_TERMS = {
    "change",
    "implement",
    "plan",
    "proposal",
    "refactor",
    "roadmap",
}


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean(value: Any, *, default: str = "", limit: int = 500) -> str:
    text = str(value or "").strip()
    if not text:
        text = default
    return text[:limit]


def _clean_list(values: Any) -> List[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, Iterable):
        values = [values]
    out: List[str] = []
    seen = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def fit_brief_id(source_kind: str, source_ref: str, title: str) -> str:
    basis = "|".join([
        _clean(source_kind, default="research", limit=80),
        _clean(source_ref, default="unknown", limit=300),
        _clean(title, default="untitled", limit=300),
    ])
    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:12]
    return f"fit_{digest}"


def _text_for_routing(brief: Dict[str, Any]) -> str:
    parts = [
        brief.get("title"),
        brief.get("summary"),
        brief.get("why_it_matters"),
        brief.get("capability_fit"),
        brief.get("improves"),
        brief.get("risk_note"),
        brief.get("recommended_decision"),
    ]
    return " ".join(str(part or "").lower() for part in parts)


def recommend_route(brief: Dict[str, Any]) -> Dict[str, str]:
    confidence = str(brief.get("confidence") or "medium").strip().lower()
    evidence_refs = _clean_list(brief.get("evidence_refs"))
    text = _text_for_routing(brief)

    if confidence == "low" or not evidence_refs:
        return {
            "route": ROUTE_MEMORY_ONLY,
            "reason": "Insufficient confidence or evidence; preserve without asking for action.",
        }

    if any(term in text for term in _SECURITY_TERMS):
        return {
            "route": ROUTE_SECURITY_REVIEW,
            "reason": "Security or trust-boundary language detected; route conservatively.",
        }

    if any(term in text for term in _SOURCE_REVIEW_TERMS):
        return {
            "route": ROUTE_SOURCE_REVIEW,
            "reason": "Finding may affect reuse/build/adopt decisions and needs source review.",
        }

    if any(term in text for term in _PLAN_TERMS):
        return {
            "route": ROUTE_PLAN_REVIEW,
            "reason": "Finding may imply a bounded plan change.",
        }

    return {
        "route": ROUTE_OPPORTUNITY,
        "reason": "Finding has enough evidence to become a reviewable opportunity.",
    }


def normalize_fit_brief(payload: Dict[str, Any], *, created_at_utc: Optional[str] = None) -> Dict[str, Any]:
    source_kind = _clean(payload.get("source_kind"), default="research", limit=80)
    source_ref = _clean(
        payload.get("source_ref")
        or payload.get("url")
        or payload.get("record_id"),
        default="unknown",
        limit=500,
    )
    title = _clean(payload.get("title"), default="Untitled research finding", limit=200)
    why = _clean(
        payload.get("why_it_matters") or payload.get("why_matters") or payload.get("reason"),
        default="Potentially relevant to a project or capability decision.",
    )
    capability_fit = _clean(
        payload.get("capability_fit") or payload.get("matrix_fit") or payload.get("fit"),
        default="Unclassified; needs follow-up mapping to project goals.",
    )
    improves = _clean(
        payload.get("improves") or payload.get("improvement_hypothesis"),
        default="May improve a capability or planning decision if inspection confirms fit.",
    )
    evidence = _clean(
        payload.get("evidence"),
        default="Research judgment over captured source metadata.",
    )
    risk_note = _clean(
        payload.get("risk_note") or payload.get("risk_or_trust_boundary") or payload.get("risk"),
        default="External or unverified source; no execution authorized by this brief.",
    )
    decision = _clean(
        payload.get("recommended_decision") or payload.get("decision"),
        default="Review as a bounded research opportunity; no execution authorized.",
    )
    evidence_refs = _clean_list(
        payload.get("evidence_refs")
        or [source_ref, payload.get("url")]
    )
    confidence = str(payload.get("confidence") or "medium").strip().lower()
    if confidence not in {"low", "medium", "high"}:
        confidence = "medium"

    brief = {
        "kind": "research_fit_brief",
        "brief_id": _clean(
            payload.get("brief_id"),
            default=fit_brief_id(source_kind, source_ref, title),
            limit=80,
        ),
        "source_kind": source_kind,
        "source_ref": source_ref,
        "source_url": _clean(payload.get("url"), limit=500),
        "title": title,
        "summary": _clean(payload.get("summary"), default=why, limit=700),
        "why_it_matters": why,
        "capability_fit": capability_fit,
        "improves": improves,
        "evidence": evidence,
        "evidence_refs": evidence_refs,
        "risk_note": risk_note,
        "trust_tier": _clean(payload.get("trust_tier"), default="unverified", limit=80),
        "confidence": confidence,
        "recommended_decision": decision,
        "linked_capability_refs": _clean_list(payload.get("linked_capability_refs")),
        "created_at_utc": created_at_utc or _clean(payload.get("created_at_utc"), default=now_utc(), limit=40),
    }

    route = recommend_route(brief)
    requested_route = str(payload.get("recommended_route") or "").strip()
    if requested_route in VALID_ROUTES:
        route = {
            "route": requested_route,
            "reason": _clean(payload.get("route_reason"), default=route["reason"]),
        }
    brief["recommended_route"] = route["route"]
    brief["route_reason"] = route["reason"]
    return brief


def flag_reason_from_fit_brief(brief: Dict[str, Any]) -> str:
    return (
        f"{brief['why_it_matters'][:220]} | "
        f"fit={brief['capability_fit'][:100]} | "
        f"decision={brief['recommended_decision'][:120]}"
    )[:500]


def format_fit_brief_summary(brief: Dict[str, Any]) -> str:
    return "\n".join([
        f"Finding: {brief['title']}",
        f"Why it matters: {brief['why_it_matters']}",
        f"Capability fit: {brief['capability_fit']}",
        f"Improves: {brief['improves']}",
        f"Evidence: {', '.join(brief.get('evidence_refs', [])) or 'none'}",
        f"Risk: {brief['risk_note']}",
        f"Recommended route: {brief['recommended_route']} ({brief['route_reason']})",
        f"Recommended decision: {brief['recommended_decision']}",
    ])


def to_opportunity(brief: Dict[str, Any], *, now: Optional[str] = None) -> Dict[str, Any]:
    created = now or now_utc()
    return {
        "id": brief["brief_id"],
        "opportunity_id": brief["brief_id"],
        "title": brief["title"],
        "summary": brief["summary"],
        "source_kind": "research",
        "source_ref": brief["source_ref"],
        "source_url": brief.get("source_url", ""),
        "opportunity_type": brief["recommended_route"],
        "why_it_matters": brief["why_it_matters"],
        "capability_fit": brief["capability_fit"],
        "improves": brief["improves"],
        "evidence_refs": brief.get("evidence_refs", []),
        "risk_note": brief["risk_note"],
        "confidence": brief["confidence"],
        "trust_tier": brief["trust_tier"],
        "recommended_decision": brief["recommended_decision"],
        "linked_capability_refs": brief.get("linked_capability_refs", []),
        "route_reason": brief["route_reason"],
        "created_at_utc": created,
        "status": "active",
    }


def upsert_fit_briefs_into_opportunity_store(
    briefs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    candidates = []
    skipped = []
    for brief in briefs:
        route = str(brief.get("recommended_route") or ROUTE_MEMORY_ONLY)
        if route not in ROUTES_THAT_ENTER_OPPORTUNITY_STORE:
            skipped.append({
                "brief_id": brief.get("brief_id"),
                "route": route,
                "reason": brief.get("route_reason") or "Not an opportunity-registry route.",
            })
            continue
        candidates.append(to_opportunity(brief))
    result = opportunities.upsert_opportunities(candidates)
    result["skipped"] = skipped
    return result
