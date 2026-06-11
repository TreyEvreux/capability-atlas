"""JSON file helpers for Atlas truth objects."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from atlas.paths import data_dir, ensure_dir
from atlas.security.object_ids import validate_object_id


KIND_DIRS = {
    "capability": data_dir() / "capabilities",
    "claim": data_dir() / "claims",
    "evidence": data_dir() / "evidence",
    "goal": data_dir() / "goals",
    "opportunity": data_dir() / "opportunities",
    "decision_packet": data_dir() / "decision_packets",
    "source_review": data_dir() / "source_reviews",
    "research_brief": data_dir() / "research_briefs",
    "system_profile": data_dir() / "system_profiles",
    "capability_area": data_dir() / "capability_areas",
    "capability_ranking": data_dir() / "capability_rankings",
    "goal_assembly": data_dir() / "goal_assemblies",
    "relation": data_dir() / "relations",
    "project_reality": data_dir() / "project_reality",
    "plan_intent": data_dir() / "plan_intents",
    "opportunity_matrix": data_dir() / "opportunity_matrices",
}


def write_object(kind: str, object_id: str, payload: Dict[str, Any]) -> Path:
    if kind not in KIND_DIRS:
        raise ValueError(f"unknown object kind: {kind}")
    safe_id = validate_object_id(object_id)
    directory = ensure_dir(KIND_DIRS[kind])
    path = directory / f"{safe_id}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_object(kind: str, object_id: str) -> Dict[str, Any]:
    if kind not in KIND_DIRS:
        raise ValueError(f"unknown object kind: {kind}")
    safe_id = validate_object_id(object_id)
    path = KIND_DIRS[kind] / f"{safe_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def list_objects(kind: str) -> List[Dict[str, Any]]:
    if kind not in KIND_DIRS:
        raise ValueError(f"unknown object kind: {kind}")
    directory = KIND_DIRS[kind]
    if not directory.exists():
        return []
    objects = []
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("_") or path.name in {"opportunities.json"}:
            continue
        try:
            objects.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return objects


def write_many(kind: str, objects: Iterable[Dict[str, Any]]) -> List[Path]:
    paths = []
    for obj in objects:
        object_id = str(obj.get("id") or obj.get(f"{kind}_id") or "").strip()
        if not object_id:
            raise ValueError(f"{kind} object missing id")
        paths.append(write_object(kind, validate_object_id(object_id), obj))
    return paths
