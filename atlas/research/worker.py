"""Manual research worker for Atlas.

P1 worker behavior is intentionally conservative:
- processes one queued task at a time;
- fetches only explicitly provided links;
- treats fetched text as untrusted data;
- writes evidence, fit briefs, source-review cards, and decision packets;
- marks output as needs_review, not verified truth.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any, Dict, List, Optional

from atlas.capabilities.registry import build_capability_ranking, save_capability_ranking
from atlas.cost.governor import authorize_spend
from atlas.evals.quality import evaluate_research_brief_payload
from atlas.reports.capability_registry import write_capability_ranking_markdown
from atlas.research.briefs import build_research_brief_v2
from atlas.research.adapters.github import inspect_github_url
from atlas.research.adapters.huggingface import inspect_huggingface_url
from atlas.research.fit_brief import normalize_fit_brief, upsert_fit_briefs_into_opportunity_store
from atlas.research.service_control import is_worker_paused, worker_control_status
from atlas.research.source_fetch import fetch_url
from atlas.research.task_log import current_tasks, next_task, update_task_status
from atlas.research.task_types import TaskStatus, now_utc
from atlas.schemas.core import DecisionPacket, Evidence, SourceReview
from atlas.security.audit import security_audit
from atlas.security.task_gate import check_research_task
from atlas.store.evidence_ledger import append_ledger_record
from atlas.store.files import read_object, write_object
from atlas.store.query import search


def _slug(text: str, *, prefix: str = "") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    cleaned = cleaned[:48] or "item"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}{cleaned}-{digest}" if prefix else f"{cleaned}-{digest}"


def _task_by_id(task_id: str) -> Optional[Dict[str, Any]]:
    for task in current_tasks():
        if task.get("id") == task_id:
            return task
    return None


def _write_fetched_evidence(task: Dict[str, Any]) -> List[Dict[str, Any]]:
    fetched_records: List[Dict[str, Any]] = []
    for index, url in enumerate(task.get("provided_links") or [], start=1):
        fetched = fetch_url(str(url))
        source_candidate: Dict[str, Any] | None = None
        if "huggingface.co" in str(url).lower():
            source_candidate = inspect_huggingface_url(str(url))
        evidence = Evidence(
            id=_slug(f"{task['id']} evidence {index} {url}", prefix="ev-"),
            source_type=source_candidate.get("source_type", "url") if source_candidate else "url",
            source_ref=str(url),
            summary=(
                source_candidate.get("title")
                if source_candidate and source_candidate.get("metadata", {}).get("metadata_fetch_ok")
                else fetched.title or fetched.excerpt[:240] or fetched.error or "Fetched source"
            ),
            trust_tier="unverified",
            risk_flags=list(dict.fromkeys(
                list(fetched.security.get("risk_flags", []))
                + ((source_candidate.get("policy", {}) or {}).get("risk_flags", []) if source_candidate else [])
            )),
            notes=f"Fetch status={fetched.status}; content_type={fetched.content_type}; security={fetched.security}",
        )
        payload = evidence.to_dict()
        payload["fetched"] = fetched.to_dict()
        if source_candidate:
            payload["source_candidate"] = source_candidate
        write_object("evidence", evidence.id, payload)
        append_ledger_record(payload)
        fetched_records.append(payload)
    return fetched_records


def _inspect_refresh_source(url: str) -> Dict[str, Any] | None:
    lower = url.lower()
    if "github.com" in lower:
        return inspect_github_url(url)
    if "huggingface.co" in lower:
        return inspect_huggingface_url(url)
    return None


def _write_refresh_source_candidates(task: Dict[str, Any], area_id: str, *, project_ref: str = "") -> Dict[str, Any]:
    saved: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for index, url in enumerate(task.get("provided_links") or [], start=1):
        url_text = str(url).strip()
        if not url_text:
            continue
        source_candidate = _inspect_refresh_source(url_text)
        if not source_candidate:
            skipped.append({"url": url_text, "reason": "unsupported_refresh_source"})
            continue
        policy = source_candidate.get("policy") if isinstance(source_candidate.get("policy"), dict) else {}
        evidence = Evidence(
            id=_slug(f"{task['id']} capability refresh {area_id} {index} {url_text}", prefix="ev-"),
            source_type=str(source_candidate.get("source_type") or "source_candidate"),
            source_ref=url_text,
            summary=str(source_candidate.get("title") or source_candidate.get("excerpt") or url_text),
            trust_tier="unverified",
            risk_flags=list(policy.get("risk_flags") or []),
            notes="Capability ranking refresh source candidate. Read-only metadata only; no clone, install, download, inference, or execution authorized.",
        )
        payload = evidence.to_dict()
        refs = [ref for ref in [area_id, project_ref] if ref]
        payload["project_ref"] = project_ref or area_id
        payload["project_refs"] = list(dict.fromkeys(refs))
        payload["source_candidate"] = source_candidate
        write_object("evidence", evidence.id, payload)
        append_ledger_record(payload)
        saved.append({
            "evidence_id": evidence.id,
            "source_ref": url_text,
            "source_type": source_candidate.get("source_type"),
            "title": source_candidate.get("title"),
            "risk_flags": payload["risk_flags"],
        })
    return {"saved": saved, "saved_count": len(saved), "skipped": skipped, "skipped_count": len(skipped)}


def _existing_evidence_for_task(task: Dict[str, Any], *, limit: int = 8) -> List[Dict[str, Any]]:
    """Find already-stored Atlas evidence that can ground atlas-only tasks."""
    query_parts = [str(task.get("topic") or "")]
    if task.get("project_ref"):
        query_parts.insert(0, str(task.get("project_ref")))
    results = search(" ".join(query_parts), kinds=["evidence"], limit=limit * 2)
    records: List[Dict[str, Any]] = []
    seen: set[str] = set()
    task_project = str(task.get("project_ref") or "").strip()
    for result in results:
        evidence_id = str(result.get("id") or "")
        if not evidence_id or evidence_id in seen:
            continue
        record: Dict[str, Any] | None
        try:
            record = read_object("evidence", evidence_id)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            record = None
        if record is None:
            continue
        record_project = str(record.get("project_ref") or "").strip()
        if task_project and record_project != task_project:
            continue
        seen.add(evidence_id)
        records.append(record)
        if len(records) >= limit:
            break
    return records


def _write_source_reviews(task: Dict[str, Any], evidence_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    reviews: List[Dict[str, Any]] = []
    for evidence in evidence_records:
        security = (evidence.get("fetched") or {}).get("security") or {}
        source_candidate = evidence.get("source_candidate") or {}
        candidate_metadata = source_candidate.get("metadata") or {}
        candidate_missing_proof = source_candidate.get("missing_proof") or []
        security_grade = str(security.get("grade") or "unknown")
        if source_candidate:
            reuse_tier = str(source_candidate.get("recommended_reuse_tier") or "reference_only")
            decision = "cite_only"
            license_grade = "known" if candidate_metadata.get("license") not in {None, "", "unknown"} else "unknown"
            fit_grade = "candidate"
            reason = "Atlas inspected read-only source metadata. No artifact download, install, inference, or execution was performed."
        elif security_grade == "high":
            reuse_tier = "reference_only"
            decision = "cite_only"
            license_grade = "unknown"
            fit_grade = "unknown"
            reason = "Fetched source has security red flags; preserve as untrusted evidence only."
        else:
            reuse_tier = "reference_only"
            decision = "cite_only"
            license_grade = "unknown"
            fit_grade = "unknown"
            reason = "P1 worker fetched this as external untrusted source. No license/install review performed yet."
        review = SourceReview(
            id=_slug(f"{task['id']} source review {evidence['source_ref']}", prefix="src-"),
            source=str(evidence["source_ref"]),
            candidate_for=str(task.get("topic") or "research task"),
            reuse_tier=reuse_tier,
            security_grade=security_grade,
            license_grade=license_grade,
            fit_grade=fit_grade,
            coupling_grade="unknown",
            decision=decision,
            reason=reason,
            copy_surface={"files": [], "functions": []},
            required_cleanup=[
                "Run full source review before copying, adapting, loading, or deploying artifacts.",
                *[str(item) for item in candidate_missing_proof[:5]],
            ],
            risks=list(evidence.get("risk_flags") or []),
            reviewed_by="Atlas worker",
            reviewed_at=now_utc()[:10],
        )
        payload = review.to_dict()
        write_object("source_review", review.id, payload)
        reviews.append(payload)
    return reviews


def _capability_refs_for_task(task: Dict[str, Any], search_results: List[Dict[str, Any]]) -> List[str]:
    refs = [
        str(item.get("id"))
        for item in search_results
        if item.get("kind") == "capability" and item.get("id")
    ]
    fallback_by_type = {
        "source_review": ["cap-source-review", "cap-research-fit-briefs"],
        "link_review": ["cap-source-review", "cap-research-fit-briefs"],
        "security_review": ["cap-source-review"],
        "opportunity_scan": ["cap-opportunity-routing", "cap-research-fit-briefs"],
        "plan_validation": ["cap-decision-packet", "cap-opportunity-routing"],
        "capability_review": ["cap-internal-inventory"],
        "dependency_review": ["cap-source-review"],
        "codebase_inventory": ["cap-internal-inventory"],
    }
    refs.extend(fallback_by_type.get(str(task.get("type") or ""), []))
    seen = set()
    return [ref for ref in refs if ref and not (ref in seen or seen.add(ref))]


def _write_fit_brief(task: Dict[str, Any], evidence_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    evidence_refs = [record["id"] for record in evidence_records]
    source_refs = [record["source_ref"] for record in evidence_records]
    search_results = search(str(task.get("topic") or ""), limit=5)
    capability_refs = _capability_refs_for_task(task, search_results)
    brief = normalize_fit_brief({
        "source_kind": "research_task",
        "source_ref": task["id"],
        "title": f"Research task: {task.get('topic')}",
        "summary": f"Task requested by {task.get('requested_by')}: {task.get('topic')}",
        "why_it_matters": "This task may affect a project capability, source reuse decision, or planning choice.",
        "capability_fit": "; ".join(
            f"{item['kind']}:{item['id']}" for item in search_results[:3]
        ) or "No existing Atlas match found.",
        "improves": "May improve planning quality by connecting a current request to existing evidence and source reviews.",
        "evidence_refs": evidence_refs or source_refs or [task["id"]],
        "risk_note": "Worker output is unverified. Fetched links are untrusted data and no code execution is authorized.",
        "confidence": "medium" if evidence_refs or search_results else "low",
        "recommended_decision": "Review the generated evidence, source reviews, and decision packet before acting.",
        "linked_capability_refs": capability_refs,
    })
    write_object("opportunity", brief["brief_id"], {
        "id": brief["brief_id"],
        "title": brief["title"],
        "project": task.get("project_ref") or "unknown",
        "opportunity_type": brief["recommended_route"],
        "expected_benefit": {
            "type": "planning_quality",
            "forecast": brief["improves"],
            "confidence": brief["confidence"],
        },
        "recommended_next_action": "Review generated evidence/source reviews and decide whether to deepen, defer, reject, or promote a specific claim.",
        "linked_goal_refs": [],
        "linked_capability_refs": capability_refs,
        "evidence_refs": evidence_refs,
        "claim_refs": [],
        "decision_status": "proposed",
    })
    upsert_fit_briefs_into_opportunity_store([brief])
    return brief


def _write_decision_packet(
    task: Dict[str, Any],
    evidence_records: List[Dict[str, Any]],
    source_reviews: List[Dict[str, Any]],
    fit_brief: Dict[str, Any],
    research_brief: Dict[str, Any],
) -> Dict[str, Any]:
    search_results = search(str(task.get("topic") or ""), limit=5)
    packet = DecisionPacket(
        id=_slug(f"{task['id']} decision packet", prefix="dp-"),
        question=f"What should we do with research task '{task.get('topic')}'?",
        options=[
            "review generated evidence",
            "promote specific claims after human review",
            "request deeper research",
            "reject or archive the task",
        ],
        recommendation="Review generated artifacts before taking action. Do not copy, adopt, or execute external code from this task without source review.",
        confidence="medium" if evidence_records or search_results else "low",
        next_action="Inspect evidence/source reviews and decide whether to promote, deepen, defer, or reject.",
        key_evidence=[record["id"] for record in evidence_records],
        key_unknowns=[
            "External source license and maintenance were not fully reviewed.",
            "No benchmark or adoption validation has been run.",
        ],
        risks=[
            "Prompt-injection or unsafe instructions may appear in fetched content.",
            "Acting on unverified worker output could launder weak evidence into plans.",
        ],
        expected_benefit=fit_brief.get("improves", ""),
        validation_plan="If action is taken, create a source-review card with exact copy/adapt surface and re-check outcome after use.",
        source_review_refs=[review["id"] for review in source_reviews],
        status="needs_review",
    )
    payload = packet.to_dict()
    payload["related_search_results"] = search_results
    payload["fit_brief_id"] = fit_brief["brief_id"]
    payload["research_brief_id"] = research_brief["id"]
    payload["research_brief_summary"] = {
        "finding": research_brief.get("finding"),
        "missing_proof": research_brief.get("missing_proof", []),
        "recommended_next_action": research_brief.get("recommended_next_action"),
    }
    write_object("decision_packet", packet.id, payload)
    return payload


def _write_research_brief(
    task: Dict[str, Any],
    evidence_records: List[Dict[str, Any]],
    source_reviews: List[Dict[str, Any]],
    fit_brief: Dict[str, Any],
) -> Dict[str, Any]:
    search_results = search(str(task.get("topic") or ""), limit=5)
    brief = build_research_brief_v2(
        brief_id=_slug(f"{task['id']} research brief", prefix="brief-"),
        task=task,
        evidence_records=evidence_records,
        source_reviews=source_reviews,
        fit_brief=fit_brief,
        related_search_results=search_results,
    )
    quality = evaluate_research_brief_payload(brief)
    brief["quality"] = quality
    if not quality["passed"]:
        brief["status"] = "needs_deeper_research"
    write_object("research_brief", brief["id"], brief)
    return brief


def _security_posture_snapshot() -> Dict[str, Any]:
    audit = security_audit()
    scanners = (audit.get("scanners") or {}).get("scans") or {}
    task_queue = audit.get("task_queue") or {}
    return {
        "status": audit.get("status"),
        "warnings": audit.get("warnings") or [],
        "url_policy": audit.get("url_policy") or {},
        "task_queue": {
            "security_gate": task_queue.get("security_gate"),
            "tasks_with_links": task_queue.get("tasks_with_links"),
            "max_links_per_task": task_queue.get("max_links_per_task"),
        },
        "cost": {
            "mode": (audit.get("cost") or {}).get("mode"),
            "estimated_spend_usd": (audit.get("cost") or {}).get("estimated_spend_usd"),
        },
        "scanners": {
            name: payload.get("status")
            for name, payload in scanners.items()
        },
    }


def _run_capability_ranking_refresh(task: Dict[str, Any]) -> Dict[str, Any]:
    metadata = task.get("metadata") if isinstance(task.get("metadata"), dict) else {}
    area_id = str(metadata.get("capability_area_ref") or task.get("project_ref") or "").strip()
    if not area_id:
        raise ValueError("capability ranking refresh task missing capability_area_ref")
    area = read_object("capability_area", area_id)
    max_candidates = int(metadata.get("max_candidates") or 3)
    project_ref = str(metadata.get("project_ref") or "")
    gathered = _write_refresh_source_candidates(task, area_id, project_ref=project_ref)
    ranking, profiles = build_capability_ranking(
        area,
        max_candidates=max_candidates,
        project_ref=project_ref,
    )
    saved = save_capability_ranking(ranking, profiles)
    ranking_payload = saved["ranking"]
    markdown_path = write_capability_ranking_markdown(ranking_payload)
    return {
        "refresh_type": "capability_ranking",
        "capability_area_ref": area_id,
        "previous_ranking_id": metadata.get("ranking_id"),
        "new_ranking_id": saved["id"],
        "markdown_path": markdown_path,
        "ranked_candidate_count": len(ranking_payload.get("ranked_candidates") or []),
        "system_profile_count": len(saved.get("system_profiles") or []),
        "gathered_source_candidates": gathered,
        "stale_reason": metadata.get("stale_reason") or "",
        "review_required": True,
    }


def run_task(task_id: Optional[str] = None) -> Dict[str, Any]:
    if is_worker_paused():
        return {"success": False, "error": "worker paused", "control": worker_control_status()}
    task = _task_by_id(task_id) if task_id else next_task()
    if not task:
        return {"success": False, "error": "no queued task"}
    if task.get("status") != "queued":
        return {"success": False, "error": f"task is not queued: {task.get('status')}", "task_id": task.get("id")}

    cost_gate = authorize_spend(
        lane="free",
        estimated_cost_usd=0.0,
        task=task,
        reason="Atlas worker uses free/local fetch and deterministic processing in current mode.",
    )
    if not cost_gate["ok"]:
        update_task_status(
            str(task["id"]),
            TaskStatus.BLOCKED,
            reason="Cost gate blocked task before worker execution.",
            result={"cost_gate": cost_gate},
        )
        return {
            "success": False,
            "task_id": task["id"],
            "error": "cost gate blocked task",
            "cost_gate": cost_gate,
        }

    security_gate = check_research_task(task)
    if not security_gate["ok"]:
        update_task_status(
            str(task["id"]),
            TaskStatus.BLOCKED,
            reason="Security gate blocked task before worker execution.",
            result={"security_gate": security_gate},
        )
        return {
            "success": False,
            "task_id": task["id"],
            "error": "security gate blocked task",
            "security_gate": security_gate,
        }

    update_task_status(str(task["id"]), TaskStatus.RUNNING, reason="Atlas worker started task.")
    try:
        if task.get("desired_output") == "capability_ranking_refresh":
            result = {
                "capability_ranking_refresh": _run_capability_ranking_refresh(task),
                "security_gate": security_gate,
                "cost_gate": cost_gate,
                "security_posture": _security_posture_snapshot(),
            }
            update_task_status(str(task["id"]), TaskStatus.NEEDS_REVIEW, reason="Capability ranking refresh needs review.", result=result)
            return {"success": True, "task_id": task["id"], "result": result}

        fetched_records = _write_fetched_evidence(task)
        context_records = _existing_evidence_for_task(task) if not fetched_records else []
        evidence_records = fetched_records + context_records
        source_reviews = _write_source_reviews(task, fetched_records)
        fit_brief = _write_fit_brief(task, evidence_records)
        research_brief = _write_research_brief(task, evidence_records, source_reviews, fit_brief)
        decision_packet = _write_decision_packet(task, evidence_records, source_reviews, fit_brief, research_brief)
        result = {
            "fit_brief_id": fit_brief["brief_id"],
            "research_brief_id": research_brief["id"],
            "research_brief_quality": research_brief.get("quality"),
            "decision_packet_id": decision_packet["id"],
            "evidence_ids": [record["id"] for record in evidence_records],
            "source_review_ids": [review["id"] for review in source_reviews],
            "security_gate": security_gate,
            "cost_gate": cost_gate,
            "security_posture": _security_posture_snapshot(),
        }
        update_task_status(str(task["id"]), TaskStatus.NEEDS_REVIEW, reason="Worker artifacts need review.", result=result)
        return {"success": True, "task_id": task["id"], "result": result}
    except Exception as exc:
        update_task_status(str(task["id"]), TaskStatus.FAILED, reason=str(exc))
        return {"success": False, "task_id": task["id"], "error": str(exc)}


def run_loop(*, max_tasks: int = 1, sleep_seconds: float = 0.0) -> Dict[str, Any]:
    if max_tasks < 1:
        return {"success": False, "error": "max_tasks must be at least 1"}

    results: List[Dict[str, Any]] = []
    attempted = 0
    for _ in range(max_tasks):
        if is_worker_paused():
            return {
                "success": True,
                "status": "paused",
                "attempted": attempted,
                "results": results,
                "control": worker_control_status(),
            }
        task = next_task()
        if not task:
            return {
                "success": True,
                "status": "idle",
                "attempted": attempted,
                "results": results,
            }
        result = run_task(str(task["id"]))
        results.append(result)
        attempted += 1
        if sleep_seconds > 0 and attempted < max_tasks:
            time.sleep(sleep_seconds)

    return {
        "success": True,
        "status": "max_tasks_reached",
        "attempted": attempted,
        "results": results,
    }
