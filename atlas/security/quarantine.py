"""Quarantine metadata for external source candidates."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from atlas.paths import data_dir, ensure_dir
from atlas.schemas.core import now_utc
from atlas.security.url_policy import validate_external_url


QUARANTINE_DIR = data_dir() / "quarantine"
SOURCE_CANDIDATE_FILE = QUARANTINE_DIR / "source_candidates.jsonl"


def _candidate_id(source_ref: str) -> str:
    digest = hashlib.sha256(source_ref.encode("utf-8")).hexdigest()[:12]
    return f"qsrc-{digest}"


def record_source_candidate(source_ref: str, *, reason: str = "", source_type: str = "url") -> Dict[str, Any]:
    policy_result = validate_external_url(source_ref) if source_type == "url" else None
    policy = (
        {
            "ok": policy_result.ok,
            "normalized_url": policy_result.normalized_url,
            "risk_flags": policy_result.risk_flags,
            "error": policy_result.error,
        }
        if policy_result
        else {"ok": False, "risk_flags": ["manual_review_required"]}
    )
    payload = {
        "id": _candidate_id(source_ref),
        "source_ref": source_ref,
        "source_type": source_type,
        "reason": reason[:1000],
        "recorded_at": now_utc(),
        "policy": policy,
        "status": "quarantined",
        "allowed_actions": ["metadata_review", "source_review"],
        "forbidden_actions": ["execute_code", "install_package", "mutate_project"],
    }
    ensure_dir(SOURCE_CANDIDATE_FILE.parent)
    with SOURCE_CANDIDATE_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return payload


def list_source_candidates() -> List[Dict[str, Any]]:
    if not SOURCE_CANDIDATE_FILE.exists():
        return []
    out = []
    for line in SOURCE_CANDIDATE_FILE.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
