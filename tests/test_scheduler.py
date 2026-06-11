from pathlib import Path


def _patch_runtime(monkeypatch, tmp_path: Path):
    import atlas.research.scheduler as scheduler
    import atlas.research.task_log as task_log
    import atlas.store.files as files

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    files.KIND_DIRS = {
        "capability": tmp_path / "data" / "capabilities",
        "claim": tmp_path / "data" / "claims",
        "evidence": tmp_path / "data" / "evidence",
        "goal": tmp_path / "data" / "goals",
        "opportunity": tmp_path / "data" / "opportunities",
        "decision_packet": tmp_path / "data" / "decision_packets",
        "source_review": tmp_path / "data" / "source_reviews",
        "research_brief": tmp_path / "data" / "research_briefs",
        "system_profile": tmp_path / "data" / "system_profiles",
        "capability_area": tmp_path / "data" / "capability_areas",
        "capability_ranking": tmp_path / "data" / "capability_rankings",
        "relation": tmp_path / "data" / "relations",
    }
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"
    scheduler.IDLE_TOPICS_FILE = tmp_path / "data" / "scheduler" / "idle_topics.json"
    return files, task_log


def test_scheduler_enqueues_stale_rechecks(monkeypatch, tmp_path):
    from atlas.research.scheduler import enqueue_stale_rechecks, stale_claim_candidates
    from atlas.schemas.core import Claim

    files, task_log = _patch_runtime(monkeypatch, tmp_path)
    files.write_object("claim", "claim-stale", Claim(
        id="claim-stale",
        subject_ref="cap-one",
        claim_type="fit",
        statement="Needs recheck.",
        freshness="stale",
    ).to_dict())

    assert stale_claim_candidates()[0]["id"] == "claim-stale"
    result = enqueue_stale_rechecks(limit=5)
    assert result["created_count"] == 1
    assert enqueue_stale_rechecks(limit=5)["created_count"] == 0
    task = task_log.current_tasks()[0]
    assert task["priority"] == "stale_recheck"
    assert task["metadata"]["claim_id"] == "claim-stale"


def test_scheduler_idle_topics(monkeypatch, tmp_path):
    from atlas.research.scheduler import add_idle_topic, enqueue_idle_task, scheduler_status

    _files, task_log = _patch_runtime(monkeypatch, tmp_path)
    added = add_idle_topic("Research approved idle area", project_ref="Atlas", reason="approved")
    assert added["success"] is True
    result = enqueue_idle_task(limit=1)
    assert result["created_count"] == 1
    assert enqueue_idle_task(limit=1)["created_count"] == 0
    task = task_log.current_tasks()[0]
    assert task["priority"] == "idle"
    assert task["project_ref"] == "Atlas"
    assert scheduler_status()["idle_topics"][0]["topic"] == "Research approved idle area"


def test_scheduler_enqueues_stale_capability_ranking_rechecks(monkeypatch, tmp_path):
    from atlas.research.scheduler import enqueue_stale_ranking_rechecks, scheduler_status

    files, task_log = _patch_runtime(monkeypatch, tmp_path)
    files.write_object("capability_area", "caparea-agent-observability", {
        "id": "caparea-agent-observability",
        "name": "Agent Observability",
        "description": "Tracing and eval visibility for agent runs.",
        "keywords": ["tracing"],
    })
    files.write_object("capability_ranking", "rank-old", {
        "id": "rank-old",
        "capability_area_ref": "caparea-agent-observability",
        "title": "Agent Observability capability ranking",
        "ranked_candidates": [{
            "rank": 1,
            "system_profile_ref": "sys-phoenix",
            "candidate_name": "Arize Phoenix",
            "source_evidence_ref": "ev-phoenix",
            "score": 50,
            "best_for": ["agent observability"],
            "why": "matches tracing.",
            "when_it_loses": "loses when proof is missing.",
            "proof_level": "source_candidate_only",
            "freshness": "source_candidate_current",
            "security_status": "not_reviewed",
            "license_status": "Apache-2.0",
            "reuse_tier": "adapt_pattern",
        }],
        "generated_at": "2000-01-01T00:00:00Z",
        "refresh_after": "2000-01-02T00:00:00Z",
    })

    result = enqueue_stale_ranking_rechecks(limit=5)

    assert result["created_count"] == 1
    assert enqueue_stale_ranking_rechecks(limit=5)["created_count"] == 0
    task = task_log.current_tasks()[0]
    assert task["priority"] == "stale_recheck"
    assert task["desired_output"] == "capability_ranking_refresh"
    assert task["metadata"]["ranking_id"] == "rank-old"
    assert scheduler_status()["stale_capability_rankings"][0]["ranking_id"] == "rank-old"


def test_scheduler_enqueues_stale_capability_ranking_with_refresh_sources(monkeypatch, tmp_path):
    from atlas.research.scheduler import enqueue_stale_ranking_rechecks

    files, task_log = _patch_runtime(monkeypatch, tmp_path)
    files.write_object("capability_area", "caparea-browser-automation", {
        "id": "caparea-browser-automation",
        "name": "Browser Automation",
        "description": "Browser automation.",
        "keywords": ["browser automation"],
    })
    files.write_object("capability_ranking", "rank-browser-old", {
        "id": "rank-browser-old",
        "capability_area_ref": "caparea-browser-automation",
        "title": "Browser Automation capability ranking",
        "ranked_candidates": [{
            "rank": 1,
            "system_profile_ref": "sys-old",
            "candidate_name": "Old Browser Tool",
            "source_evidence_ref": "ev-old",
            "score": 20,
            "best_for": ["browser automation"],
            "why": "old ranking.",
            "when_it_loses": "missing current source.",
            "proof_level": "source_candidate_only",
            "freshness": "source_candidate_current",
            "security_status": "not_reviewed",
            "license_status": "not_reviewed",
            "reuse_tier": "reference_only",
        }],
        "generated_at": "2000-01-01T00:00:00Z",
        "refresh_after": "2000-01-02T00:00:00Z",
    })

    result = enqueue_stale_ranking_rechecks(limit=5, refresh_sources=["https://github.com/microsoft/playwright"])

    assert result["created_count"] == 1
    task = task_log.current_tasks()[0]
    assert task["allowed_sources"] == ["atlas_only", "provided_links"]
    assert task["provided_links"] == ["https://github.com/microsoft/playwright"]
    assert task["metadata"]["refresh_sources_count"] == 1


def test_scheduler_cli(monkeypatch, tmp_path, capsys):
    import json
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)
    assert main(["schedule", "idle-topic", "CLI idle topic", "--reason", "approved"]) == 0
    assert json.loads(capsys.readouterr().out)["success"] is True
    assert main(["schedule", "idle", "--limit", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["created_count"] == 1
    assert main(["schedule", "status"]) == 0
    assert json.loads(capsys.readouterr().out)["idle_topics"][0]["topic"] == "CLI idle topic"
