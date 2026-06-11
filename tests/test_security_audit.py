from pathlib import Path


def _patch_runtime(monkeypatch, tmp_path: Path):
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
        "relation": tmp_path / "data" / "relations",
    }
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"


def test_security_audit_reports_core_controls(monkeypatch, tmp_path):
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.reports.source_review import write_initial_sample_project_source_reviews
    from atlas.security.audit import security_audit

    _patch_runtime(monkeypatch, tmp_path)
    write_initial_sample_project_source_reviews()
    seed_sample_project_objects()

    report = security_audit()

    assert report["url_policy"]["localhost_blocked"] is True
    assert report["url_policy"]["file_url_blocked"] is True
    assert report["mcp_surface"]["write_tools_exposed"] == []
    assert "promote_claim" in report["mcp_surface"]["forbidden_tools"]
    assert report["source_reviews"]["total"] >= 1
    assert "task intake and worker execution" in report["task_queue"]["security_gate"]


def test_security_audit_cli(monkeypatch, tmp_path, capsys):
    import json
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)

    assert main(["security", "audit"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["url_policy"]["localhost_blocked"] is True
