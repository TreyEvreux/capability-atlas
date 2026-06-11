"""Capability Atlas CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict

from atlas.errors import AtlasUserError
from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking
from atlas.cost.governor import authorize_spend, cost_status, load_policy, read_ledger, record_actual_cost, write_policy
from atlas.agent_interface import agent_context, request_research_task
from atlas.evals.golden_queries import run_golden_queries
from atlas.evals.quality import run_quality_evals
from atlas.ingest.local_docs import ingest_local_docs
from atlas.inventory.repo_inventory import write_inventory
from atlas.promotion import promote_claim, promote_evidence, promotion_candidates
from atlas.reports.planning import all_reports, gap_report, opportunity_report, source_intelligence_report, source_reuse_report, v1_readiness_report, write_markdown_report, write_report
from atlas.reports.idea_alignment import idea_alignment_report, write_idea_alignment_report
from atlas.reports.idea_research import queue_idea_research
from atlas.reports.opportunity_matrix import render_opportunity_matrix_markdown, write_opportunity_matrix_markdown
from atlas.reports.opportunity_discovery import opportunity_discovery_report
from atlas.reports.capability_registry import capability_registry_report, render_capability_ranking_markdown, write_capability_ranking_markdown
from atlas.reports.goal_assembly import goal_assembly_report, render_goal_assembly_markdown, write_goal_assembly_markdown
from atlas.reports.operator_dashboard import operator_dashboard_report
from atlas.reports.research_brief import research_brief_report, render_human_research_brief_markdown, render_research_brief_markdown, write_human_research_brief_markdown
from atlas.reports.seed import seed_capability_registry_baseline, seed_sample_project_objects
from atlas.reports.source_review import source_review_summary, write_initial_sample_project_source_reviews
from atlas.review import mark_reviewed, review_queue
from atlas.research.service_control import pause_worker, resume_worker, worker_control_status
from atlas.research.service_runner import clear_service_stop, request_service_stop, run_bounded_service, run_service_cycle, service_status
from atlas.research.scheduler import add_idle_topic, enqueue_idle_task, enqueue_stale_ranking_rechecks, enqueue_stale_rechecks, scheduler_status
from atlas.research.task_log import cancel_task, current_tasks, enqueue_task, get_task, get_task_history, next_task, queue_status, requeue_task
from atlas.research.task_types import ResearchTask, TaskPriority, TaskType
from atlas.research.worker import run_loop, run_task
from atlas.project.inspector import build_project_reality_from_inspector, save_project_reality
from atlas.project.goal_assembly import build_goal_assembly, save_goal_assembly
from atlas.project.opportunity_matrix import build_opportunity_matrix, save_opportunity_matrix
from atlas.project.plans import build_plan_intent_packet, save_plan_intent
from atlas.research.adapters.compare import compare_candidates
from atlas.research.adapters.documents import inspect_document
from atlas.research.adapters.github import inspect_github_url
from atlas.research.adapters.huggingface import inspect_huggingface_url
from atlas.research.adapters.web import fetch_approved_url
from atlas.schemas.core import SourceReview
from atlas.schemas.core import Evidence
from atlas.security.audit import security_audit
from atlas.security.public_hygiene import export_tree_files, public_hygiene_report
from atlas.security.quarantine import list_source_candidates, record_source_candidate
from atlas.security.scanners import run_scanner, scan_state
from atlas.store.files import list_objects, read_object
from atlas.store.files import write_object
from atlas.store.evidence_ledger import append_ledger_record
from atlas.store.query import atlas_status, search
from atlas.store.relations import find_relations, upsert_relation
from atlas.ui.output import print_json, safe_print
from atlas.validation.plan_reality import validate_plan_reality


def _print_json(payload: Dict[str, Any] | list[Any]) -> None:
    print_json(payload)


def _saved_candidate_id(candidate: Dict[str, Any]) -> str:
    basis = "|".join([
        str(candidate.get("source_type") or "source"),
        str(candidate.get("source_ref") or ""),
        str(candidate.get("title") or ""),
    ])
    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:12]
    return f"ev-candidate-{digest}"


def _save_source_candidate(candidate: Dict[str, Any], *, project_ref: str = "") -> Dict[str, Any]:
    evidence = Evidence(
        id=_saved_candidate_id(candidate),
        source_type=str(candidate.get("source_type") or "source_candidate"),
        source_ref=str(candidate.get("source_ref") or ""),
        summary=str(candidate.get("title") or candidate.get("excerpt") or "Source candidate"),
        trust_tier="unverified",
        risk_flags=list((candidate.get("policy") or {}).get("risk_flags") or []),
        notes=(
            "Saved governed adapter candidate as unverified evidence. "
            "No code/model download, install, inference, or execution authorized."
        ),
    )
    payload = evidence.to_dict()
    payload["source_candidate"] = candidate
    payload["project_ref"] = project_ref
    path = write_object("evidence", evidence.id, payload)
    append_ledger_record(payload)
    return {
        "saved": True,
        "evidence_id": evidence.id,
        "path": str(path),
        "candidate": candidate,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="atlas", description="Capability Atlas P0 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Seed P0 source reviews and ExampleProject objects")
    seed.add_argument("--json", action="store_true")

    inv = sub.add_parser("inventory", help="Generate a repo inventory")
    inv.add_argument("repo_path")
    inv.add_argument("--project-id", default="repo")
    inv.add_argument("--json", action="store_true")

    show = sub.add_parser("show", help="Show an object by kind/id")
    show.add_argument("kind")
    show.add_argument("id")

    list_cmd = sub.add_parser("list", help="List objects by kind")
    list_cmd.add_argument("kind")

    status = sub.add_parser("status", help="Show Atlas object counts and reuse tiers")
    status.add_argument("--json", action="store_true")

    search_cmd = sub.add_parser("search", help="Search Atlas truth objects")
    search_cmd.add_argument("query")
    search_cmd.add_argument("--kind", action="append", dest="kinds")
    search_cmd.add_argument("--limit", type=int, default=20)

    report = sub.add_parser("report", help="Generate planning reports")
    report.add_argument("name", choices=["all", "source-reuse", "source-intelligence", "gaps", "opportunities", "research-briefs", "opportunity-matrices", "capability-registry", "goal-assemblies", "opportunity-discovery", "operator-dashboard", "public-hygiene", "v1-readiness"])
    report.add_argument("--write", action="store_true", help="Write JSON report to generated/reports")
    report.add_argument("--markdown", action="store_true", help="Write Markdown report to generated/reports")
    report.add_argument("--project-ref", default="", help="Optional project filter for project-aware reports")
    report.add_argument("--limit", type=int, default=25, help="Optional item limit for project-aware reports")

    brief = sub.add_parser("brief", help="Render research briefs for humans or agents")
    brief_sub = brief.add_subparsers(dest="brief_command", required=True)
    brief_human = brief_sub.add_parser("human", help="Render a person-readable research brief")
    brief_human.add_argument("id")
    brief_human.add_argument("--write", action="store_true", help="Write Markdown to generated/reports")

    source_review = sub.add_parser("source-review", help="Create source-review cards")
    source_review_sub = source_review.add_subparsers(dest="source_review_command", required=True)
    source_review_add = source_review_sub.add_parser("add")
    source_review_add.add_argument("--id", required=True)
    source_review_add.add_argument("--source", required=True)
    source_review_add.add_argument("--candidate-for", required=True)
    source_review_add.add_argument("--reuse-tier", required=True, choices=["full_copy", "copy_edit", "adapt_pattern", "reference_only", "reject"])
    source_review_add.add_argument("--security-grade", default="unknown")
    source_review_add.add_argument("--license-grade", default="unknown")
    source_review_add.add_argument("--fit-grade", default="unknown")
    source_review_add.add_argument("--coupling-grade", default="unknown")
    source_review_add.add_argument(
        "--decision",
        required=True,
        choices=["copy", "copy_then_edit", "adapt_pattern", "cite_only", "reference_only", "reject", "build_fresh"],
    )
    source_review_add.add_argument("--reason", required=True)
    source_review_add.add_argument("--cleanup", action="append", dest="required_cleanup")
    source_review_add.add_argument("--risk", action="append", dest="risks")

    task = sub.add_parser("task", help="Research task queue")
    task_sub = task.add_subparsers(dest="task_command", required=True)
    task_add = task_sub.add_parser("add")
    task_add.add_argument("topic")
    task_add.add_argument("--type", default="custom", choices=[item.value for item in TaskType])
    task_add.add_argument("--priority", default="normal", choices=[item.value for item in TaskPriority])
    task_add.add_argument("--requested-by", default="operator")
    task_add.add_argument("--project-ref")
    task_add.add_argument("--source", action="append", dest="allowed_sources")
    task_add.add_argument("--link", action="append", dest="provided_links")
    task_add.add_argument("--output", default="decision_packet")
    task_add.add_argument("--max-cost-usd", type=float, default=0.0)
    task_list = task_sub.add_parser("list")
    task_list.add_argument("--json", action="store_true")
    task_sub.add_parser("status")
    task_sub.add_parser("next")
    task_show = task_sub.add_parser("show")
    task_show.add_argument("task_id")
    task_history = task_sub.add_parser("history")
    task_history.add_argument("task_id")
    task_cancel = task_sub.add_parser("cancel")
    task_cancel.add_argument("task_id")
    task_cancel.add_argument("--reason", default="")
    task_requeue = task_sub.add_parser("requeue")
    task_requeue.add_argument("task_id")
    task_requeue.add_argument("--reason", default="")
    task_run = task_sub.add_parser("run")
    task_run.add_argument("--id", dest="task_id")

    worker = sub.add_parser("worker", help="Worker controls")
    worker_sub = worker.add_subparsers(dest="worker_command", required=True)
    worker_sub.add_parser("status")
    worker_pause = worker_sub.add_parser("pause")
    worker_pause.add_argument("--reason", default="")
    worker_pause.add_argument("--by", default="operator")
    worker_sub.add_parser("resume")
    worker_loop = worker_sub.add_parser("run-loop")
    worker_loop.add_argument("--max-tasks", type=int, default=1)
    worker_loop.add_argument("--sleep-seconds", type=float, default=0.0)

    review = sub.add_parser("review", help="Review worker/proposed artifacts")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    review_sub.add_parser("list")
    review_mark = review_sub.add_parser("mark")
    review_mark.add_argument("kind", choices=["decision_packet", "opportunity", "source_review", "evidence", "claim", "research_brief"])
    review_mark.add_argument("id")
    review_mark.add_argument("--status", required=True, choices=["needs_review", "accepted", "rejected", "deferred", "superseded"])
    review_mark.add_argument("--by", default="operator")
    review_mark.add_argument("--reason", default="")

    promote = sub.add_parser("promote", help="Promote evidence or claims after review")
    promote_sub = promote.add_subparsers(dest="promote_command", required=True)
    promote_sub.add_parser("list")
    promote_evidence_cmd = promote_sub.add_parser("evidence")
    promote_evidence_cmd.add_argument("id")
    promote_evidence_cmd.add_argument("--tier", required=True, choices=["system_verified", "operator_verified"])
    promote_evidence_cmd.add_argument("--by", default="operator")
    promote_evidence_cmd.add_argument("--reason", required=True)
    promote_claim_cmd = promote_sub.add_parser("claim")
    promote_claim_cmd.add_argument("id")
    promote_claim_cmd.add_argument("--tier", required=True, choices=["system_verified", "operator_verified"])
    promote_claim_cmd.add_argument("--by", default="operator")
    promote_claim_cmd.add_argument("--reason", required=True)
    promote_claim_cmd.add_argument("--confidence")
    promote_claim_cmd.add_argument("--freshness", default="current")

    agent = sub.add_parser("agent", help="Project/agent-facing context and task intake")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    agent_context_cmd = agent_sub.add_parser("context")
    agent_context_cmd.add_argument("query")
    agent_context_cmd.add_argument("--project-ref")
    agent_context_cmd.add_argument("--include-unverified", action="store_true")
    agent_context_cmd.add_argument("--limit", type=int, default=10)
    agent_request = agent_sub.add_parser("request")
    agent_request.add_argument("topic")
    agent_request.add_argument("--type", default="custom", choices=[item.value for item in TaskType])
    agent_request.add_argument("--priority", default="normal", choices=[item.value for item in TaskPriority])
    agent_request.add_argument("--requested-by", default="project-agent")
    agent_request.add_argument("--project-ref")
    agent_request.add_argument("--source", action="append", dest="allowed_sources")
    agent_request.add_argument("--link", action="append", dest="provided_links")
    agent_request.add_argument("--output", default="decision_packet")
    agent_request.add_argument("--max-cost-usd", type=float, default=0.0)

    idea = sub.add_parser("idea", help="Align project ideas against Atlas intelligence")
    idea_sub = idea.add_subparsers(dest="idea_command", required=True)
    idea_align = idea_sub.add_parser("align")
    idea_align.add_argument("idea")
    idea_align.add_argument("--project-ref", default="")
    idea_align.add_argument("--limit", type=int, default=8)
    idea_align.add_argument("--write", action="store_true")
    idea_align.add_argument("--markdown", action="store_true")
    idea_research = idea_sub.add_parser("research")
    idea_research.add_argument("idea")
    idea_research.add_argument("--project-ref", default="")
    idea_research.add_argument("--priority", default="background", choices=[item.value for item in TaskPriority])
    idea_research.add_argument("--limit", type=int, default=8)
    idea_research.add_argument("--max-tasks", type=int, default=3)
    idea_research.add_argument("--queue", action="store_true")

    cost = sub.add_parser("cost", help="Cost policy and spend ledger")
    cost_sub = cost.add_subparsers(dest="cost_command", required=True)
    cost_sub.add_parser("status")
    cost_sub.add_parser("policy")
    cost_sub.add_parser("ledger")
    cost_set = cost_sub.add_parser("set-policy")
    cost_set.add_argument("--paid-api-enabled", choices=["true", "false"])
    cost_set.add_argument("--local-model-enabled", choices=["true", "false"])
    cost_set.add_argument("--daily-cap-usd", type=float)
    cost_set.add_argument("--weekly-cap-usd", type=float)
    cost_set.add_argument("--monthly-cap-usd", type=float)
    cost_check = cost_sub.add_parser("authorize")
    cost_check.add_argument("--lane", required=True, choices=["free", "local_model", "paid_api"])
    cost_check.add_argument("--estimated-cost-usd", type=float, default=0.0)
    cost_check.add_argument("--reason", default="")
    cost_record = cost_sub.add_parser("record")
    cost_record.add_argument("--lane", required=True, choices=["free", "local_model", "paid_api"])
    cost_record.add_argument("--actual-cost-usd", type=float, required=True)
    cost_record.add_argument("--task-id", default="")
    cost_record.add_argument("--project-ref", default="")
    cost_record.add_argument("--reason", default="")

    validate = sub.add_parser("validate", help="Validation reports")
    validate_sub = validate.add_subparsers(dest="validate_command", required=True)
    validate_plan = validate_sub.add_parser("plan-reality")
    validate_plan.add_argument("--project-ref")

    ingest = sub.add_parser("ingest", help="Ingest external/local sources as evidence")
    ingest_sub = ingest.add_subparsers(dest="ingest_command", required=True)
    ingest_local = ingest_sub.add_parser("local-docs")
    ingest_local.add_argument("path")
    ingest_local.add_argument("--project-ref", default="")
    ingest_local.add_argument("--trust-tier", default="unverified", choices=["unverified", "system_verified", "operator_verified"])
    ingest_local.add_argument("--recursive", action="store_true")
    ingest_local.add_argument("--max-files", type=int, default=25)

    schedule = sub.add_parser("schedule", help="Schedule stale/idle research tasks")
    schedule_sub = schedule.add_subparsers(dest="schedule_command", required=True)
    schedule_sub.add_parser("status")
    schedule_stale = schedule_sub.add_parser("stale-rechecks")
    schedule_stale.add_argument("--limit", type=int, default=10)
    schedule_stale_rankings = schedule_sub.add_parser("stale-rankings")
    schedule_stale_rankings.add_argument("--limit", type=int, default=10)
    schedule_stale_rankings.add_argument("--source", action="append", dest="sources", default=[])
    schedule_idle_topic = schedule_sub.add_parser("idle-topic")
    schedule_idle_topic.add_argument("topic")
    schedule_idle_topic.add_argument("--project-ref", default="")
    schedule_idle_topic.add_argument("--reason", default="")
    schedule_idle = schedule_sub.add_parser("idle")
    schedule_idle.add_argument("--limit", type=int, default=1)

    eval_cmd = sub.add_parser("eval", help="Run Atlas quality evals")
    eval_sub = eval_cmd.add_subparsers(dest="eval_command", required=True)
    eval_golden = eval_sub.add_parser("golden-queries")
    eval_golden.add_argument("--limit", type=int, default=10)
    eval_sub.add_parser("quality")

    security = sub.add_parser("security", help="Security monitoring and audits")
    security_sub = security.add_subparsers(dest="security_command", required=True)
    security_sub.add_parser("audit")
    security_public = security_sub.add_parser("public-hygiene")
    security_public.add_argument("--root", default="", help="Optional root to scan instead of the current repo")
    security_public.add_argument("--all-files", action="store_true", help="Scan all files under --root, for clean exported trees without Git history")
    security_scan = security_sub.add_parser("scan")
    security_scan.add_argument("scanner", choices=["placeholder", "bandit", "pip-audit", "semgrep"])
    security_sub.add_parser("scan-status")
    quarantine_add = security_sub.add_parser("quarantine-source")
    quarantine_add.add_argument("source_ref")
    quarantine_add.add_argument("--reason", default="")
    quarantine_add.add_argument("--source-type", default="url")
    security_sub.add_parser("quarantine-list")

    relation = sub.add_parser("relation", help="Goal/proof graph relations")
    relation_sub = relation.add_subparsers(dest="relation_command", required=True)
    relation_add = relation_sub.add_parser("add")
    relation_add.add_argument("--from-kind", required=True)
    relation_add.add_argument("--from-id", required=True)
    relation_add.add_argument("--relation", required=True)
    relation_add.add_argument("--to-kind", required=True)
    relation_add.add_argument("--to-id", required=True)
    relation_add.add_argument("--evidence", action="append", dest="evidence_refs")
    relation_add.add_argument("--claim", action="append", dest="claim_refs")
    relation_add.add_argument("--confidence", default="unknown")
    relation_add.add_argument("--status", default="proposed")
    relation_for = relation_sub.add_parser("for")
    relation_for.add_argument("kind")
    relation_for.add_argument("id")
    relation_list = relation_sub.add_parser("list")
    relation_list.add_argument("--relation")

    service = sub.add_parser("service", help="Bounded persistent service runner")
    service_sub = service.add_subparsers(dest="service_command", required=True)
    service_cycle = service_sub.add_parser("cycle")
    service_cycle.add_argument("--max-tasks", type=int, default=1)
    service_run = service_sub.add_parser("run")
    service_run.add_argument("--cycles", type=int, default=1)
    service_run.add_argument("--max-tasks-per-cycle", type=int, default=1)
    service_run.add_argument("--sleep-seconds", type=float, default=0.0)
    service_stop = service_sub.add_parser("stop")
    service_stop.add_argument("--reason", default="")
    service_sub.add_parser("clear-stop")
    service_sub.add_parser("status")

    adapter = sub.add_parser("adapter", help="Governed research adapters")
    adapter_sub = adapter.add_subparsers(dest="adapter_command", required=True)
    adapter_web = adapter_sub.add_parser("web")
    adapter_web.add_argument("url")
    adapter_web.add_argument("--approved-domain", action="append", dest="approved_domains", required=True)
    adapter_web.add_argument("--save", action="store_true")
    adapter_web.add_argument("--project-ref", default="")
    adapter_github = adapter_sub.add_parser("github")
    adapter_github.add_argument("url")
    adapter_github.add_argument("--save", action="store_true")
    adapter_github.add_argument("--project-ref", default="")
    adapter_huggingface = adapter_sub.add_parser("huggingface")
    adapter_huggingface.add_argument("url")
    adapter_huggingface.add_argument("--save", action="store_true")
    adapter_huggingface.add_argument("--project-ref", default="")
    adapter_doc = adapter_sub.add_parser("document")
    adapter_doc.add_argument("path")
    adapter_doc.add_argument("--save", action="store_true")
    adapter_doc.add_argument("--project-ref", default="")
    adapter_inspector = adapter_sub.add_parser("inspector")
    adapter_inspector.add_argument("artifact_dir")
    adapter_inspector.add_argument("--project-ref", required=True)
    adapter_inspector.add_argument("--save", action="store_true")
    adapter_compare = adapter_sub.add_parser("compare")
    adapter_compare.add_argument("candidate_json", nargs="+")

    project = sub.add_parser("project", help="Project-aware V2 reality and scouting")
    project_sub = project.add_subparsers(dest="project_command", required=True)
    project_plan = project_sub.add_parser("plan-intent")
    project_plan.add_argument("paths", nargs="+")
    project_plan.add_argument("--project-ref", required=True)
    project_plan.add_argument("--save", action="store_true")
    project_scout = project_sub.add_parser("scout")
    project_scout.add_argument("--project-ref", required=True)
    project_scout.add_argument("--project-reality-id")
    project_scout.add_argument("--plan-intent-id")
    project_scout.add_argument("--max-rows", type=int, default=8)
    project_scout.add_argument("--save", action="store_true")
    project_scout.add_argument("--markdown", action="store_true")
    project_scout.add_argument("--agent", action="store_true", help="Include agent/debug appendix in written Markdown")
    project_matrix = project_sub.add_parser("matrix")
    project_matrix.add_argument("id")
    project_matrix.add_argument("--write", action="store_true")
    project_matrix.add_argument("--agent", action="store_true", help="Include agent/debug appendix in Markdown output")
    project_assemble = project_sub.add_parser("assemble", help="Assemble a target capability from project reality and registry rankings")
    project_assemble.add_argument("target_capability")
    project_assemble.add_argument("--project-ref", required=True)
    project_assemble.add_argument("--project-reality-id")
    project_assemble.add_argument("--plan-intent-id")
    project_assemble.add_argument("--opportunity-matrix-id")
    project_assemble.add_argument("--save", action="store_true")
    project_assemble.add_argument("--markdown", action="store_true")
    project_assembly = project_sub.add_parser("assembly", help="Render a saved goal assembly")
    project_assembly.add_argument("id")
    project_assembly.add_argument("--write", action="store_true")

    registry = sub.add_parser("registry", help="V3 Master Capability Registry")
    registry_sub = registry.add_subparsers(dest="registry_command", required=True)
    registry_area = registry_sub.add_parser("area", help="Create a capability area")
    registry_area.add_argument("--id", required=True)
    registry_area.add_argument("--name", required=True)
    registry_area.add_argument("--description", default="")
    registry_area.add_argument("--keyword", action="append", dest="keywords", required=True)
    registry_area.add_argument("--required-term", action="append", dest="required_terms", default=[])
    registry_area.add_argument("--excluded-term", action="append", dest="excluded_terms", default=[])
    registry_area.add_argument("--category", default="software")
    registry_area.add_argument("--freshness-days", type=int, default=30)
    registry_area.add_argument("--save", action="store_true")
    registry_rank = registry_sub.add_parser("rank", help="Rank saved source candidates for a capability area")
    registry_rank.add_argument("area_id")
    registry_rank.add_argument("--max-candidates", type=int, default=3)
    registry_rank.add_argument("--project-ref", default="")
    registry_rank.add_argument("--save", action="store_true")
    registry_rank.add_argument("--markdown", action="store_true")
    registry_show = registry_sub.add_parser("ranking", help="Render an existing capability ranking")
    registry_show.add_argument("id")
    registry_show.add_argument("--write", action="store_true")
    registry_seed = registry_sub.add_parser("seed-baseline", help="Seed starter capability areas, candidates, and rankings")
    registry_seed.add_argument("--markdown", action="store_true")
    registry_sub.add_parser("report", help="Summarize registry areas/rankings")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "seed":
        source_paths = write_initial_sample_project_source_reviews()
        seed_result = seed_sample_project_objects()
        payload = {
            "source_reviews": source_paths,
            "source_review_summary": source_review_summary(),
            "seed": seed_result,
        }
        _print_json(payload)
        return 0

    if args.command == "inventory":
        path = write_inventory(args.repo_path, project_id=args.project_id)
        payload = {"inventory_path": path}
        _print_json(payload)
        return 0

    if args.command == "show":
        _print_json(read_object(args.kind, args.id))
        return 0

    if args.command == "list":
        _print_json(list_objects(args.kind))
        return 0

    if args.command == "status":
        _print_json(atlas_status())
        return 0

    if args.command == "search":
        _print_json(search(args.query, kinds=args.kinds, limit=args.limit))
        return 0

    if args.command == "report":
        if args.name == "all":
            payload = all_reports()
        elif args.name == "source-reuse":
            payload = source_reuse_report()
        elif args.name == "source-intelligence":
            payload = source_intelligence_report()
        elif args.name == "gaps":
            payload = gap_report()
        elif args.name == "research-briefs":
            payload = research_brief_report()
        elif args.name == "opportunity-matrices":
            from atlas.reports.opportunity_matrix import opportunity_matrix_report
            payload = opportunity_matrix_report()
        elif args.name == "capability-registry":
            payload = capability_registry_report()
        elif args.name == "goal-assemblies":
            payload = goal_assembly_report()
        elif args.name == "opportunity-discovery":
            payload = opportunity_discovery_report(project_ref=args.project_ref, limit=args.limit)
        elif args.name == "operator-dashboard":
            payload = operator_dashboard_report()
        elif args.name == "public-hygiene":
            payload = public_hygiene_report()
        elif args.name == "v1-readiness":
            payload = v1_readiness_report()
        else:
            payload = opportunity_report()
        if args.write:
            report_name = args.name.replace("-", "_")
            path = write_report(report_name, payload)
            payload = {"report_path": path, "report": payload}
        if args.markdown:
            report_name = args.name.replace("-", "_")
            md_path = write_markdown_report(report_name, payload.get("report", payload))
            if "report" in payload:
                payload["markdown_path"] = md_path
            else:
                payload = {"markdown_path": md_path, "report": payload}
        _print_json(payload)
        return 0

    if args.command == "brief":
        brief = read_object("research_brief", args.id)
        markdown = render_human_research_brief_markdown(brief)
        if args.write:
            path = write_human_research_brief_markdown(brief)
            _print_json({"markdown_path": path, "id": args.id})
        else:
            safe_print(markdown)
        return 0

    if args.command == "source-review":
        if args.source_review_command == "add":
            decision = "cite_only" if args.decision == "reference_only" else args.decision
            review = SourceReview(
                id=args.id,
                source=args.source,
                candidate_for=args.candidate_for,
                reuse_tier=args.reuse_tier,
                security_grade=args.security_grade,
                license_grade=args.license_grade,
                fit_grade=args.fit_grade,
                coupling_grade=args.coupling_grade,
                decision=decision,
                reason=args.reason,
                required_cleanup=args.required_cleanup or [],
                risks=args.risks or [],
                reviewed_by="operator/Codex",
            )
            path = write_object("source_review", review.id, review.to_dict())
            _print_json({"source_review_path": str(path), "id": review.id})
            return 0

    if args.command == "task":
        if args.task_command == "add":
            result = request_research_task(
                args.topic,
                task_type=args.type,
                priority=args.priority,
                requested_by=args.requested_by,
                project_ref=args.project_ref,
                allowed_sources=args.allowed_sources,
                provided_links=args.provided_links,
                desired_output=args.output,
                max_cost_usd=args.max_cost_usd,
            )
            _print_json(result)
            return 0 if result.get("success") else 1
        if args.task_command == "list":
            _print_json(current_tasks())
            return 0
        if args.task_command == "status":
            payload = queue_status()
            payload["worker"] = worker_control_status()
            _print_json(payload)
            return 0
        if args.task_command == "next":
            _print_json(next_task() or {})
            return 0
        if args.task_command == "show":
            _print_json(get_task(args.task_id) or {"error": "unknown task", "task_id": args.task_id})
            return 0
        if args.task_command == "history":
            _print_json(get_task_history(args.task_id))
            return 0
        if args.task_command == "cancel":
            _print_json(cancel_task(args.task_id, reason=args.reason))
            return 0
        if args.task_command == "requeue":
            _print_json(requeue_task(args.task_id, reason=args.reason))
            return 0
        if args.task_command == "run":
            _print_json(run_task(args.task_id))
            return 0

    if args.command == "worker":
        if args.worker_command == "status":
            payload = worker_control_status()
            payload["queue"] = queue_status()
            _print_json(payload)
            return 0
        if args.worker_command == "pause":
            _print_json(pause_worker(reason=args.reason, paused_by=args.by))
            return 0
        if args.worker_command == "resume":
            _print_json(resume_worker())
            return 0
        if args.worker_command == "run-loop":
            _print_json(run_loop(max_tasks=args.max_tasks, sleep_seconds=args.sleep_seconds))
            return 0

    if args.command == "review":
        if args.review_command == "list":
            _print_json(review_queue())
            return 0
        if args.review_command == "mark":
            _print_json(mark_reviewed(args.kind, args.id, status=args.status, reviewed_by=args.by, reason=args.reason))
            return 0

    if args.command == "promote":
        if args.promote_command == "list":
            _print_json(promotion_candidates())
            return 0
        if args.promote_command == "evidence":
            _print_json(promote_evidence(args.id, tier=args.tier, promoted_by=args.by, reason=args.reason))
            return 0
        if args.promote_command == "claim":
            _print_json(promote_claim(
                args.id,
                tier=args.tier,
                promoted_by=args.by,
                reason=args.reason,
                confidence=args.confidence,
                freshness=args.freshness,
            ))
            return 0

    if args.command == "agent":
        if args.agent_command == "context":
            _print_json(agent_context(
                args.query,
                project_ref=args.project_ref,
                include_unverified=args.include_unverified,
                limit=args.limit,
            ))
            return 0
        if args.agent_command == "request":
            result = request_research_task(
                args.topic,
                task_type=args.type,
                priority=args.priority,
                requested_by=args.requested_by,
                project_ref=args.project_ref,
                allowed_sources=args.allowed_sources,
                provided_links=args.provided_links,
                desired_output=args.output,
                max_cost_usd=args.max_cost_usd,
            )
            _print_json(result)
            return 0 if result.get("success") else 1

    if args.command == "cost":
        if args.cost_command == "status":
            _print_json(cost_status())
            return 0
        if args.cost_command == "policy":
            _print_json(load_policy())
            return 0
        if args.cost_command == "ledger":
            _print_json({"events": read_ledger()})
            return 0
        if args.cost_command == "set-policy":
            updates: Dict[str, Any] = {}
            if args.paid_api_enabled is not None:
                updates["paid_api_enabled"] = args.paid_api_enabled == "true"
            if args.local_model_enabled is not None:
                updates["local_model_enabled"] = args.local_model_enabled == "true"
            if args.daily_cap_usd is not None:
                updates["daily_cap_usd"] = max(0.0, args.daily_cap_usd)
            if args.weekly_cap_usd is not None:
                updates["weekly_cap_usd"] = max(0.0, args.weekly_cap_usd)
            if args.monthly_cap_usd is not None:
                updates["monthly_cap_usd"] = max(0.0, args.monthly_cap_usd)
            _print_json(write_policy(updates))
            return 0
        if args.cost_command == "authorize":
            result = authorize_spend(
                lane=args.lane,
                estimated_cost_usd=args.estimated_cost_usd,
                reason=args.reason,
            )
            _print_json(result)
            return 0 if result.get("ok") else 1
        if args.cost_command == "record":
            _print_json(record_actual_cost(
                lane=args.lane,
                actual_cost_usd=args.actual_cost_usd,
                task_id=args.task_id,
                project_ref=args.project_ref,
                reason=args.reason,
            ))
            return 0

    if args.command == "idea":
        if args.idea_command == "align":
            payload = idea_alignment_report(args.idea, project_ref=args.project_ref, limit=args.limit)
            if args.write:
                payload = {
                    "report_path": write_idea_alignment_report(payload, markdown=False),
                    "report": payload,
                }
            if args.markdown:
                report_payload = payload.get("report", payload)
                md_path = write_idea_alignment_report(report_payload, markdown=True)
                if "report" in payload:
                    payload["markdown_path"] = md_path
                else:
                    payload = {"markdown_path": md_path, "report": payload}
            _print_json(payload)
            return 0
        if args.idea_command == "research":
            _print_json(queue_idea_research(
                args.idea,
                project_ref=args.project_ref,
                priority=args.priority,
                limit=args.limit,
                max_tasks=args.max_tasks,
                queue=args.queue,
            ))
            return 0

    if args.command == "validate":
        if args.validate_command == "plan-reality":
            _print_json(validate_plan_reality(project_ref=args.project_ref))
            return 0

    if args.command == "ingest":
        if args.ingest_command == "local-docs":
            _print_json(ingest_local_docs(
                args.path,
                project_ref=args.project_ref,
                trust_tier=args.trust_tier,
                recursive=args.recursive,
                max_files=args.max_files,
            ))
            return 0

    if args.command == "schedule":
        if args.schedule_command == "status":
            _print_json(scheduler_status())
            return 0
        if args.schedule_command == "stale-rechecks":
            _print_json(enqueue_stale_rechecks(limit=args.limit))
            return 0
        if args.schedule_command == "stale-rankings":
            _print_json(enqueue_stale_ranking_rechecks(limit=args.limit, refresh_sources=args.sources))
            return 0
        if args.schedule_command == "idle-topic":
            _print_json(add_idle_topic(args.topic, project_ref=args.project_ref, reason=args.reason))
            return 0
        if args.schedule_command == "idle":
            _print_json(enqueue_idle_task(limit=args.limit))
            return 0

    if args.command == "eval":
        if args.eval_command == "golden-queries":
            _print_json(run_golden_queries(limit=args.limit))
            return 0
        if args.eval_command == "quality":
            _print_json(run_quality_evals())
            return 0

    if args.command == "security":
        if args.security_command == "audit":
            _print_json(security_audit())
            return 0
        if args.security_command == "public-hygiene":
            root = Path(args.root).resolve() if args.root else None
            tracked_files = export_tree_files(root) if root and args.all_files else None
            _print_json(public_hygiene_report(root=root, tracked_files=tracked_files))
            return 0
        if args.security_command == "scan":
            _print_json(run_scanner(args.scanner))
            return 0
        if args.security_command == "scan-status":
            _print_json(scan_state())
            return 0
        if args.security_command == "quarantine-source":
            _print_json(record_source_candidate(args.source_ref, reason=args.reason, source_type=args.source_type))
            return 0
        if args.security_command == "quarantine-list":
            _print_json({"candidates": list_source_candidates()})
            return 0

    if args.command == "relation":
        if args.relation_command == "add":
            _print_json(upsert_relation(
                from_kind=args.from_kind,
                from_id=args.from_id,
                relation=args.relation,
                to_kind=args.to_kind,
                to_id=args.to_id,
                evidence_refs=args.evidence_refs,
                claim_refs=args.claim_refs,
                confidence=args.confidence,
                status=args.status,
            ))
            return 0
        if args.relation_command == "for":
            _print_json({"relations": find_relations(object_kind=args.kind, object_id=args.id)})
            return 0
        if args.relation_command == "list":
            _print_json({"relations": find_relations(relation=args.relation)})
            return 0

    if args.command == "service":
        if args.service_command == "cycle":
            _print_json(run_service_cycle(max_tasks=args.max_tasks))
            return 0
        if args.service_command == "run":
            _print_json(run_bounded_service(
                cycles=args.cycles,
                max_tasks_per_cycle=args.max_tasks_per_cycle,
                sleep_seconds=args.sleep_seconds,
            ))
            return 0
        if args.service_command == "stop":
            _print_json(request_service_stop(reason=args.reason))
            return 0
        if args.service_command == "clear-stop":
            _print_json(clear_service_stop())
            return 0
        if args.service_command == "status":
            _print_json(service_status())
            return 0

    if args.command == "adapter":
        if args.adapter_command == "web":
            candidate = fetch_approved_url(args.url, approved_domains=args.approved_domains)
            _print_json(_save_source_candidate(candidate, project_ref=args.project_ref) if args.save else candidate)
            return 0
        if args.adapter_command == "github":
            candidate = inspect_github_url(args.url)
            _print_json(_save_source_candidate(candidate, project_ref=args.project_ref) if args.save else candidate)
            return 0
        if args.adapter_command == "huggingface":
            candidate = inspect_huggingface_url(args.url)
            _print_json(_save_source_candidate(candidate, project_ref=args.project_ref) if args.save else candidate)
            return 0
        if args.adapter_command == "document":
            candidate = inspect_document(args.path)
            _print_json(_save_source_candidate(candidate, project_ref=args.project_ref) if args.save else candidate)
            return 0
        if args.adapter_command == "inspector":
            packet = build_project_reality_from_inspector(args.artifact_dir, project_ref=args.project_ref)
            _print_json(save_project_reality(packet) if args.save else packet.to_dict())
            return 0
        if args.adapter_command == "compare":
            candidates = [
                json.loads(Path(path).read_text(encoding="utf-8"))
                for path in args.candidate_json
            ]
            _print_json(compare_candidates(candidates))
            return 0

    if args.command == "project":
        if args.project_command == "plan-intent":
            packet = build_plan_intent_packet(args.paths, project_ref=args.project_ref)
            _print_json(save_plan_intent(packet) if args.save else packet.to_dict())
            return 0
        if args.project_command == "scout":
            matrix = build_opportunity_matrix(
                project_ref=args.project_ref,
                project_reality_id=args.project_reality_id,
                plan_intent_id=args.plan_intent_id,
                max_rows=args.max_rows,
            )
            payload: Dict[str, Any] = matrix.to_dict()
            if args.save:
                payload = save_opportunity_matrix(matrix)
            if args.markdown:
                matrix_payload = payload.get("matrix", payload)
                md_path = write_opportunity_matrix_markdown(matrix_payload, include_agent_appendix=args.agent)
                if "matrix" in payload:
                    payload["markdown_path"] = md_path
                else:
                    payload = {"markdown_path": md_path, "matrix": matrix_payload}
            _print_json(payload)
            return 0
        if args.project_command == "matrix":
            matrix = read_object("opportunity_matrix", args.id)
            if args.write:
                _print_json({"markdown_path": write_opportunity_matrix_markdown(matrix, include_agent_appendix=args.agent), "id": args.id})
            else:
                safe_print(render_opportunity_matrix_markdown(matrix, include_agent_appendix=args.agent))
            return 0
        if args.project_command == "assemble":
            assembly = build_goal_assembly(
                project_ref=args.project_ref,
                target_capability=args.target_capability,
                project_reality_id=args.project_reality_id,
                plan_intent_id=args.plan_intent_id,
                opportunity_matrix_id=args.opportunity_matrix_id,
            )
            payload: Dict[str, Any] = assembly.to_dict()
            if args.save:
                payload = save_goal_assembly(assembly)
            if args.markdown:
                assembly_payload = payload.get("assembly", payload)
                md_path = write_goal_assembly_markdown(assembly_payload)
                if "assembly" in payload:
                    payload["markdown_path"] = md_path
                else:
                    payload = {"markdown_path": md_path, "assembly": assembly_payload}
            _print_json(payload)
            return 0
        if args.project_command == "assembly":
            assembly = read_object("goal_assembly", args.id)
            if args.write:
                _print_json({"markdown_path": write_goal_assembly_markdown(assembly), "id": args.id})
            else:
                safe_print(render_goal_assembly_markdown(assembly))
            return 0

    if args.command == "registry":
        if args.registry_command == "area":
            area = create_capability_area(
                area_id=args.id,
                name=args.name,
                description=args.description or f"Capability area for {args.name}.",
                keywords=args.keywords,
                category=args.category,
                freshness_days=args.freshness_days,
                required_terms=args.required_terms,
                excluded_terms=args.excluded_terms,
            )
            _print_json(save_capability_area(area) if args.save else area.to_dict())
            return 0
        if args.registry_command == "rank":
            area = read_object("capability_area", args.area_id)
            ranking, profiles = build_capability_ranking(
                area,
                max_candidates=args.max_candidates,
                project_ref=args.project_ref,
            )
            payload: Dict[str, Any] = ranking.to_dict()
            if args.save:
                payload = save_capability_ranking(ranking, profiles)
            if args.markdown:
                ranking_payload = payload.get("ranking", payload)
                md_path = write_capability_ranking_markdown(ranking_payload)
                if "ranking" in payload:
                    payload["markdown_path"] = md_path
                else:
                    payload = {"markdown_path": md_path, "ranking": ranking_payload}
            _print_json(payload)
            return 0
        if args.registry_command == "ranking":
            ranking = read_object("capability_ranking", args.id)
            if args.write:
                _print_json({"markdown_path": write_capability_ranking_markdown(ranking), "id": args.id})
            else:
                safe_print(render_capability_ranking_markdown(ranking))
            return 0
        if args.registry_command == "seed-baseline":
            _print_json(seed_capability_registry_baseline(markdown=args.markdown))
            return 0
        if args.registry_command == "report":
            _print_json(capability_registry_report())
            return 0

    parser.error("unhandled command")
    return 2


def cli_main(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except AtlasUserError as exc:
        _print_json(exc.to_dict())
        return 1


if __name__ == "__main__":
    raise SystemExit(cli_main())
