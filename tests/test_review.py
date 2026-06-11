from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
    import atlas.store.audit as audit
    import atlas.store.evidence_ledger as evidence_ledger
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
    audit.AUDIT_FILE = tmp_path / "data" / "audit" / "audit_log.jsonl"
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    return files, audit


def test_review_queue_and_mark_write_audit(monkeypatch, tmp_path):
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.review import mark_reviewed, review_queue

    files, audit = _patch_store(monkeypatch, tmp_path)
    seed_sample_project_objects()

    queue = review_queue()
    assert any(item["id"] == "dp-defer-durable-workflow-engine-p0" for item in queue["items"])
    assert any(item["id"] == "opp-atlas-reuse-sample_project-fit-briefs" for item in queue["items"])

    result = mark_reviewed(
        "decision_packet",
        "dp-defer-durable-workflow-engine-p0",
        status="accepted",
        reviewed_by="operator",
        reason="Good first packet.",
    )

    assert result["success"] is True
    packet = files.read_object("decision_packet", "dp-defer-durable-workflow-engine-p0")
    assert packet["status"] == "accepted"
    assert packet["review_reason"] == "Good first packet."
    events = audit.read_audit_log()
    assert events[-1]["event"] == "REVIEW_MARKED"
    assert events[-1]["object_id"] == "dp-defer-durable-workflow-engine-p0"


def test_review_cli_mark(monkeypatch, tmp_path, capsys):
    import json
    import atlas.store.audit as audit
    import atlas.store.files as files
    from atlas.cli import main
    from atlas.reports.seed import seed_sample_project_objects

    _patch_store(monkeypatch, tmp_path)
    seed_sample_project_objects()

    assert main(["review", "list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["total"] >= 1

    assert main([
        "review",
        "mark",
        "opportunity",
        "opp-atlas-reuse-sample_project-fit-briefs",
        "--status",
        "deferred",
        "--reason",
        "Wait until next worker slice.",
    ]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["success"] is True
    opportunity = files.read_object("opportunity", "opp-atlas-reuse-sample_project-fit-briefs")
    assert opportunity["decision_status"] == "deferred"
    assert audit.read_audit_log()[-1]["status"] == "deferred"
