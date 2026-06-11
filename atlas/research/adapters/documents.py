"""Local document adapter for explicit files."""

from __future__ import annotations

from pathlib import Path

from atlas.ingest.local_docs import ALLOWED_EXTENSIONS, MAX_FILE_BYTES
from atlas.research.adapters.base import SourceCandidate, candidate_id


def inspect_document(path: str) -> dict:
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists() or not file_path.is_file():
        return SourceCandidate(
            id=candidate_id(str(file_path)),
            source_type="document",
            source_ref=str(file_path),
            title="Missing document",
            policy={"ok": False, "risk_flags": ["missing_file"]},
            missing_proof=["Document file does not exist."],
        ).to_dict()
    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return SourceCandidate(
            id=candidate_id(str(file_path)),
            source_type="document",
            source_ref=str(file_path),
            title=file_path.name,
            policy={"ok": False, "risk_flags": ["unsupported_extension"]},
            missing_proof=["Document extension is not approved for local-doc ingestion."],
        ).to_dict()
    size = file_path.stat().st_size
    if size > MAX_FILE_BYTES:
        return SourceCandidate(
            id=candidate_id(str(file_path)),
            source_type="document",
            source_ref=str(file_path),
            title=file_path.name,
            policy={"ok": False, "risk_flags": ["file_too_large"], "bytes": size},
            missing_proof=["Document exceeds local-doc ingestion byte cap."],
        ).to_dict()
    text = file_path.read_text(encoding="utf-8", errors="ignore")
    return SourceCandidate(
        id=candidate_id(str(file_path)),
        source_type="document",
        source_ref=str(file_path),
        title=file_path.name,
        excerpt=text[:1000],
        metadata={"bytes": size, "extension": file_path.suffix.lower()},
        policy={"ok": True, "risk_flags": []},
        recommended_reuse_tier="reference_only",
        missing_proof=["Document claims are unverified until reviewed and promoted."],
    ).to_dict()
