"""Goal/proof graph summaries."""

from __future__ import annotations

from typing import Any, Dict

from atlas.store.relations import find_relations


def relation_summary(kind: str, object_id: str) -> Dict[str, Any]:
    relations = find_relations(object_kind=kind, object_id=object_id)
    by_relation: Dict[str, int] = {}
    for item in relations:
        relation = str(item.get("relation") or "unknown")
        by_relation[relation] = by_relation.get(relation, 0) + 1
    return {
        "kind": kind,
        "id": object_id,
        "total": len(relations),
        "by_relation": dict(sorted(by_relation.items())),
        "relations": relations,
    }
