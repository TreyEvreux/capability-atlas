from pathlib import Path

import pytest


def _patch_store(monkeypatch, tmp_path: Path):
    import atlas.store.files as files

    monkeypatch.setattr(files, "KIND_DIRS", {
        "relation": tmp_path / "data" / "relations",
    })
    return files


def test_upsert_and_find_relation(monkeypatch, tmp_path):
    from atlas.store.relations import find_relations, upsert_relation

    _patch_store(monkeypatch, tmp_path)
    relation = upsert_relation(
        from_kind="capability",
        from_id="cap-source-review",
        relation="satisfies_goal",
        to_kind="goal",
        to_id="goal-atlas-p0-proof",
        evidence_refs=["ev-sample_project-tooling-adoption"],
        confidence="medium",
        status="accepted",
    )

    found = find_relations(object_kind="capability", object_id="cap-source-review")

    assert relation["id"].startswith("rel-satisfies-goal-")
    assert found[0]["to_id"] == "goal-atlas-p0-proof"
    assert found[0]["evidence_refs"] == ["ev-sample_project-tooling-adoption"]


def test_relation_rejects_unknown_relation(monkeypatch, tmp_path):
    from atlas.store.relations import upsert_relation

    _patch_store(monkeypatch, tmp_path)

    with pytest.raises(ValueError, match="unsupported relation"):
        upsert_relation(
            from_kind="capability",
            from_id="cap-source-review",
            relation="vibes_with",
            to_kind="goal",
            to_id="goal-atlas-p0-proof",
        )


def test_relation_cli_add_and_list(monkeypatch, tmp_path, capsys):
    import json

    from atlas.cli import main

    _patch_store(monkeypatch, tmp_path)

    assert main([
        "relation",
        "add",
        "--from-kind",
        "capability",
        "--from-id",
        "cap-source-review",
        "--relation",
        "satisfies_goal",
        "--to-kind",
        "goal",
        "--to-id",
        "goal-atlas-p0-proof",
        "--evidence",
        "ev-sample_project-tooling-adoption",
    ]) == 0
    added = json.loads(capsys.readouterr().out)
    assert added["relation"] == "satisfies_goal"

    assert main(["relation", "for", "goal", "goal-atlas-p0-proof"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["relations"][0]["from_id"] == "cap-source-review"


def test_relation_summary_groups_relations(monkeypatch, tmp_path):
    from atlas.graph.query import relation_summary
    from atlas.store.relations import upsert_relation

    _patch_store(monkeypatch, tmp_path)
    upsert_relation(
        from_kind="capability",
        from_id="cap-source-review",
        relation="satisfies_goal",
        to_kind="goal",
        to_id="goal-atlas-p0-proof",
    )
    upsert_relation(
        from_kind="capability",
        from_id="cap-source-review",
        relation="mechanically_proven_by",
        to_kind="evidence",
        to_id="ev-sample_project-tooling-adoption",
    )

    summary = relation_summary("capability", "cap-source-review")

    assert summary["total"] == 2
    assert summary["by_relation"] == {"mechanically_proven_by": 1, "satisfies_goal": 1}
