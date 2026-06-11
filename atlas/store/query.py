"""Lightweight local query helpers for Atlas P1."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from atlas.store.files import list_objects


SEARCH_KINDS = [
    "capability",
    "claim",
    "evidence",
    "goal",
    "opportunity",
    "decision_packet",
    "source_review",
    "research_brief",
    "system_profile",
    "capability_area",
    "capability_ranking",
    "goal_assembly",
    "relation",
    "project_reality",
    "plan_intent",
    "opportunity_matrix",
]


def _flatten_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        return " ".join(_flatten_text(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(_flatten_text(v) for v in value)
    return str(value)


def object_project_refs(obj: Dict[str, Any]) -> set[str]:
    refs: set[str] = set()
    for key in [
        "project_ref",
        "target_project",
        "project",
        "affected_project",
        "source_project_ref",
    ]:
        value = str(obj.get(key) or "").strip()
        if value and value.lower() != "unknown":
            refs.add(value.lower())
    for key in ["project_refs", "target_projects"]:
        value = obj.get(key)
        if isinstance(value, list):
            refs.update(str(item).strip().lower() for item in value if str(item).strip())
    return refs


def is_global_context(obj: Dict[str, Any]) -> bool:
    scope = str(obj.get("scope") or "").strip().lower()
    return bool(obj.get("global_allowed")) or scope in {"global", "shared", "atlas"}


def in_project_scope(obj: Dict[str, Any], project_ref: str, *, include_global: bool = False) -> bool:
    refs = object_project_refs(obj)
    if project_ref.lower() in refs:
        return True
    return include_global and is_global_context(obj)


def search(
    query: str,
    *,
    kinds: Iterable[str] | None = None,
    limit: int = 20,
    project_ref: str | None = None,
    include_global: bool = False,
) -> List[Dict[str, Any]]:
    terms = [term.lower() for term in query.split() if term.strip()]
    selected = list(kinds or SEARCH_KINDS)
    results: List[Dict[str, Any]] = []
    if not terms:
        return results

    for kind in selected:
        try:
            objects = list_objects(kind)
        except ValueError:
            objects = []
        for obj in objects:
            if project_ref and not in_project_scope(obj, project_ref, include_global=include_global):
                continue
            text = _flatten_text(obj).lower()
            score = sum(text.count(term) for term in terms)
            if score <= 0:
                continue
            results.append({
                "kind": kind,
                "id": obj.get("id") or obj.get(f"{kind}_id"),
                "score": score,
                "title": obj.get("title") or obj.get("name") or obj.get("question") or obj.get("goal") or "",
                "summary": obj.get("summary") or obj.get("statement") or obj.get("reason") or "",
            })

    results.sort(key=lambda row: (-int(row["score"]), str(row["kind"]), str(row["id"])))
    return results[:limit]


def atlas_status() -> Dict[str, Any]:
    counts = {}
    for kind in SEARCH_KINDS:
        try:
            counts[kind] = len(list_objects(kind))
        except ValueError:
            counts[kind] = 0
    source_reviews = list_objects("source_review")
    reuse_tiers: Dict[str, int] = {}
    for review in source_reviews:
        tier = str(review.get("reuse_tier") or "unknown")
        reuse_tiers[tier] = reuse_tiers.get(tier, 0) + 1
    return {
        "counts": counts,
        "reuse_tiers": dict(sorted(reuse_tiers.items())),
    }
