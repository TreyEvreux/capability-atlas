"""Simple research scheduling helpers for stale and idle work."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from atlas.capabilities.registry import stale_capability_rankings
from atlas.paths import data_dir, ensure_dir
from atlas.research.task_log import current_tasks, enqueue_task
from atlas.research.task_types import ResearchTask, TaskPriority, TaskType
from atlas.store.files import list_objects


IDLE_TOPICS_FILE: Optional[Path] = None


def idle_topics_file() -> Path:
    return IDLE_TOPICS_FILE or data_dir() / "scheduler" / "idle_topics.json"


def load_idle_topics(path: Optional[Path] = None) -> Dict[str, Any]:
    topics_path = path or idle_topics_file()
    if not topics_path.exists():
        return {"version": 1, "topics": []}
    try:
        payload = json.loads(topics_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": 1, "topics": []}
    topics = payload.get("topics", [])
    return {"version": int(payload.get("version", 1) or 1), "topics": topics if isinstance(topics, list) else []}


def save_idle_topics(payload: Dict[str, Any], path: Optional[Path] = None) -> str:
    topics_path = path or idle_topics_file()
    ensure_dir(topics_path.parent)
    stable = {
        "version": int(payload.get("version", 1) or 1),
        "topics": sorted(
            [item for item in payload.get("topics", []) if isinstance(item, dict) and item.get("topic")],
            key=lambda item: str(item.get("topic")),
        ),
    }
    topics_path.write_text(json.dumps(stable, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return str(topics_path)


def add_idle_topic(topic: str, *, project_ref: str = "", reason: str = "", path: Optional[Path] = None) -> Dict[str, Any]:
    payload = load_idle_topics(path)
    existing = {str(item.get("topic")): item for item in payload.get("topics", [])}
    existing[topic] = {"topic": topic, "project_ref": project_ref, "reason": reason[:500]}
    payload["topics"] = list(existing.values())
    save_idle_topics(payload, path)
    return {"success": True, "topic": topic, "total": len(existing)}


def stale_claim_candidates() -> List[Dict[str, Any]]:
    candidates = []
    for claim in list_objects("claim"):
        freshness = str(claim.get("freshness") or "unknown")
        if freshness in {"stale", "aging", "unknown"} or not claim.get("verified_date"):
            candidates.append({
                "id": claim.get("id"),
                "subject_ref": claim.get("subject_ref"),
                "freshness": freshness,
                "statement": claim.get("statement"),
            })
    return candidates


def _queued_topics() -> set[str]:
    return {str(task.get("topic")) for task in current_tasks() if task.get("status") in {"queued", "running", "blocked"}}


def enqueue_stale_rechecks(*, limit: int = 10) -> Dict[str, Any]:
    queued = _queued_topics()
    created = []
    for claim in stale_claim_candidates():
        if len(created) >= limit:
            break
        topic = f"Re-check stale claim: {claim['id']}"
        if topic in queued:
            continue
        task = ResearchTask.create(
            type=TaskType.CAPABILITY_REVIEW,
            topic=topic,
            requested_by="Atlas",
            priority=TaskPriority.STALE_RECHECK,
            project_ref=str(claim.get("subject_ref") or ""),
            allowed_sources=["atlas_only"],
            desired_output="decision_packet",
            metadata={"claim_id": claim["id"], "scheduler": "stale_recheck"},
        )
        enqueue_task(task)
        created.append(task.to_dict())
    return {"success": True, "created": created, "created_count": len(created), "candidate_count": len(stale_claim_candidates())}


def enqueue_stale_ranking_rechecks(*, limit: int = 10, refresh_sources: Optional[List[str]] = None) -> Dict[str, Any]:
    queued = _queued_topics()
    stale_rankings = stale_capability_rankings()
    created = []
    links = [str(link).strip() for link in (refresh_sources or []) if str(link).strip()]
    for ranking in stale_rankings:
        if len(created) >= limit:
            break
        area_ref = str(ranking.get("capability_area_ref") or "")
        area_name = str(ranking.get("capability_area_name") or area_ref)
        topic = f"Refresh stale capability ranking: {area_name}"
        if topic in queued:
            continue
        task = ResearchTask.create(
            type=TaskType.CAPABILITY_REVIEW,
            topic=topic,
            requested_by="Atlas",
            priority=TaskPriority.STALE_RECHECK,
            project_ref=area_ref,
            allowed_sources=["atlas_only"] + (["provided_links"] if links else []),
            provided_links=links,
            desired_output="capability_ranking_refresh",
            metadata={
                "scheduler": "stale_capability_ranking",
                "capability_area_ref": area_ref,
                "ranking_id": ranking.get("ranking_id"),
                "stale_reason": ranking.get("stale_reason"),
                "refresh_after": ranking.get("refresh_after"),
                "refresh_sources_count": len(links),
            },
        )
        enqueue_task(task)
        queued.add(topic)
        created.append(task.to_dict())
    return {
        "success": True,
        "created": created,
        "created_count": len(created),
        "candidate_count": len(stale_rankings),
    }


def enqueue_idle_task(*, limit: int = 1) -> Dict[str, Any]:
    queued = _queued_topics()
    created = []
    for item in load_idle_topics().get("topics", []):
        if len(created) >= limit:
            break
        topic = str(item.get("topic"))
        if not topic or topic in queued:
            continue
        task = ResearchTask.create(
            type=TaskType.OPPORTUNITY_SCAN,
            topic=topic,
            requested_by="Atlas",
            priority=TaskPriority.IDLE,
            project_ref=item.get("project_ref") or None,
            allowed_sources=["atlas_only"],
            desired_output="opportunity_report",
            stop_condition=item.get("reason") or "",
            metadata={"scheduler": "idle", "reason": item.get("reason", "")},
        )
        enqueue_task(task)
        created.append(task.to_dict())
    return {"success": True, "created": created, "created_count": len(created)}


def scheduler_status() -> Dict[str, Any]:
    topics = load_idle_topics().get("topics", [])
    return {
        "stale_claim_candidates": stale_claim_candidates(),
        "stale_capability_rankings": stale_capability_rankings(),
        "idle_topics": topics,
        "queued": current_tasks(),
    }
