"""Compare source candidates conservatively."""

from __future__ import annotations

from typing import Any, Dict, List


def _candidate_score(candidate: Dict[str, Any]) -> int:
    intelligence = candidate.get("intelligence") or {}
    if intelligence.get("score") is not None:
        try:
            return int(intelligence["score"])
        except (TypeError, ValueError):
            pass
    score = 0
    policy = candidate.get("policy") or {}
    if policy.get("ok"):
        score += 3
    if candidate.get("recommended_reuse_tier") in {"full_copy", "copy_edit", "adapt_pattern"}:
        score += 2
    if not candidate.get("missing_proof"):
        score += 2
    if candidate.get("metadata", {}).get("license") not in {None, "", "unknown"}:
        score += 1
    if candidate.get("policy", {}).get("risk_flags"):
        score -= 2
    return score


def compare_candidates(candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    ranked = [
        {
            "id": candidate.get("id"),
            "title": candidate.get("title"),
            "source_type": candidate.get("source_type"),
            "source_ref": candidate.get("source_ref"),
            "score": _candidate_score(candidate),
            "confidence": (candidate.get("intelligence") or {}).get("confidence", "unknown"),
            "recommended_reuse_tier": candidate.get("recommended_reuse_tier"),
            "missing_proof": candidate.get("missing_proof") or [],
            "risk_flags": (candidate.get("policy") or {}).get("risk_flags") or [],
            "strengths": (candidate.get("intelligence") or {}).get("strengths", []),
            "weaknesses": (candidate.get("intelligence") or {}).get("weaknesses", []),
            "next_actions": (candidate.get("intelligence") or {}).get("next_actions", []),
        }
        for candidate in candidates
    ]
    ranked.sort(key=lambda item: (-int(item["score"]), str(item.get("id"))))
    contradictions = []
    if any(item["risk_flags"] for item in ranked) and any(not item["risk_flags"] for item in ranked):
        contradictions.append("Candidates disagree on policy/risk posture; review source quality before ranking as actionable.")
    return {
        "total": len(candidates),
        "ranked": ranked,
        "contradictions": contradictions,
        "rule": "Comparison is advisory. Low-proof options cannot become verified without source review and promotion.",
    }
