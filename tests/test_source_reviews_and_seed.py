from atlas.reports.seed import seed_sample_project_objects
from atlas.reports.source_review import initial_sample_project_source_reviews, source_review_summary
from atlas.store.files import list_objects, read_object


def test_initial_source_review_tiers_cover_expected_cases():
    summary = source_review_summary()

    assert summary["full_copy"] >= 1
    assert summary["copy_edit"] >= 1
    assert summary["adapt_pattern"] >= 1


def test_seed_writes_decision_packet(monkeypatch, tmp_path):
    import atlas.paths
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    # Patch module globals computed at import time.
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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"

    result = seed_sample_project_objects()

    assert result["written"]
    packets = list_objects("decision_packet")
    assert packets[0]["id"] == "dp-defer-durable-workflow-engine-p0"


def test_registry_baseline_seed_creates_multiple_ranked_areas(monkeypatch, tmp_path):
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    from atlas.reports.seed import seed_capability_registry_baseline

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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"

    result = seed_capability_registry_baseline(markdown=True)

    assert result["area_count"] == 8
    assert result["ranking_count"] == 8
    assert result["evidence_count"] >= 24
    assert len(result["markdown_paths"]) == 8
    assert len(list_objects("capability_area")) == 8
    assert len(list_objects("capability_ranking")) == 8
    assert any(area["id"] == "caparea-local-model-runtime" for area in list_objects("capability_area"))
    assert any(area["id"] == "caparea-retrieval-vector-memory" for area in list_objects("capability_area"))
    assert any(area["id"] == "caparea-browser-automation" for area in list_objects("capability_area"))
    assert any(area["id"] == "caparea-code-security-scanning" for area in list_objects("capability_area"))
    assert any(area["id"] == "caparea-web-app-scaffolding" for area in list_objects("capability_area"))
    top_by_area = {
        ranking["capability_area_ref"]: ranking["ranked_candidates"][0]["candidate_name"]
        for ranking in list_objects("capability_ranking")
    }
    assert top_by_area["caparea-retrieval-vector-memory"] == "Chroma"
    assert top_by_area["caparea-browser-automation"] == "Playwright"
    assert top_by_area["caparea-code-security-scanning"] == "Gitleaks"
    assert top_by_area["caparea-web-app-scaffolding"] == "Next.js"
    for ranking in list_objects("capability_ranking"):
        assert ranking["ranked_candidates"]
        assert ranking["context_winners"]


def test_source_review_cli_accepts_reference_only_decision(monkeypatch, tmp_path, capsys):
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    from atlas.cli import main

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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"

    result = main([
        "source-review",
        "add",
        "--id",
        "qa-manual-source",
        "--source",
        "https://example.com/system",
        "--candidate-for",
        "Manual source review flow",
        "--reuse-tier",
        "reference_only",
        "--decision",
        "reference_only",
        "--reason",
        "CLI smoke test source should be reference only.",
    ])
    capsys.readouterr()

    assert result == 0
    review = read_object("source_review", "qa-manual-source")
    assert review["reuse_tier"] == "reference_only"
    assert review["decision"] == "cite_only"


def test_registry_seed_baseline_cli(monkeypatch, tmp_path, capsys):
    import json
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    from atlas.cli import main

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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"

    assert main(["registry", "seed-baseline", "--markdown"]) == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["saved"] is True
    assert payload["area_count"] == 8
    assert payload["ranking_count"] == 8
    assert payload["markdown_paths"]
