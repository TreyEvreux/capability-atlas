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
        "system_profile": tmp_path / "data" / "system_profiles",
        "capability_area": tmp_path / "data" / "capability_areas",
        "capability_ranking": tmp_path / "data" / "capability_rankings",
        "goal_assembly": tmp_path / "data" / "goal_assemblies",
        "relation": tmp_path / "data" / "relations",
        "project_reality": tmp_path / "data" / "project_reality",
        "plan_intent": tmp_path / "data" / "plan_intents",
        "opportunity_matrix": tmp_path / "data" / "opportunity_matrices",
    }
    monkeypatch.setattr("atlas.reports.opportunity_discovery.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.capabilities.registry.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.reports.planning.list_objects", files.list_objects)
    return files


def test_opportunity_discovery_surfaces_concrete_next_moves(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("capability_area", "area-observability", {
        "id": "area-observability",
        "name": "Agent Observability",
        "keywords": ["observability", "tracing"],
    })
    files.write_object("opportunity_matrix", "matrix-public", {
        "id": "matrix-public",
        "target_project": "PublicProofProject",
        "rows": [
            {
                "candidate_ref": "ev-phoenix",
                "candidate_name": "Phoenix OpenTelemetry",
                "impact_score": 9,
                "effort_score": 4,
                "risk_score": 4,
                "confidence": 0.78,
                "plan_effect": "supports_existing_plan",
                "recommended_next_action": "Prototype trace export against one agent path.",
                "fit_rationale": "Maps to an explicit observability gap.",
                "capability_area_refs": ["area-observability"],
                "reuse_tier": "adapt_pattern",
                "missing_proof": ["Run a project-local prototype."],
            }
        ],
    })
    files.write_object("goal_assembly", "assembly-public", {
        "id": "assembly-public",
        "target_project": "PublicProofProject",
        "target_capability": "agent observability",
        "missing_pieces": ["Confirm exact integration surface."],
        "suggested_research_tasks": [
            {
                "priority": "stale_recheck",
                "type": "capability_review",
                "topic": "Refresh observability ranking before adoption.",
            }
        ],
    })
    for suffix in ["one", "two"]:
        files.write_object("evidence", f"ev-duplicate-{suffix}", {
            "id": f"ev-duplicate-{suffix}",
            "project_ref": "PublicProofProject",
            "summary": "Phoenix OpenTelemetry",
            "source_candidate": {
                "id": f"candidate-{suffix}",
                "title": "Phoenix OpenTelemetry",
                "source_ref": "https://github.com/Arize-ai/phoenix",
            },
        })

    from atlas.reports.opportunity_discovery import opportunity_discovery_report, render_opportunity_discovery_markdown

    report = opportunity_discovery_report(project_ref="PublicProofProject")
    types = {item["type"] for item in report["discoveries"]}

    assert report["status"] == "opportunities_found"
    assert "registry_gap" in types
    assert "project_candidate_match" in types
    assert "suggested_research_task" in types
    assert "assembly_proof_gap" in types
    assert "candidate_overlap" in types
    assert report["discoveries"][0]["priority"] in {"P1", "P2"}

    markdown = render_opportunity_discovery_markdown(report)
    assert "Atlas surfaced" in markdown
    assert "Phoenix OpenTelemetry" in markdown
    assert "does not browse, clone, install, execute code" in markdown


def test_opportunity_discovery_cli_markdown(monkeypatch, tmp_path, capsys):
    files = _patch_store(monkeypatch, tmp_path)
    files.write_object("capability_area", "area-security", {
        "id": "area-security",
        "name": "Agent Security",
        "keywords": ["security"],
    })

    from atlas.cli import main

    assert main(["report", "opportunity-discovery", "--markdown", "--project-ref", "PublicProofProject"]) == 0
    payload = capsys.readouterr().out
    assert "opportunity_discovery.md" in payload
    assert "registry_gap" in payload
    assert "PublicProofProject" in payload
