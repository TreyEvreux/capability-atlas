import json
from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    import atlas.research.task_log as task_log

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
        "relation": tmp_path / "data" / "relations",
    }
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"
    return files


def test_idea_alignment_ranks_saved_source_candidates(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.reports.idea_alignment import idea_alignment_report

    files.write_object("evidence", "ev-source", {
        "id": "ev-source",
        "source_type": "github",
        "source_ref": "https://github.com/example/research-agent",
        "summary": "research-agent",
        "project_ref": "Atlas",
        "risk_flags": [],
        "source_candidate": {
            "id": "cand-agent",
            "title": "research-agent",
            "source_type": "github",
            "source_ref": "https://github.com/example/research-agent",
            "recommended_reuse_tier": "copy_edit",
            "metadata": {"description": "Agent research system", "license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "missing_proof": ["Dependencies have not been audited."],
            "intelligence": {
                "score": 86,
                "confidence": "high",
                "strengths": ["License metadata present: MIT.", "Test surface observed: 12 test-like files."],
                "weaknesses": [],
                "risk_flags": [],
                "next_actions": ["Audit dependency manifests before adopting or copying code."],
            },
        },
    })
    files.write_object("capability", "cap-research-agent", {
        "id": "cap-research-agent",
        "name": "Research agent",
        "summary": "Runs source research for agent systems.",
    })

    report = idea_alignment_report("agent research system", project_ref="Atlas")

    assert report["posture"] == "strong_starting_point"
    assert report["best_fit_candidates"][0]["candidate_id"] == "cand-agent"
    assert report["swot"]["strengths"]
    assert report["recommended_actions"]
    assert "Dependencies have not been audited." in report["missing_proof"]


def test_idea_alignment_markdown_and_cli(monkeypatch, tmp_path, capsys):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.cli import main
    from atlas.reports.idea_alignment import render_idea_alignment_markdown

    files.write_object("evidence", "ev-source", {
        "id": "ev-source",
        "source_type": "huggingface_model",
        "source_ref": "https://huggingface.co/example/model",
        "summary": "speech model",
        "source_candidate": {
            "id": "cand-model",
            "title": "speech model",
            "source_type": "huggingface_model",
            "source_ref": "https://huggingface.co/example/model",
            "recommended_reuse_tier": "reference_only",
            "policy": {"ok": True, "risk_flags": ["binary_or_pickle_weight_files_require_safe_loading_review"]},
            "missing_proof": ["No model artifact was executed."],
            "intelligence": {
                "score": 58,
                "confidence": "medium",
                "strengths": ["Safetensors signal present."],
                "weaknesses": ["Maintenance freshness appears stale."],
                "risk_flags": ["binary_or_pickle_weight_files_require_safe_loading_review"],
                "next_actions": ["Review model-loading safety before local use."],
            },
        },
    })

    assert main(["idea", "align", "speech model product", "--markdown", "--write"]) == 0
    payload = capsys.readouterr().out
    assert "markdown_path" in payload
    assert (tmp_path / "generated" / "reports").exists()

    from atlas.reports.idea_alignment import idea_alignment_report

    md = render_idea_alignment_markdown(idea_alignment_report("speech model product"))
    assert "Idea Alignment Brief" in md
    assert "SWOT Lens" in md


def test_idea_alignment_keeps_global_candidates_but_filters_other_projects(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.reports.idea_alignment import idea_alignment_report

    files.write_object("evidence", "ev-global", {
        "id": "ev-global",
        "source_type": "github",
        "source_ref": "https://github.com/example/browser-tool",
        "summary": "Browser automation library",
        "source_candidate": {
            "id": "cand-global",
            "title": "Global Browser Tool",
            "source_type": "github",
            "source_ref": "https://github.com/example/browser-tool",
            "recommended_reuse_tier": "adapt_pattern",
            "metadata": {"description": "Browser automation for web testing", "license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "missing_proof": ["Validate target browser tasks."],
            "intelligence": {
                "score": 80,
                "confidence": "seeded_baseline",
                "strengths": ["browser automation", "web testing"],
                "weaknesses": [],
                "risk_flags": [],
                "next_actions": [],
            },
        },
    })
    files.write_object("evidence", "ev-other", {
        "id": "ev-other",
        "source_type": "github",
        "source_ref": "https://github.com/example/browser-other",
        "summary": "Other project browser automation library",
        "project_ref": "OtherProject",
        "source_candidate": {
            "id": "cand-other",
            "title": "Other Project Browser Tool",
            "source_type": "github",
            "source_ref": "https://github.com/example/browser-other",
            "recommended_reuse_tier": "copy_edit",
            "metadata": {"description": "Browser automation for a different project", "license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "missing_proof": [],
            "intelligence": {
                "score": 95,
                "confidence": "high",
                "strengths": ["browser automation"],
                "weaknesses": [],
                "risk_flags": [],
                "next_actions": [],
            },
        },
    })
    files.write_object("opportunity", "opp-other", {
        "id": "opp-other",
        "title": "Other Project browser automation opportunity",
        "summary": "Browser automation item from a different project.",
        "project_ref": "OtherProject",
    })
    files.write_object("opportunity", "opp-atlas", {
        "id": "opp-atlas",
        "title": "Atlas browser automation opportunity",
        "summary": "Browser automation item for Atlas.",
        "project_ref": "Atlas",
    })

    report = idea_alignment_report("browser automation for Atlas", project_ref="Atlas")

    candidate_ids = [item["candidate_id"] for item in report["best_fit_candidates"]]
    related_ids = [item["id"] for item in report["related_atlas_objects"]]
    assert "cand-global" in candidate_ids
    assert "cand-other" not in candidate_ids
    assert "opp-atlas" in related_ids
    assert "opp-other" not in related_ids


def test_idea_research_plan_and_queue(monkeypatch, tmp_path, capsys):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.cli import main
    from atlas.research.task_log import current_tasks

    files.write_object("evidence", "ev-source", {
        "id": "ev-source",
        "source_type": "github",
        "source_ref": "https://github.com/example/research-agent",
        "summary": "research-agent",
        "source_candidate": {
            "id": "cand-agent",
            "title": "research-agent",
            "source_type": "github",
            "source_ref": "https://github.com/example/research-agent",
            "recommended_reuse_tier": "copy_edit",
            "policy": {"ok": True, "risk_flags": []},
            "missing_proof": ["Dependency manifests were found but vulnerabilities have not been audited."],
            "intelligence": {
                "score": 84,
                "confidence": "high",
                "strengths": ["License metadata present: MIT."],
                "weaknesses": [],
                "risk_flags": [],
                "next_actions": ["Audit dependency manifests before adopting or copying code."],
            },
        },
    })

    assert main([
        "idea",
        "research",
        "agent research system",
        "--project-ref",
        "Atlas",
        "--max-tasks",
        "2",
    ]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["queue_enabled"] is False
    assert plan["suggested_tasks"][0]["task_type"] == "dependency_review"
    assert current_tasks() == []

    assert main([
        "idea",
        "research",
        "agent research system",
        "--project-ref",
        "Atlas",
        "--max-tasks",
        "2",
        "--queue",
    ]) == 0
    queued = json.loads(capsys.readouterr().out)
    assert queued["queue_enabled"] is True
    assert queued["created_count"] == 2
    tasks = current_tasks()
    assert len(tasks) == 2
    assert tasks[0]["requested_by"] == "Atlas idea alignment"
    assert tasks[0]["budget"]["max_cost_usd"] == 0.0

    assert main([
        "idea",
        "research",
        "agent research system",
        "--project-ref",
        "Atlas",
        "--max-tasks",
        "2",
        "--queue",
    ]) == 0
    duplicate = json.loads(capsys.readouterr().out)
    assert duplicate["created_count"] == 0
    assert duplicate["skipped_count"] == 2
