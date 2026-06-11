"""Shared adapter types."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


def candidate_id(source_ref: str) -> str:
    digest = hashlib.sha256(source_ref.encode("utf-8")).hexdigest()[:12]
    return f"cand-{digest}"


@dataclass
class SourceCandidate:
    id: str
    source_type: str
    source_ref: str
    title: str
    excerpt: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    policy: Dict[str, Any] = field(default_factory=dict)
    intelligence: Dict[str, Any] = field(default_factory=dict)
    recommended_reuse_tier: str = "reference_only"
    missing_proof: List[str] = field(default_factory=list)
    forbidden_actions: List[str] = field(default_factory=lambda: ["execute_code", "install_package", "mutate_project"])

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
