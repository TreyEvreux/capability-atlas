"""Approved URL research adapter."""

from __future__ import annotations

from urllib.parse import urlparse
from typing import List

from atlas.research.adapters.base import SourceCandidate, candidate_id
from atlas.research.source_fetch import fetch_url
from atlas.security.url_policy import validate_external_url


def fetch_approved_url(url: str, *, approved_domains: List[str]) -> dict:
    parsed = urlparse(url)
    domain = (parsed.hostname or "").lower()
    approved = {item.lower() for item in approved_domains}
    if domain not in approved:
        return SourceCandidate(
            id=candidate_id(url),
            source_type="web",
            source_ref=url,
            title="Blocked unapproved web source",
            policy={"ok": False, "risk_flags": ["domain_not_approved"], "approved_domains": sorted(approved)},
            missing_proof=["Domain is not in the approved-domain list."],
        ).to_dict()

    policy = validate_external_url(url)
    if not policy.ok:
        return SourceCandidate(
            id=candidate_id(url),
            source_type="web",
            source_ref=url,
            title="Blocked web source",
            policy={"ok": False, "risk_flags": policy.risk_flags, "error": policy.error},
            missing_proof=["URL policy blocked this source."],
        ).to_dict()

    fetched = fetch_url(url)
    return SourceCandidate(
        id=candidate_id(url),
        source_type="web",
        source_ref=url,
        title=fetched.title or url,
        excerpt=fetched.excerpt,
        metadata={
            "status": fetched.status,
            "content_type": fetched.content_type,
            "bytes_read": fetched.bytes_read,
        },
        policy={"ok": fetched.ok, **fetched.security},
        recommended_reuse_tier="reference_only",
        missing_proof=["License, maintenance, and implementation fit are not reviewed."],
    ).to_dict()
