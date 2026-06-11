"""Governed promotion for evidence and claims."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.schemas.core import now_utc
from atlas.store.audit import append_audit_event
from atlas.store.files import list_objects, read_object, write_object


PROMOTION_TIERS = {"system_verified", "operator_verified"}
PROMOTABLE_KINDS = {"evidence", "claim"}


def promotion_candidates() -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []
    for evidence in list_objects("evidence"):
        if evidence.get("trust_tier") == "unverified":
            items.append({
                "kind": "evidence",
                "id": evidence.get("id"),
                "title": evidence.get("summary"),
                "current_tier": evidence.get("trust_tier"),
                "reason": "evidence is unverified",
            })
    for claim in list_objects("claim"):
        if claim.get("tier") == "unverified":
            items.append({
                "kind": "claim",
                "id": claim.get("id"),
                "title": claim.get("statement"),
                "current_tier": claim.get("tier"),
                "reason": "claim is unverified",
            })
    return {"total": len(items), "items": sorted(items, key=lambda item: (item["kind"], str(item["id"])))}


def _trusted_evidence_refs(claim: Dict[str, Any]) -> Dict[str, Any]:
    refs = list(claim.get("evidence_refs") or [])
    if not refs:
        return {"ok": False, "error": "claim has no evidence_refs"}
    missing: List[str] = []
    untrusted: List[str] = []
    for evidence_id in refs:
        try:
            evidence = read_object("evidence", str(evidence_id))
        except FileNotFoundError:
            missing.append(str(evidence_id))
            continue
        if evidence.get("trust_tier") not in PROMOTION_TIERS:
            untrusted.append(str(evidence_id))
    if missing:
        return {"ok": False, "error": "claim references missing evidence", "missing": missing}
    if untrusted:
        return {"ok": False, "error": "claim references untrusted evidence", "untrusted": untrusted}
    return {"ok": True}


def _forecast_requirements(claim: Dict[str, Any]) -> Dict[str, Any]:
    if claim.get("claim_type") != "forecast":
        return {"ok": True}
    missing: List[str] = []
    if not claim.get("baseline"):
        missing.append("baseline")
    if not claim.get("assumptions"):
        missing.append("assumptions")
    if not claim.get("method"):
        missing.append("method")
    if not claim.get("validation_plan"):
        missing.append("validation_plan")
    if missing:
        return {"ok": False, "error": "forecast claim is missing required promotion fields", "missing": missing}
    return {"ok": True}


def promote_evidence(
    evidence_id: str,
    *,
    tier: str,
    promoted_by: str = "operator",
    reason: str = "",
) -> Dict[str, Any]:
    if tier not in PROMOTION_TIERS:
        return {"success": False, "error": f"unsupported promotion tier: {tier}"}
    evidence = read_object("evidence", evidence_id)
    evidence["trust_tier"] = tier
    evidence["verified_by"] = promoted_by
    evidence["verified_date"] = now_utc()[:10]
    evidence["promotion_reason"] = reason[:1000]
    path = write_object("evidence", evidence_id, evidence)
    event = append_audit_event({
        "event": "EVIDENCE_PROMOTED",
        "kind": "evidence",
        "object_id": evidence_id,
        "tier": tier,
        "promoted_by": promoted_by,
        "reason": reason[:1000],
    })
    return {"success": True, "kind": "evidence", "id": evidence_id, "tier": tier, "path": str(path), "audit_event": event}


def promote_claim(
    claim_id: str,
    *,
    tier: str,
    promoted_by: str = "operator",
    reason: str = "",
    confidence: str | None = None,
    freshness: str = "current",
) -> Dict[str, Any]:
    if tier not in PROMOTION_TIERS:
        return {"success": False, "error": f"unsupported promotion tier: {tier}"}
    claim = read_object("claim", claim_id)
    evidence_check = _trusted_evidence_refs(claim)
    if not evidence_check.get("ok"):
        return {"success": False, "claim_id": claim_id, **evidence_check}
    forecast_check = _forecast_requirements(claim)
    if not forecast_check.get("ok"):
        return {"success": False, "claim_id": claim_id, **forecast_check}

    claim["tier"] = tier
    claim["verified_by"] = promoted_by
    claim["verified_date"] = now_utc()[:10]
    claim["freshness"] = freshness
    claim["promotion_reason"] = reason[:1000]
    if confidence:
        claim["confidence"] = confidence
    path = write_object("claim", claim_id, claim)
    event = append_audit_event({
        "event": "CLAIM_PROMOTED",
        "kind": "claim",
        "object_id": claim_id,
        "tier": tier,
        "promoted_by": promoted_by,
        "reason": reason[:1000],
        "evidence_refs": claim.get("evidence_refs", []),
    })
    return {"success": True, "kind": "claim", "id": claim_id, "tier": tier, "path": str(path), "audit_event": event}
