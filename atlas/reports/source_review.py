"""Source-review card helpers."""

from __future__ import annotations

from typing import Dict, List

from atlas.schemas.core import SourceReview
from atlas.store.files import write_many


def initial_sample_project_source_reviews() -> List[SourceReview]:
    return [
        SourceReview(
            id="sample_project-opportunity-registry",
            source="example-project://source/runtime/opportunity_registry.py",
            candidate_for="Atlas file-backed opportunity registry",
            reuse_tier="full_copy",
            security_grade="low",
            license_grade="internal",
            fit_grade="strong",
            coupling_grade="standalone",
            decision="copy",
            reason="Small standard-library JSON registry with minimal coupling.",
            copy_surface={"files": ["opportunity_registry.py"], "functions": ["load_opportunity_registry", "save_opportunity_registry"]},
            required_cleanup=["Replace ExampleProject artifact paths with Atlas data/opportunities."],
        ),
        SourceReview(
            id="sample_project-research-request-types",
            source="example-project://source/research/request_types.py",
            candidate_for="Atlas research task model",
            reuse_tier="copy_edit",
            security_grade="low",
            license_grade="internal",
            fit_grade="strong",
            coupling_grade="standalone",
            decision="copy_then_edit",
            reason="Generic dataclass queue scaffold; needs Atlas priority and source-budget fields.",
            copy_surface={"files": ["request_types.py"], "functions": ["ResearchRequest", "RequestQueue"]},
            required_cleanup=["Rename request concepts to task concepts.", "Replace priority enum with Atlas queue classes."],
        ),
        SourceReview(
            id="sample_project-event-log-queue",
            source="example-project://source/jobs/event_log_queue.py",
            candidate_for="Atlas append-only task log",
            reuse_tier="copy_edit",
            security_grade="low",
            license_grade="internal",
            fit_grade="partial",
            coupling_grade="moderate",
            decision="copy_then_edit",
            reason="Append-only event log is right, but project-specific language and path discovery need removal.",
            copy_surface={"files": ["event_log_queue.py"], "functions": ["append_event", "read_events", "flag_item", "list_flagged_items"]},
            required_cleanup=["Generalize project flags into research task events.", "Remove ExampleProject repo-root discovery."],
        ),
        SourceReview(
            id="sample_project-fit-brief",
            source="example-project://source/research/fit_brief.py",
            candidate_for="Atlas research fit brief and decision packet intake",
            reuse_tier="copy_edit",
            security_grade="low",
            license_grade="internal",
            fit_grade="strong",
            coupling_grade="moderate",
            decision="copy_then_edit",
            reason="Decision-object shape is excellent; remove ExampleProject opportunity dependency and route names.",
            copy_surface={"files": ["fit_brief.py"], "functions": ["normalize_fit_brief", "recommend_route", "format_fit_brief_summary"]},
            required_cleanup=["Replace ExampleProject route names.", "Remove sample_project.runtime import.", "Generalize matrix_fit to capability_fit."],
        ),
        SourceReview(
            id="sample_project-record-store",
            source="example-project://source/memory/record_store.py",
            candidate_for="Atlas evidence ledger",
            reuse_tier="adapt_pattern",
            security_grade="low",
            license_grade="internal",
            fit_grade="partial",
            coupling_grade="tightly_coupled",
            decision="adapt_pattern",
            reason="Append-only/provenance/trust model is valuable, but schema is record-level rather than claim-level.",
            required_cleanup=["Use pattern only; write Atlas-native evidence and claim ledger."],
        ),
        SourceReview(
            id="sample_project-worker-scheduler",
            source="example-project://source/runtime/worker_scheduler.py",
            candidate_for="Atlas persistent worker",
            reuse_tier="adapt_pattern",
            security_grade="low",
            license_grade="internal",
            fit_grade="partial",
            coupling_grade="tightly_coupled",
            decision="adapt_pattern",
            reason="Scheduler/isolation pattern fits later P4, but worker lifecycle is ExampleProject-specific.",
            required_cleanup=["Defer direct copying until persistent worker is needed."],
        ),
        SourceReview(
            id="sample_project-mcp-gateway",
            source="example-project://source/execution/adapters/mcp_gateway.py",
            candidate_for="Atlas MCP policy",
            reuse_tier="adapt_pattern",
            security_grade="medium",
            license_grade="internal",
            fit_grade="partial",
            coupling_grade="tightly_coupled",
            decision="adapt_pattern",
            reason="Allowlist and approval policy are useful, but Atlas needs a server first, not this gateway.",
            required_cleanup=["Extract policy concepts only."],
        ),
    ]


def write_initial_sample_project_source_reviews() -> List[str]:
    paths = write_many("source_review", [review.to_dict() for review in initial_sample_project_source_reviews()])
    return [str(path) for path in paths]


def source_review_summary() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for review in initial_sample_project_source_reviews():
        counts[review.reuse_tier] = counts.get(review.reuse_tier, 0) + 1
    return counts
