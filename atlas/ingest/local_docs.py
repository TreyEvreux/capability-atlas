"""Local document ingestion as untrusted/reviewable evidence."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

from atlas.research.safety import security_grade_for_text
from atlas.schemas.core import Evidence
from atlas.store.evidence_ledger import append_ledger_record
from atlas.store.files import write_object


ALLOWED_EXTENSIONS = {".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".toml"}
MAX_FILE_BYTES = 256 * 1024


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")[:56] or "local-doc"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return f"ev-local-{cleaned}-{digest}"


def _iter_docs(path: Path, *, recursive: bool) -> Iterable[Path]:
    if path.is_file():
        yield path
        return
    pattern = "**/*" if recursive else "*"
    for item in sorted(path.glob(pattern)):
        if item.is_file():
            yield item


def ingest_local_docs(
    path: str,
    *,
    project_ref: str = "",
    trust_tier: str = "unverified",
    recursive: bool = False,
    max_files: int = 25,
) -> Dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.exists():
        return {"success": False, "error": "path does not exist", "path": str(root)}
    if trust_tier not in {"unverified", "system_verified", "operator_verified"}:
        return {"success": False, "error": f"unsupported trust tier: {trust_tier}"}

    ingested: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for candidate in _iter_docs(root, recursive=recursive):
        if len(ingested) >= max_files:
            skipped.append({"path": str(candidate), "reason": "max_files reached"})
            continue
        if candidate.suffix.lower() not in ALLOWED_EXTENSIONS:
            skipped.append({"path": str(candidate), "reason": "unsupported extension"})
            continue
        size = candidate.stat().st_size
        if size > MAX_FILE_BYTES:
            skipped.append({"path": str(candidate), "reason": "file too large", "bytes": size})
            continue
        raw = candidate.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        text = re.sub(r"\s+", " ", text).strip()
        security = security_grade_for_text(text)
        effective_trust_tier = trust_tier
        if security.get("risk_flags"):
            effective_trust_tier = "unverified"
        evidence = Evidence(
            id=_slug(str(candidate)),
            source_type="local_doc",
            source_ref=str(candidate),
            summary=text[:500] or candidate.name,
            content_hash=hashlib.sha256(raw).hexdigest(),
            trust_tier=effective_trust_tier,
            risk_flags=list(security.get("risk_flags", [])),
            notes=f"project_ref={project_ref}; bytes={size}; requested_trust_tier={trust_tier}; security={security}",
        )
        payload = evidence.to_dict()
        payload["project_ref"] = project_ref
        payload["ingest"] = {
            "extension": candidate.suffix.lower(),
            "bytes": size,
            "security": security,
        }
        write_object("evidence", evidence.id, payload)
        append_ledger_record(payload)
        ingested.append({"id": evidence.id, "path": str(candidate), "risk_flags": evidence.risk_flags})

    return {
        "success": True,
        "root": str(root),
        "recursive": recursive,
        "trust_tier": trust_tier,
        "project_ref": project_ref,
        "ingested": ingested,
        "skipped": skipped,
        "counts": {"ingested": len(ingested), "skipped": len(skipped)},
    }
