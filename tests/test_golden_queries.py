from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"


def test_golden_queries_pass_on_seed(monkeypatch, tmp_path):
    from atlas.evals.golden_queries import run_golden_queries
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.reports.source_review import write_initial_sample_project_source_reviews

    _patch_store(monkeypatch, tmp_path)
    write_initial_sample_project_source_reviews()
    seed_sample_project_objects()

    result = run_golden_queries()

    assert result["success"] is True
    assert result["failed"] == 0


def test_golden_queries_cli(monkeypatch, tmp_path, capsys):
    import json
    from atlas.cli import main
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.reports.source_review import write_initial_sample_project_source_reviews

    _patch_store(monkeypatch, tmp_path)
    write_initial_sample_project_source_reviews()
    seed_sample_project_objects()

    assert main(["eval", "golden-queries"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["success"] is True
