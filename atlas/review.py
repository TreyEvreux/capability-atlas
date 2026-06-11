"""Governed review helpers for Atlas artifacts."""

from __future__ import annotations

from typing import Any, Dict, List

from atlas.store.audit import append_audit_event
from atlas.store.files import list_objects, read_object, write_object


REVIEWABLE_KINDS = {"decision_packet", "opportunity", "source_review", "evidence", "claim", "research_brief"}
REVIEW_STATUSES = {"needs_review", "accepted", "rejected", "deferred", "superseded"}


def review_queue() -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []
    for packet in list_objects("decision_packet"):
        status = str(packet.get("status") or "")
        if status in {"needs_review", "ready_for_review"}:
            items.append({
                "kind": "decision_packet",
                "id": packet.get("id"),
                "status": status,
                "title": packet.get("question"),
                "reason": "decision packet awaits review",
            })
    for opportunity in list_objects("opportunity"):
        status = str(opportunity.get("decision_status") or "")
        if status in {"proposed", "needs_review"}:
            items.append({
                "kind": "opportunity",
                "id": opportunity.get("id"),
                "status": status,
                "title": opportunity.get("title"),
                "reason": "opportunity awaits decision",
            })
    for brief in list_objects("research_brief"):
        status = str(brief.get("status") or "")
        if status in {"needs_review", "ready_for_review", "needs_deeper_research"}:
            items.append({
                "kind": "research_brief",
                "id": brief.get("id"),
                "status": status,
                "title": brief.get("title"),
                "reason": "research brief awaits review",
            })
    for evidence in list_objects("evidence"):
        if evidence.get("trust_tier") == "unverified":
            items.append({
                "kind": "evidence",
                "id": evidence.get("id"),
                "status": "unverified",
                "title": evidence.get("summary"),
                "reason": "evidence is unverified",
            })
    for review in list_objects("source_review"):
        if review.get("reviewed_by") == "Atlas worker":
            items.append({
                "kind": "source_review",
                "id": review.get("id"),
                "status": "worker_review",
                "title": review.get("candidate_for"),
                "reason": "worker-created source review awaits human check",
            })
    return {"total": len(items), "items": sorted(items, key=lambda item: (item["kind"], str(item["id"])))}


def mark_reviewed(
    kind: str,
    object_id: str,
    *,
    status: str,
    reviewed_by: str = "operator",
    reason: str = "",
) -> Dict[str, Any]:
    if kind not in REVIEWABLE_KINDS:
        return {"success": False, "error": f"unsupported review kind: {kind}"}
    if status not in REVIEW_STATUSES:
        return {"success": False, "error": f"unsupported review status: {status}"}

    payload = read_object(kind, object_id)
    if kind == "opportunity":
        payload["decision_status"] = status
    elif kind == "claim" and status == "accepted":
        payload["tier"] = payload.get("tier") or "system_verified"
        payload["review_status"] = status
    elif kind == "evidence" and status == "accepted":
        payload["trust_tier"] = payload.get("trust_tier") or "system_verified"
        payload["review_status"] = status
    else:
        payload["status"] = status

    payload["reviewed_by"] = reviewed_by
    payload["review_reason"] = reason[:1000]
    path = write_object(kind, object_id, payload)
    event = append_audit_event({
        "event": "REVIEW_MARKED",
        "kind": kind,
        "object_id": object_id,
        "status": status,
        "reviewed_by": reviewed_by,
        "reason": reason[:1000],
    })
    return {
        "success": True,
        "kind": kind,
        "id": object_id,
        "status": status,
        "path": str(path),
        "audit_event": event,
    }
