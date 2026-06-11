"""Relation helpers for the Atlas goal/proof graph."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from atlas.schemas.core import Relation
from atlas.security.object_ids import validate_object_id
from atlas.store.files import list_objects, write_object


VALID_RELATIONS = {
    "satisfies_goal",
    "improves_goal",
    "unblocks_goal",
    "supports_claim",
    "contradicts_claim",
    "reuse_candidate_for",
    "depends_on",
    "mechanically_proven_by",
    "requires_research",
}


def relation_id(from_kind: str, from_id: str, relation: str, to_kind: str, to_id: str) -> str:
    basis = "|".join([from_kind, from_id, relation, to_kind, to_id])
    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:12]
    safe_relation = relation.replace("_", "-")
    return f"rel-{safe_relation}-{digest}"


def upsert_relation(
    *,
    from_kind: str,
    from_id: str,
    relation: str,
    to_kind: str,
    to_id: str,
    evidence_refs: Optional[List[str]] = None,
    claim_refs: Optional[List[str]] = None,
    confidence: str = "unknown",
    status: str = "proposed",
) -> Dict[str, Any]:
    if relation not in VALID_RELATIONS:
        raise ValueError(f"unsupported relation: {relation}")
    safe_from_id = validate_object_id(from_id)
    safe_to_id = validate_object_id(to_id)
    rel = Relation(
        id=relation_id(from_kind, safe_from_id, relation, to_kind, safe_to_id),
        from_kind=from_kind,
        from_id=safe_from_id,
        relation=relation,
        to_kind=to_kind,
        to_id=safe_to_id,
        evidence_refs=evidence_refs or [],
        claim_refs=claim_refs or [],
        confidence=confidence,
        status=status,
    )
    payload = rel.to_dict()
    write_object("relation", rel.id, payload)
    return payload


def find_relations(
    *,
    object_kind: Optional[str] = None,
    object_id: Optional[str] = None,
    relation: Optional[str] = None,
) -> List[Dict[str, Any]]:
    relations = list_objects("relation")
    if relation:
        relations = [item for item in relations if item.get("relation") == relation]
    if object_kind and object_id:
        safe_id = validate_object_id(object_id)
        relations = [
            item for item in relations
            if (
                item.get("from_kind") == object_kind
                and item.get("from_id") == safe_id
            )
            or (
                item.get("to_kind") == object_kind
                and item.get("to_id") == safe_id
            )
        ]
    return sorted(relations, key=lambda item: str(item.get("id")))
