from pathlib import Path


def _patch_runtime(monkeypatch, tmp_path: Path):
    import atlas.store.audit as audit
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    import atlas.store.opportunities as opportunities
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
    audit.AUDIT_FILE = tmp_path / "data" / "audit" / "audit_log.jsonl"
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    opportunities.OPPORTUNITY_DIR = tmp_path / "data" / "opportunities"
    opportunities.OPPORTUNITY_FILE = opportunities.OPPORTUNITY_DIR / "opportunities.json"
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"
    return files


def test_agent_context_filters_unverified_by_default(monkeypatch, tmp_path):
    from atlas.agent_interface import agent_context
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.schemas.core import Evidence

    files = _patch_runtime(monkeypatch, tmp_path)
    seed_sample_project_objects()
    files.write_object("evidence", "ev-unverified-agent", Evidence(
        id="ev-unverified-agent",
        source_type="url",
        source_ref="https://example.com",
        summary="Atlas agent unverified unique-source",
    ).to_dict())

    filtered = agent_context("unique-source", limit=5)
    assert filtered["search_results"] == []
    assert filtered["visibility"]["unverified_results_excluded"] == 1

    included = agent_context("unique-source", include_unverified=True, limit=5)
    assert included["search_results"][0]["id"] == "ev-unverified-agent"
    assert included["search_results"][0]["trust_marker"] == "unverified"


def test_agent_request_research_task(monkeypatch, tmp_path):
    from atlas.agent_interface import request_research_task
    from atlas.research.task_log import current_tasks

    _patch_runtime(monkeypatch, tmp_path)
    result = request_research_task(
        "Research project blocker",
        task_type="link_review",
        priority="urgent",
        requested_by="ExampleProject",
        project_ref="ExampleProject",
        provided_links=["https://example.com"],
    )

    assert result["success"] is True
    assert result["task"]["allowed_sources"] == ["provided_links"]
    assert result["queue"]["total"] == 1
    tasks = current_tasks()
    assert tasks[0]["requested_by"] == "ExampleProject"
    assert tasks[0]["priority"] == "urgent"
    assert result["security_gate"]["ok"] is True
    assert result["cost_gate"]["ok"] is True
    assert result["task"]["budget"]["max_cost_usd"] == 0.0


def test_agent_request_blocks_unsafe_link(monkeypatch, tmp_path):
    from atlas.agent_interface import request_research_task

    _patch_runtime(monkeypatch, tmp_path)
    result = request_research_task(
        "Unsafe local fetch",
        task_type="link_review",
        priority="urgent",
        requested_by="ExampleProject",
        provided_links=["http://127.0.0.1:9999/source"],
    )

    assert result["success"] is False
    assert result["error"] == "security gate blocked task intake"
    assert result["security_gate"]["findings"][0]["risk"] == "blocked_url"


def test_agent_cli_context_and_request(monkeypatch, tmp_path, capsys):
    import json
    from atlas.cli import main
    from atlas.reports.seed import seed_sample_project_objects

    _patch_runtime(monkeypatch, tmp_path)
    seed_sample_project_objects()

    assert main(["agent", "context", "source review", "--limit", "2"]) == 0
    context = json.loads(capsys.readouterr().out)
    assert context["query"] == "source review"
    assert "search_results" in context

    assert main([
        "agent",
        "request",
        "Need focused research",
        "--priority",
        "urgent",
        "--requested-by",
        "ExampleProject",
        "--project-ref",
        "ExampleProject",
    ]) == 0
    request = json.loads(capsys.readouterr().out)
    assert request["success"] is True
    assert request["task"]["project_ref"] == "ExampleProject"
