from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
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
    return files


def test_plan_reality_reports_unknown_not_green(monkeypatch, tmp_path):
    from atlas.schemas.core import Capability, ProjectGoal
    from atlas.validation.plan_reality import validate_plan_reality

    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("capability", "cap-descriptive", Capability(
        id="cap-descriptive",
        name="Descriptive Internal Capability",
        kind="internal",
        category="planning",
        summary="Satisfies descriptive need.",
        source_ref="descriptive source, not a path",
        status="active",
        trust_tier="system_verified",
    ).to_dict())
    files.write_object("goal", "goal-one", ProjectGoal(
        id="goal-one",
        project="Project",
        goal="Use descriptive need.",
        source_ref="plan",
        needed_capabilities=["descriptive need", "missing need"],
    ).to_dict())

    report = validate_plan_reality(project_ref="Project")

    assert report["summary"]["needs_missing"] == 1
    assert report["summary"]["needs_evidence_backed"] == 0
    assert report["summary"]["internal_capabilities_unknown"] == 1
    cap = report["internal_capabilities"][0]
    assert cap["mechanical_status"] == "unknown"


def test_plan_reality_checks_existing_relative_path(monkeypatch, tmp_path):
    from atlas.schemas.core import Capability
    from atlas.validation.plan_reality import validate_plan_reality

    files = _patch_store(monkeypatch, tmp_path)
    atlas_dir = tmp_path / "atlas"
    atlas_dir.mkdir()
    (atlas_dir / "thing.py").write_text("VALUE = 1\n", encoding="utf-8")
    files.write_object("capability", "cap-file", Capability(
        id="cap-file",
        name="File capability",
        kind="internal",
        category="inventory",
        summary="Has a file.",
        source_ref="atlas/thing.py",
        status="active",
        trust_tier="system_verified",
    ).to_dict())

    report = validate_plan_reality()

    assert report["internal_capabilities"][0]["mechanical_status"] == "proven_exists"


def test_validate_cli_plan_reality(monkeypatch, tmp_path, capsys):
    import json
    from atlas.cli import main
    from atlas.reports.seed import seed_sample_project_objects

    _patch_store(monkeypatch, tmp_path)
    seed_sample_project_objects()

    assert main(["validate", "plan-reality", "--project-ref", "Capability Atlas"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["project_ref"] == "Capability Atlas"
    assert "summary" in report
