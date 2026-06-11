from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
    import atlas.store.files as files

    files.KIND_DIRS = {
        "capability": tmp_path / "data" / "capabilities",
        "claim": tmp_path / "data" / "claims",
        "evidence": tmp_path / "data" / "evidence",
        "goal": tmp_path / "data" / "goals",
        "opportunity": tmp_path / "data" / "opportunities",
        "decision_packet": tmp_path / "data" / "decision_packets",
        "source_review": tmp_path / "data" / "source_reviews",
        "research_brief": tmp_path / "data" / "research_briefs",
        "relation": tmp_path / "data" / "relations",
    }
    monkeypatch.setattr("atlas.store.query.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.reports.planning.list_objects", files.list_objects)
    return files


def test_search_finds_seeded_capability(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("capability", "cap-1", {
        "id": "cap-1",
        "name": "Research fit briefs",
        "summary": "Decision-shaped research summaries",
    })

    from atlas.store.query import search

    results = search("research decision")
    assert results[0]["id"] == "cap-1"
    assert results[0]["kind"] == "capability"


def test_gap_report_marks_missing_capability(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("goal", "goal-1", {
        "id": "goal-1",
        "project": "Atlas",
        "goal": "Need durable worker",
        "needed_capabilities": ["durable-worker"],
    })
    files.write_object("capability", "cap-1", {
        "id": "cap-1",
        "name": "Fit briefs",
        "summary": "Research decisions",
    })

    from atlas.reports.planning import gap_report

    report = gap_report()
    assert report["gaps"][0]["missing_capabilities"] == ["durable-worker"]


def test_single_report_markdown_renders_own_payload(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("source_review", "review-1", {
        "id": "review-1",
        "source": "internal",
        "candidate_for": "Atlas",
        "decision": "copy_then_edit",
        "reason": "Reusable with cleanup.",
        "reuse_tier": "copy_edit",
    })
    files.write_object("goal", "goal-1", {
        "id": "goal-1",
        "project": "Atlas",
        "goal": "Need durable worker",
        "needed_capabilities": ["durable-worker"],
    })
    files.write_object("opportunity", "opp-1", {
        "id": "opp-1",
        "title": "Use reusable system",
        "recommended_next_action": "copy_then_edit",
        "expected_benefit": {"forecast": "Save implementation time."},
    })

    from atlas.reports.planning import (
        gap_report,
        opportunity_report,
        render_markdown_report,
        source_reuse_report,
    )

    source_md = render_markdown_report(source_reuse_report())
    gaps_md = render_markdown_report(gap_report())
    opp_md = render_markdown_report(opportunity_report())

    assert "Total reviewed sources: 1" in source_md
    assert "**review-1**" in source_md
    assert "## Opportunities" not in source_md
    assert "durable-worker" in gaps_md
    assert "## Source Reuse" not in gaps_md
    assert "**opp-1**" in opp_md
    assert "Save implementation time." in opp_md
    assert "## Decision Packets" not in opp_md


def test_combined_report_markdown_includes_v1_readiness_without_hiding_other_sections():
    from atlas.reports.planning import render_markdown_report

    md = render_markdown_report({
        "source_reuse": {"total": 0, "by_tier": {}},
        "v1_readiness": {
            "status": "v1_complete_ready",
            "blocker_count": 0,
            "gates": [
                {
                    "id": "queue_clean",
                    "title": "Queue has no accidental test residue",
                    "status": "pass",
                }
            ],
        },
    })

    assert "## Source Reuse" in md
    assert "## V1 Readiness" in md
    assert "queue_clean" in md


def test_v1_readiness_report_can_reach_complete_status(monkeypatch):
    import atlas.reports.v1_readiness as readiness

    monkeypatch.setattr(readiness, "KIND_DIRS", {kind: Path("unused") for kind in readiness.EXPECTED_KINDS})
    monkeypatch.setattr(readiness, "search", lambda query, limit=1: [{"id": "cap-source-review"}])
    monkeypatch.setattr(readiness, "list_objects", lambda kind: [
        {"id": "ev-source", "source_candidate": {"id": "candidate"}}
    ] if kind == "evidence" else [])
    monkeypatch.setattr(readiness, "idea_alignment_report", lambda *args, **kwargs: {
        "posture": "strong_starting_point",
        "best_fit_candidates": [{"id": "candidate"}],
        "recommended_actions": ["Review candidate."],
    })
    monkeypatch.setattr("atlas.reports.idea_research.idea_research_plan", lambda *args, **kwargs: {
        "queue_enabled": False,
        "suggested_tasks": [{"topic": "Review candidate."}],
    })
    monkeypatch.setattr(readiness, "security_audit", lambda: {"status": "clean", "warnings": []})
    monkeypatch.setattr(readiness, "scan_state", lambda: {
        "scans": {
            "placeholder": {"status": "clean"},
            "bandit": {"status": "clean"},
            "pip-audit": {"status": "clean"},
        }
    })
    monkeypatch.setattr(readiness, "public_hygiene_report", lambda: {
        "status": "clean",
        "findings_count": 0,
        "tracked_runtime_file_count": 0,
    })
    monkeypatch.setattr(readiness, "cost_status", lambda: {
        "mode": "free_only",
        "policy": {"paid_api_enabled": False},
    })
    monkeypatch.setattr(readiness, "queue_status", lambda: {
        "total": 2,
        "by_status": {"needs_review": 2},
        "next_task": None,
    })
    monkeypatch.setattr(readiness, "service_status", lambda: {
        "stop": {"stop_requested": False},
        "worker": {"paused": False},
    })
    monkeypatch.setattr(readiness, "_scheduled_task_status", lambda: {
        "status": "pass",
        "installed": True,
        "hidden_window": True,
        "bounded": True,
        "ready": True,
        "last_task_result": 0,
    })
    monkeypatch.setattr(readiness, "_docs_gate", lambda: {
        "id": "truth_synced_docs",
        "title": "docs",
        "status": "pass",
        "evidence": "docs exist",
        "next_action": "",
    })

    report = readiness.v1_readiness_report()

    assert report["status"] == "v1_complete_ready"
    assert report["blocker_count"] == 0


def test_v1_readiness_accepts_no_installed_background_task(monkeypatch):
    import atlas.reports.v1_readiness as readiness

    monkeypatch.setattr(readiness, "_scheduled_task_status", lambda: {
        "available": True,
        "status": "attention",
        "installed": False,
    })

    gate = readiness._scheduled_task_gate()

    assert gate["status"] == "pass"
    assert "opt-in" in gate["evidence"]


def test_v1_readiness_accepts_safely_disabled_background_task(monkeypatch):
    import atlas.reports.v1_readiness as readiness

    monkeypatch.setattr(readiness, "_scheduled_task_status", lambda: {
        "available": True,
        "status": "pass",
        "installed": True,
        "hidden_window": True,
        "bounded": True,
        "state": "disabled",
        "disabled": True,
        "enabled_or_running": False,
        "last_task_result": 0,
    })

    gate = readiness._scheduled_task_gate()

    assert gate["status"] == "pass"
    assert "state: disabled" in gate["evidence"]


def test_v1_readiness_rejects_broken_background_status_script(monkeypatch):
    import atlas.reports.v1_readiness as readiness

    monkeypatch.setattr(readiness, "_scheduled_task_status", lambda: {
        "available": False,
        "status": "attention",
        "reason": "status script missing",
    })

    gate = readiness._scheduled_task_gate()

    assert gate["status"] == "attention"
    assert "status script missing" in gate["evidence"]


def test_list_objects_skips_opportunity_registry(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    opp_dir = tmp_path / "data" / "opportunities"
    opp_dir.mkdir(parents=True)
    (opp_dir / "opportunities.json").write_text('{"opportunities": [{"id": "aggregate"}]}', encoding="utf-8")
    files.write_object("opportunity", "opp-1", {"id": "opp-1", "title": "One"})

    assert [item["id"] for item in files.list_objects("opportunity")] == ["opp-1"]


def test_task_next_prefers_urgent(tmp_path):
    from atlas.research.task_log import enqueue_task, next_task
    from atlas.research.task_types import ResearchTask, TaskPriority, TaskType

    path = tmp_path / "tasks.jsonl"
    background = ResearchTask.create(type=TaskType.CUSTOM, topic="Background", priority=TaskPriority.BACKGROUND)
    urgent = ResearchTask.create(type=TaskType.CUSTOM, topic="Urgent", priority=TaskPriority.URGENT)

    enqueue_task(background, path=path)
    enqueue_task(urgent, path=path)

    assert next_task(path=path)["id"] == urgent.id
