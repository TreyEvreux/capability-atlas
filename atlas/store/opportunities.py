"""File-backed opportunity store."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import data_dir, ensure_dir


OPPORTUNITY_DIR = data_dir() / "opportunities"
OPPORTUNITY_FILE = OPPORTUNITY_DIR / "opportunities.json"


def empty_registry_payload() -> Dict[str, Any]:
    return {
        "version": 1,
        "updated_at_utc": None,
        "opportunities": [],
    }


def load_opportunities(path: Optional[Path] = None) -> Dict[str, Any]:
    registry_path = path or OPPORTUNITY_FILE
    if not registry_path.exists():
        return empty_registry_payload()

    try:
        payload = json.loads(registry_path.read_text(encoding="utf-8"))
    except Exception:
        return empty_registry_payload()

    if isinstance(payload, list):
        return {
            "version": 1,
            "updated_at_utc": None,
            "opportunities": payload,
        }

    if isinstance(payload, dict):
        opportunities = payload.get("opportunities")
        if opportunities is None:
            opportunities = payload.get("briefs")
        return {
            "version": int(payload.get("version", 1) or 1),
            "updated_at_utc": payload.get("updated_at_utc"),
            "opportunities": opportunities if isinstance(opportunities, list) else [],
        }

    return empty_registry_payload()


def save_opportunities(payload: Dict[str, Any], path: Optional[Path] = None) -> str:
    registry_path = path or OPPORTUNITY_FILE
    ensure_dir(registry_path.parent)
    stable_payload = {
        "version": int(payload.get("version", 1) or 1),
        "updated_at_utc": payload.get("updated_at_utc"),
        "opportunities": sorted(
            [item for item in payload.get("opportunities", []) if isinstance(item, dict)],
            key=lambda item: str(item.get("opportunity_id") or item.get("id") or ""),
        ),
    }
    registry_path.write_text(
        json.dumps(stable_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return str(registry_path)


def upsert_opportunities(items: List[Dict[str, Any]], *, path: Optional[Path] = None) -> Dict[str, Any]:
    registry = load_opportunities(path)
    existing = {
        str(item.get("opportunity_id") or item.get("id")): item
        for item in registry.get("opportunities", [])
        if item.get("opportunity_id") or item.get("id")
    }
    upserted = 0
    for item in items:
        item_id = str(item.get("opportunity_id") or item.get("id") or "").strip()
        if not item_id:
            continue
        existing[item_id] = item
        upserted += 1
    registry["opportunities"] = list(existing.values())
    save_opportunities(registry, path)
    return {"upserted": upserted, "total": len(existing)}
