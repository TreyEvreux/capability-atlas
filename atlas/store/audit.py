"""Append-only audit events for governed Atlas actions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import data_dir, ensure_dir
from atlas.schemas.core import now_utc


AUDIT_FILE = data_dir() / "audit" / "audit_log.jsonl"


def append_audit_event(event: Dict[str, Any], *, path: Optional[Path] = None) -> Dict[str, Any]:
    audit_path = path or AUDIT_FILE
    ensure_dir(audit_path.parent)
    payload = dict(event)
    payload.setdefault("at_utc", now_utc())
    with audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return payload


def read_audit_log(*, path: Optional[Path] = None) -> List[Dict[str, Any]]:
    audit_path = path or AUDIT_FILE
    if not audit_path.exists():
        return []
    events: List[Dict[str, Any]] = []
    for line in audit_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events
