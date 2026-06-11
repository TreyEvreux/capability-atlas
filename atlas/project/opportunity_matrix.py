"""Project-aware opportunity matrix builder."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, Iterable, List, Tuple

from atlas.capabilities.registry import match_capability_areas
from atlas.errors import MissingPlanIntentError, MissingProjectRealityError, MissingSourceCandidatesError
from atlas.schemas.core import OpportunityMatrix, OpportunityMatrixRow
from atlas.store.files import list_objects, read_object, write_object


CAPABILITY_KEYWORDS = {
    "observability": {"observability", "trace", "tracing", "telemetry", "eval", "evaluation", "phoenix", "opentelemetry", "monitor"},
    "security": {"security", "guardrail", "prompt", "injection", "red-team", "red team", "owasp", "pyrit", "promptfoo", "safety"},
    "workflow": {"workflow", "durable", "persistence", "human", "loop", "approval", "langgraph", "temporal", "orchestration"},
    "agents": {"agent", "agents", "worker", "tool", "autonomous", "research"},
    "development_speed": {"dead", "duplicate", "hotspot", "complexity", "test", "coverage", "developer", "speed", "prototype"},
}
STOPWORDS = {
    "about",
    "after",
    "against",
    "already",
    "also",
    "and",
    "any",
    "are",
    "before",
    "can",
    "cannot",
    "could",
    "file",
    "for",
    "from",
    "has",
    "have",
    "into",
    "not",
    "now",
    "one",
    "project",
    "risks",
    "should",
    "source",
    "surface",
    "that",
    "the",
    "then",
    "this",
    "until",
    "with",
}
IMPROVEMENT_TERMS = {
    "agents",
    "development_speed",
    "eval",
    "evaluation",
    "guardrail",
    "observability",
    "persistence",
    "red-team",
    "security",
    "telemetry",
    "tracing",
    "workflow",
}
IMPROVEMENT_LABELS = {
    "development_speed": "development speed",
}
WEAK_GAP_MARKERS = {
    "source:**",
    "synthesized from",
    "health score",
    "overall scanner score",
    "no specific gap extracted",
}


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:12]


def _flatten(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        return " ".join(_flatten(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten(item) for item in value)
    return str(value)


def _tokens(text: str) -> set[str]:
    lowered = text.lower()
    words = {
        word for word in re.findall(r"[a-z0-9][a-z0-9_.+-]{2,}", lowered)
        if word not in STOPWORDS
    }
    for group, terms in CAPABILITY_KEYWORDS.items():
        if any(term in lowered for term in terms):
            words.add(group)
    return words


def _gap_confidence(text: str, source: str) -> str:
    lowered = text.lower()
    if any(marker in lowered for marker in WEAK_GAP_MARKERS):
        return "weak"
    if "[explicit]" in lowered or source == "project_reality":
        return "explicit"
    return "inferred"


def _is_weak_gap(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in WEAK_GAP_MARKERS)


def _latest_object(kind: str, project_ref: str) -> Dict[str, Any]:
    candidates = [
        item for item in list_objects(kind)
        if str(item.get("project_ref") or item.get("target_project") or "").lower() == project_ref.lower()
    ]
    if not candidates:
        if kind == "project_reality":
            raise MissingProjectRealityError(project_ref)
        if kind == "plan_intent":
            raise MissingPlanIntentError(project_ref)
        raise ValueError(f"no {kind} object found for project_ref={project_ref}")
    candidates.sort(key=lambda item: str(item.get("created_at") or item.get("id") or ""), reverse=True)
    return candidates[0]


def _candidate_records(project_ref: str) -> List[Dict[str, Any]]:
    records = []
    for evidence in list_objects("evidence"):
        candidate = evidence.get("source_candidate") or {}
        if not candidate:
            continue
        record_project = str(evidence.get("project_ref") or "").strip()
        if record_project and record_project.lower() != project_ref.lower():
            continue
        records.append({"evidence": evidence, "candidate": candidate})
    return records


def _project_gap_items(project: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    gaps = []
    for finding in project.get("candidate_findings") or []:
        text = " ".join([
            str(finding.get("title") or ""),
            str(finding.get("category") or ""),
            str(finding.get("impact") or ""),
            str(finding.get("recommendation") or ""),
            _flatten(finding.get("evidence") or []),
        ]).strip()
        if text:
            gaps.append({
                "text": text,
                "source": "project_reality",
                "confidence": _gap_confidence(text, "project_reality"),
                "evidence_refs": project.get("evidence_refs") or [project.get("id")],
            })
    for item in (plan.get("known_gaps") or []) + (plan.get("active_goals") or []):
        text = str(item or "").strip()
        if text:
            gaps.append({
                "text": text,
                "source": "plan_intent",
                "confidence": _gap_confidence(text, "plan_intent"),
                "evidence_refs": plan.get("evidence_refs") or plan.get("source_refs") or [plan.get("id")],
            })
    if not gaps:
        gaps.append({
            "text": "No specific gap extracted; run better Inspector or plan-intent intake before using this matrix for decisions.",
            "source": "missing_context",
            "confidence": "weak",
            "evidence_refs": [project.get("id"), plan.get("id")],
        })
    return gaps[:80]


def _candidate_text(record: Dict[str, Any]) -> str:
    candidate = record["candidate"]
    evidence = record["evidence"]
    return " ".join([
        str(candidate.get("title") or ""),
        str(candidate.get("source_ref") or ""),
        str(candidate.get("source_type") or ""),
        str(candidate.get("recommended_reuse_tier") or ""),
        _flatten(candidate.get("metadata") or {}),
        _flatten(candidate.get("intelligence") or {}),
        _flatten(candidate.get("missing_proof") or []),
        str(evidence.get("summary") or ""),
    ])


def _candidate_primary_text(candidate: Dict[str, Any]) -> str:
    return " ".join([
        str(candidate.get("id") or ""),
        str(candidate.get("title") or ""),
        str(candidate.get("source_ref") or ""),
        str(candidate.get("source_type") or ""),
    ]).lower()


def _candidate_primary_labels(candidate: Dict[str, Any]) -> set[str]:
    primary = _candidate_primary_text(candidate)
    labels: set[str] = set()
    if any(term in primary for term in ["phoenix", "opentelemetry", "tracing", "telemetry"]):
        labels.add("observability")
    if any(term in primary for term in ["promptfoo", "pyrit", "owasp", "nemo", "guardrail", "red-team", "red team"]):
        labels.add("security")
    if any(term in primary for term in ["langgraph", "temporal", "workflow", "persistence", "human-in-the-loop"]):
        labels.add("workflow")
    return labels


def _candidate_family(candidate: Dict[str, Any], evidence: Dict[str, Any]) -> str:
    text = f"{_candidate_primary_text(candidate)} {evidence.get('summary') or ''}".lower()
    families = {
        "phoenix": ["phoenix"],
        "pyrit": ["pyrit"],
        "promptfoo": ["promptfoo"],
        "owasp-llm": ["owasp"],
        "nemo-guardrails": ["nemo"],
        "openai-guardrails": ["openai", "guardrail"],
        "openai-tracing": ["openai", "tracing"],
        "langgraph": ["langgraph"],
        "temporal": ["temporal"],
    }
    for family, terms in families.items():
        if all(term in text for term in terms):
            return family
    return re.sub(r"\W+", " ", str(candidate.get("title") or evidence.get("id") or "")).strip().lower()


def _improves_label(overlap: set[str], candidate: Dict[str, Any]) -> str:
    primary = _candidate_primary_text(candidate)
    labels = {token for token in overlap if token in IMPROVEMENT_TERMS}
    if any(term in primary for term in ["phoenix", "opentelemetry", "tracing", "telemetry"]):
        labels.update({"observability", "tracing"})
    if any(term in primary for term in ["promptfoo", "pyrit", "owasp", "nemo", "guardrail", "red-team", "red team"]):
        labels.add("security")
    if any(term in primary for term in ["langgraph", "temporal", "workflow", "persistence", "human-in-the-loop"]):
        labels.add("workflow")
    return ", ".join(IMPROVEMENT_LABELS.get(label, label) for label in sorted(labels)) or "project capability fit"


def _best_gap_match(record: Dict[str, Any], gaps: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], int, set[str]]:
    candidate_tokens = _tokens(_candidate_text(record))
    primary_labels = _candidate_primary_labels(record["candidate"])
    best = gaps[0]
    best_score = -1
    best_overlap: set[str] = set()
    for gap in gaps:
        gap_tokens = _tokens(gap["text"])
        overlap = candidate_tokens & gap_tokens
        score = len(overlap)
        if gap.get("confidence") == "weak" or _is_weak_gap(gap["text"]):
            score -= 3
        if "security" in candidate_tokens and "security" in gap_tokens:
            score += 3
        if "observability" in candidate_tokens and ("observability" in gap_tokens or "agents" in gap_tokens):
            score += 2
        if "workflow" in candidate_tokens and ("workflow" in gap_tokens or "agents" in gap_tokens):
            score += 2
        if "observability" in primary_labels and not ({"observability", "tracing", "agents"} & gap_tokens):
            score -= 4
        if "security" in primary_labels and "security" not in gap_tokens:
            score -= 2
        if "workflow" in primary_labels and not ({"workflow", "approval", "orchestration", "agents"} & gap_tokens):
            score -= 4
        if "security" in gap_tokens and "security" not in primary_labels and primary_labels:
            score -= 3
        if score > best_score:
            best = gap
            best_score = score
            best_overlap = overlap
    return best, best_score, best_overlap


def _impact_score(match_score: int, gap: Dict[str, Any], candidate: Dict[str, Any]) -> int:
    text = f"{gap.get('text', '')} {_candidate_text({'candidate': candidate, 'evidence': {}})}".lower()
    score = 2 + min(4, match_score)
    if any(term in text for term in ["critical", "blocker", "security", "agent", "roadmap", "goal"]):
        score += 2
    if any(term in text for term in ["eval", "tracing", "guardrail", "red-team", "red team", "approval"]):
        score += 1
    return max(1, min(10, score))


def _effort_score(candidate: Dict[str, Any]) -> int:
    text = _flatten(candidate).lower()
    score = 4
    if any(term in text for term in ["temporal", "server", "cloud", "service", "orchestration"]):
        score += 3
    if any(term in text for term in ["langgraph", "workflow", "persistence"]):
        score += 2
    if any(term in text for term in ["phoenix", "opentelemetry", "promptfoo", "pyrit"]):
        score += 1
    if str(candidate.get("recommended_reuse_tier") or "") in {"reference_only", "adapt_pattern"}:
        score += 1
    return max(1, min(10, score))


def _risk_score(candidate: Dict[str, Any], project: Dict[str, Any]) -> int:
    policy = candidate.get("policy") or {}
    metadata = candidate.get("metadata") or {}
    risk_flags = policy.get("risk_flags") or []
    score = 2 + min(4, len(risk_flags))
    license_value = str(metadata.get("license") or "").lower()
    if not license_value or license_value in {"unknown", "noassertion"}:
        score += 2
    if any(flag in str(risk_flags).lower() for flag in ["prompt", "unsafe", "blocked", "credentials"]):
        score += 2
    if project.get("security_posture", {}).get("security_exposure", {}).get("critical"):
        score += 1
    return max(1, min(10, score))


def _confidence(impact: int, risk: int, match_score: int, candidate: Dict[str, Any], plan: Dict[str, Any]) -> float:
    score = 0.35 + min(0.25, match_score * 0.04)
    if candidate.get("intelligence", {}).get("confidence") in {"high", "medium"}:
        score += 0.12
    if candidate.get("metadata", {}).get("license") not in {None, "", "unknown", "NOASSERTION"}:
        score += 0.08
    if plan.get("evidence_refs") or plan.get("source_refs"):
        score += 0.08
    if risk >= 7:
        score -= 0.1
    if impact >= 8:
        score += 0.05
    return round(max(0.1, min(0.95, score)), 2)


def _fit_rationale(candidate_name: str, improves: str, gap: Dict[str, Any], plan_effect: str) -> str:
    confidence = str(gap.get("confidence") or "inferred")
    article = "an" if confidence[:1].lower() in {"a", "e", "i", "o", "u"} else "a"
    if confidence == "weak":
        return (
            f"Weak fit: {candidate_name} appears related to {improves}, but the matched project gap is generic. "
            "Treat this as research-only until a more specific gap is captured."
        )
    return (
        f"{candidate_name} maps to {article} {confidence} {gap.get('source')} gap and is expected to improve {improves}. "
        f"Plan effect: {plan_effect}."
    )


def _plan_effect(candidate: Dict[str, Any], gap: Dict[str, Any], effort: int, risk: int) -> str:
    candidate_text = _candidate_primary_text(candidate)
    text = f"{candidate_text} {gap.get('text', '')}".lower()
    if risk >= 8:
        return "needs_more_research"
    if any(term in candidate_text for term in ["guardrail", "security", "owasp", "promptfoo", "pyrit", "red-team", "red team"]):
        return "adds_required_gate"
    if any(term in candidate_text for term in ["phoenix", "opentelemetry", "tracing", "telemetry", "observability"]):
        return "supports_existing_plan" if effort <= 7 else "changes_plan_sequence"
    if effort >= 8:
        return "warns_against_current_plan"
    if any(term in text for term in ["copy", "replace", "build", "custom"]):
        return "reduces_custom_build"
    if effort <= 5:
        return "supports_existing_plan"
    return "changes_plan_sequence"


def _next_action(candidate_name: str, plan_effect: str) -> str:
    if plan_effect == "adds_required_gate":
        return f"Create a small gated prototype or test harness for {candidate_name}, then review security results before adoption."
    if plan_effect == "warns_against_current_plan":
        return f"Do not replace current architecture with {candidate_name} yet; run a comparison note and define adapter boundaries first."
    if plan_effect == "needs_more_research":
        return f"Resolve license, maintenance, and security proof gaps for {candidate_name} before any prototype."
    return f"Prototype the smallest adapter path for {candidate_name} against the named project gap, then measure before/after usefulness."


def build_opportunity_matrix(
    *,
    project_ref: str,
    project_reality_id: str | None = None,
    plan_intent_id: str | None = None,
    max_rows: int = 8,
) -> OpportunityMatrix:
    project = read_object("project_reality", project_reality_id) if project_reality_id else _latest_object("project_reality", project_ref)
    plan = read_object("plan_intent", plan_intent_id) if plan_intent_id else _latest_object("plan_intent", project_ref)
    gaps = _project_gap_items(project, plan)
    candidate_records = _candidate_records(project_ref)
    if not candidate_records:
        raise MissingSourceCandidatesError(project_ref)

    scored_rows = []
    rejected = []
    for record in candidate_records:
        candidate = record["candidate"]
        evidence = record["evidence"]
        if str(candidate.get("source_type") or "").lower() == "document":
            rejected.append({
                "candidate_ref": evidence.get("id"),
                "candidate_name": str(candidate.get("title") or evidence.get("summary") or "Local document"),
                "reason": "Local document evidence is treated as plan/context, not an adoption candidate.",
            })
            continue
        redirect_text = f"{candidate.get('title') or ''} {candidate.get('excerpt') or ''}".lower()
        if "redirecting" in redirect_text and len(_tokens(redirect_text)) <= 2:
            rejected.append({
                "candidate_ref": evidence.get("id"),
                "candidate_name": str(candidate.get("source_ref") or candidate.get("title") or evidence.get("summary") or "Redirect-only source"),
                "reason": "Redirect-only source content is too weak for ranked adoption guidance.",
            })
            continue
        gap, match_score, overlap = _best_gap_match(record, gaps)
        name = str(candidate.get("title") or evidence.get("summary") or candidate.get("source_ref") or "Candidate").strip()
        impact = _impact_score(match_score, gap, candidate)
        effort = _effort_score(candidate)
        risk = _risk_score(candidate, project)
        confidence = _confidence(impact, risk, match_score, candidate, plan)
        if match_score <= 0 and impact < 5:
            rejected.append({
                "candidate_ref": evidence.get("id"),
                "candidate_name": name,
                "reason": "No meaningful overlap with extracted project reality or plan intent.",
            })
            continue
        effect = _plan_effect(candidate, gap, effort, risk)
        improves = _improves_label(overlap, candidate)
        capability_area_refs = [
            str(item["id"])
            for item in match_capability_areas(
                " ".join([name, improves, str(gap.get("text") or ""), _candidate_text(record)]),
                limit=3,
            )
            if item.get("id")
        ]
        missing_proof = list(candidate.get("missing_proof") or [])
        if not missing_proof:
            missing_proof = [
                "Run a project-local prototype or review before treating this fit as verified.",
                "Confirm license, maintenance, and security posture for the exact adoption surface.",
            ]
        row = OpportunityMatrixRow(
            rank=0,
            candidate_ref=str(evidence.get("id")),
            candidate_name=name,
            target_project=project_ref,
            project_gap=str(gap.get("text") or "unknown project gap")[:500],
            improves=improves,
            impact_score=impact,
            effort_score=effort,
            risk_score=risk,
            confidence=confidence,
            reuse_tier=str(candidate.get("recommended_reuse_tier") or "reference_only"),
            plan_effect=effect,
            recommended_next_action=_next_action(name, effect),
            validation_plan="Measure the prototype against the named gap, record before/after evidence, and promote only reviewed claims.",
            fit_rationale=_fit_rationale(name, improves, gap, effect),
            gap_confidence=str(gap.get("confidence") or "inferred"),
            capability_area_refs=capability_area_refs,
            missing_proof=missing_proof[:6],
            plan_goal_refs=[plan.get("id")] + list(plan.get("evidence_refs") or [])[:4],
            project_evidence_refs=[project.get("id")] + list(project.get("evidence_refs") or [])[:4],
            plan_evidence_refs=list(plan.get("evidence_refs") or plan.get("source_refs") or [plan.get("id")])[:6],
            research_evidence_refs=[str(evidence.get("id"))],
            security_notes="; ".join(str(flag) for flag in (candidate.get("policy") or {}).get("risk_flags") or []) or "No adapter risk flags recorded.",
            license_notes=str((candidate.get("metadata") or {}).get("license") or "unknown"),
            status="needs_review",
        ).to_dict()
        scored_rows.append(row)

    scored_rows.sort(key=lambda row: (
        -int(row["impact_score"]),
        int(row["effort_score"]) + int(row["risk_score"]),
        -float(row["confidence"]),
        str(row["candidate_ref"]),
    ))
    rows = []
    seen_names = set()
    for row in scored_rows:
        source_evidence = read_object("evidence", row["candidate_ref"])
        dedupe_key = _candidate_family(source_evidence.get("source_candidate") or {}, source_evidence)
        if dedupe_key in seen_names:
            continue
        seen_names.add(dedupe_key)
        row["rank"] = len(rows) + 1
        rows.append(row)
        if len(rows) >= max_rows:
            break
    if not rows:
        raise ValueError("no opportunity rows could be generated from current evidence")

    matrix = OpportunityMatrix(
        id=f"matrix-{project_ref.lower().replace(' ', '-')}-{_digest(project.get('id', ''), plan.get('id', ''), str(len(rows)))}",
        title=f"{project_ref} Project Reality Opportunity Matrix",
        target_project=project_ref,
        project_reality_ref=str(project.get("id")),
        plan_intent_ref=str(plan.get("id")),
        rows=rows,
        summary=(
            f"Ranked {len(rows)} candidate opportunities by fit against current project reality, "
            "plan intent, source posture, risk, and proof gaps."
        ),
        assumptions=[
            "Scores are advisory and deterministic; they do not promote generated claims.",
            "Inspector scanner findings remain candidate findings until reviewed.",
            "Plan docs represent intent, not implementation proof.",
        ],
        rejected_candidates=rejected[:20],
    )
    return matrix


def save_opportunity_matrix(matrix: OpportunityMatrix) -> Dict[str, Any]:
    path = write_object("opportunity_matrix", matrix.id, matrix.to_dict())
    return {"id": matrix.id, "path": str(path), "matrix": matrix.to_dict()}
