"""Append-only evidence ledger."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.paths import data_dir, ensure_dir
from atlas.schemas.core import now_utc


LEDGER_FILE = data_dir() / "evidence" / "evidence_ledger.jsonl"


def append_ledger_record(record: Dict[str, Any], *, path: Optional[Path] = None) -> Dict[str, Any]:
    ledger_path = path or LEDGER_FILE
    ensure_dir(ledger_path.parent)
    payload = dict(record)
    payload.setdefault("ledgered_at", now_utc())
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return payload


def read_ledger(*, path: Optional[Path] = None) -> List[Dict[str, Any]]:
    ledger_path = path or LEDGER_FILE
    if not ledger_path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows
