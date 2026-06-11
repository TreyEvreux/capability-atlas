"""Core Atlas schemas.

These dataclasses intentionally stay small for P0. They are structured enough to
write/read stable JSON while leaving room for later validation libraries.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Capability:
    id: str
    name: str
    kind: str
    category: str
    summary: str
    source_ref: str
    status: str = "candidate"
    trust_tier: str = "unverified"
    project_refs: List[str] = field(default_factory=list)
    claim_refs: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    last_reverified: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Evidence:
    id: str
    source_type: str
    source_ref: str
    summary: str
    captured_at: str = field(default_factory=now_utc)
    content_hash: str = "unknown"
    trust_tier: str = "unverified"
    risk_flags: List[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Claim:
    id: str
    subject_ref: str
    claim_type: str
    statement: str
    tier: str = "unverified"
    confidence: str = "unknown"
    evidence_refs: List[str] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)
    baseline: str = ""
    method: str = ""
    validation_plan: str = ""
    verified_by: str = "unverified"
    verified_date: str = ""
    freshness: str = "unknown"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ProjectGoal:
    id: str
    project: str
    goal: str
    source_ref: str
    success_metric: str = ""
    constraints: List[str] = field(default_factory=list)
    status: str = "planned"
    needed_capabilities: List[str] = field(default_factory=list)
    claim_refs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SourceReview:
    id: str
    source: str
    candidate_for: str
    reuse_tier: str
    security_grade: str
    license_grade: str
    fit_grade: str
    coupling_grade: str
    decision: str
    reason: str
    copy_surface: Dict[str, List[str]] = field(default_factory=lambda: {"files": [], "functions": []})
    required_cleanup: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    reviewed_by: str = "Codex"
    reviewed_at: str = field(default_factory=lambda: now_utc()[:10])

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Opportunity:
    id: str
    title: str
    project: str
    opportunity_type: str
    expected_benefit: Dict[str, Any]
    recommended_next_action: str
    linked_goal_refs: List[str] = field(default_factory=list)
    linked_capability_refs: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    claim_refs: List[str] = field(default_factory=list)
    decision_status: str = "proposed"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DecisionPacket:
    id: str
    question: str
    options: List[str]
    recommendation: str
    confidence: str
    next_action: str
    key_evidence: List[str] = field(default_factory=list)
    key_unknowns: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    expected_benefit: str = ""
    validation_plan: str = ""
    source_review_refs: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    status: str = "draft"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchBriefV2:
    id: str
    title: str
    finding: str
    affected_project: str
    linked_goal_refs: List[str] = field(default_factory=list)
    linked_capability_refs: List[str] = field(default_factory=list)
    source_refs: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    source_review_refs: List[str] = field(default_factory=list)
    benefit_hypothesis: str = ""
    benefit_type: str = "unknown"
    benefit_status: str = "hypothesis"
    baseline: str = ""
    assumptions: List[str] = field(default_factory=list)
    benefit_method: str = ""
    confidence: str = "unknown"
    evidence_quality: str = "unknown"
    security_status: str = "unknown"
    license_status: str = "unknown"
    reuse_tier: str = "reference_only"
    risk_summary: str = ""
    implementation_path: List[str] = field(default_factory=list)
    recommended_next_action: str = ""
    validation_plan: str = ""
    missing_proof: List[str] = field(default_factory=list)
    follow_up_tasks: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    status: str = "needs_review"

    def validate(self) -> None:
        required = {
            "id": self.id,
            "title": self.title,
            "finding": self.finding,
            "affected_project": self.affected_project,
            "recommended_next_action": self.recommended_next_action,
        }
        missing = [name for name, value in required.items() if not str(value or "").strip()]
        if missing:
            raise ValueError(f"research brief missing required fields: {', '.join(missing)}")

        if self.benefit_status not in {"hypothesis", "unknown", "validated"}:
            raise ValueError(f"invalid benefit_status: {self.benefit_status}")
        if self.benefit_status == "validated":
            raise ValueError("research brief benefits cannot be validated without a promoted claim")

        numeric_forecast = bool(re.search(r"(\b\d+(?:\.\d+)?\b|%)", self.benefit_hypothesis or ""))
        if numeric_forecast:
            missing_forecast_fields = []
            if not self.baseline.strip():
                missing_forecast_fields.append("baseline")
            if not self.assumptions:
                missing_forecast_fields.append("assumptions")
            if not self.benefit_method.strip():
                missing_forecast_fields.append("benefit_method")
            if not self.validation_plan.strip():
                missing_forecast_fields.append("validation_plan")
            if missing_forecast_fields:
                raise ValueError(
                    "numeric benefit forecasts require "
                    + ", ".join(missing_forecast_fields)
                )

        if not self.evidence_refs and not self.missing_proof:
            raise ValueError("research brief needs evidence_refs or explicit missing_proof")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class SystemProfile:
    id: str
    name: str
    system_type: str
    summary: str
    canonical_key: str = ""
    canonical_source: str = ""
    source_refs: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)
    capability_tags: List[str] = field(default_factory=list)
    project_refs: List[str] = field(default_factory=list)
    maturity: str = "unknown"
    maintenance: str = "unknown"
    license_status: str = "not_reviewed"
    security_status: str = "not_reviewed"
    reuse_tier: str = "reference_only"
    risk_flags: List[str] = field(default_factory=list)
    freshness: str = "unknown"
    last_reviewed: str = ""
    superseded_by: List[str] = field(default_factory=list)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("system profile missing id")
        if not self.name.strip():
            raise ValueError("system profile missing name")
        if not self.source_refs and not self.evidence_refs:
            raise ValueError("system profile needs source_refs or evidence_refs")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class CapabilityArea:
    id: str
    name: str
    description: str
    keywords: List[str]
    category: str = "software"
    freshness_days: int = 30
    required_terms: List[str] = field(default_factory=list)
    excluded_terms: List[str] = field(default_factory=list)
    ranking_refs: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("capability area missing id")
        if not self.name.strip():
            raise ValueError("capability area missing name")
        if not self.keywords:
            raise ValueError("capability area needs keywords")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class CandidatePosition:
    rank: int
    system_profile_ref: str
    candidate_name: str
    source_evidence_ref: str
    score: int
    best_for: List[str]
    why: str
    when_it_loses: str
    proof_level: str
    freshness: str
    security_status: str
    license_status: str
    reuse_tier: str
    missing_proof: List[str] = field(default_factory=list)
    risk_flags: List[str] = field(default_factory=list)
    matched_keywords: List[str] = field(default_factory=list)
    status: str = "needs_review"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CapabilityRanking:
    id: str
    capability_area_ref: str
    title: str
    ranked_candidates: List[Dict[str, Any]]
    context_winners: Dict[str, str] = field(default_factory=dict)
    evidence_refs: List[str] = field(default_factory=list)
    generated_at: str = field(default_factory=now_utc)
    refresh_after: str = ""
    stale: bool = False
    stale_reason: str = ""
    notes: List[str] = field(default_factory=list)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("capability ranking missing id")
        if not self.capability_area_ref.strip():
            raise ValueError("capability ranking missing capability_area_ref")
        if not self.ranked_candidates:
            raise ValueError("capability ranking needs ranked_candidates")
        for row in self.ranked_candidates:
            missing = []
            for field_name in [
                "rank",
                "system_profile_ref",
                "candidate_name",
                "source_evidence_ref",
                "why",
                "when_it_loses",
                "proof_level",
                "freshness",
                "security_status",
                "license_status",
            ]:
                value = row.get(field_name)
                if value is None or value == "" or value == []:
                    missing.append(field_name)
            if missing:
                raise ValueError(f"capability ranking row missing fields: {', '.join(missing)}")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class Relation:
    id: str
    from_kind: str
    from_id: str
    relation: str
    to_kind: str
    to_id: str
    evidence_refs: List[str] = field(default_factory=list)
    claim_refs: List[str] = field(default_factory=list)
    confidence: str = "unknown"
    status: str = "proposed"
    created_at: str = field(default_factory=now_utc)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ProjectRealityPacket:
    id: str
    project_ref: str
    project_path: str
    source_ref: str
    scan_profile: Dict[str, Any] = field(default_factory=dict)
    architecture_map: Dict[str, Any] = field(default_factory=dict)
    capability_inventory: List[Dict[str, Any]] = field(default_factory=list)
    runtime_surfaces: List[str] = field(default_factory=list)
    data_and_state: List[str] = field(default_factory=list)
    security_posture: Dict[str, Any] = field(default_factory=dict)
    quality_posture: Dict[str, Any] = field(default_factory=dict)
    hotspots: List[Dict[str, Any]] = field(default_factory=list)
    known_false_positives: List[str] = field(default_factory=list)
    verified_findings: List[Dict[str, Any]] = field(default_factory=list)
    candidate_findings: List[Dict[str, Any]] = field(default_factory=list)
    adoption_constraints: List[str] = field(default_factory=list)
    upgrade_questions: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("project reality packet missing id")
        if not self.project_ref.strip():
            raise ValueError("project reality packet missing project_ref")
        if not self.source_ref.strip():
            raise ValueError("project reality packet missing source_ref")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class PlanIntentPacket:
    id: str
    project_ref: str
    source_refs: List[str]
    active_goals: List[str] = field(default_factory=list)
    roadmap_items: List[str] = field(default_factory=list)
    stated_constraints: List[str] = field(default_factory=list)
    known_gaps: List[str] = field(default_factory=list)
    planned_capabilities: List[str] = field(default_factory=list)
    deferred_directions: List[str] = field(default_factory=list)
    success_criteria: List[str] = field(default_factory=list)
    evidence_refs: List[str] = field(default_factory=list)
    scan_notes: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("plan intent packet missing id")
        if not self.project_ref.strip():
            raise ValueError("plan intent packet missing project_ref")
        if not self.source_refs:
            raise ValueError("plan intent packet needs source_refs")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class OpportunityMatrixRow:
    rank: int
    candidate_ref: str
    candidate_name: str
    target_project: str
    project_gap: str
    improves: str
    impact_score: int
    effort_score: int
    risk_score: int
    confidence: float
    reuse_tier: str
    plan_effect: str
    recommended_next_action: str
    validation_plan: str
    fit_rationale: str = ""
    gap_confidence: str = "inferred"
    capability_area_refs: List[str] = field(default_factory=list)
    missing_proof: List[str] = field(default_factory=list)
    plan_goal_refs: List[str] = field(default_factory=list)
    project_evidence_refs: List[str] = field(default_factory=list)
    plan_evidence_refs: List[str] = field(default_factory=list)
    research_evidence_refs: List[str] = field(default_factory=list)
    security_notes: str = "unknown"
    license_notes: str = "unknown"
    status: str = "needs_review"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class OpportunityMatrix:
    id: str
    title: str
    target_project: str
    project_reality_ref: str
    plan_intent_ref: str
    rows: List[Dict[str, Any]]
    summary: str
    created_at: str = field(default_factory=now_utc)
    status: str = "needs_review"
    assumptions: List[str] = field(default_factory=list)
    rejected_candidates: List[Dict[str, Any]] = field(default_factory=list)

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("opportunity matrix missing id")
        if not self.target_project.strip():
            raise ValueError("opportunity matrix missing target_project")
        if not self.rows:
            raise ValueError("opportunity matrix requires at least one row")
        for row in self.rows:
            if not row.get("candidate_ref") or not row.get("project_gap"):
                raise ValueError("opportunity matrix rows need candidate_ref and project_gap")
            if not row.get("project_evidence_refs") or not row.get("research_evidence_refs"):
                raise ValueError("opportunity matrix rows need project and research evidence refs")
            if not row.get("missing_proof"):
                raise ValueError("opportunity matrix rows need explicit missing_proof")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass
class GoalAssembly:
    id: str
    target_project: str
    target_capability: str
    capability_area_refs: List[str]
    project_reality_ref: str
    plan_intent_ref: str
    opportunity_matrix_refs: List[str]
    existing_project_pieces: List[Dict[str, Any]]
    recommended_candidates: List[Dict[str, Any]]
    missing_pieces: List[str]
    assembly_steps: List[str]
    proof_gates: List[str]
    security_gates: List[str]
    suggested_research_tasks: List[Dict[str, Any]]
    confidence: str
    summary: str
    created_at: str = field(default_factory=now_utc)
    status: str = "needs_review"

    def validate(self) -> None:
        if not self.id.strip():
            raise ValueError("goal assembly missing id")
        if not self.target_project.strip():
            raise ValueError("goal assembly missing target_project")
        if not self.target_capability.strip():
            raise ValueError("goal assembly missing target_capability")
        if not self.assembly_steps:
            raise ValueError("goal assembly needs assembly_steps")
        if not self.proof_gates:
            raise ValueError("goal assembly needs proof_gates")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)
