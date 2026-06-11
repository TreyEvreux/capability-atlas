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
    monkeypatch.setattr("atlas.capabilities.registry.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.capabilities.registry.read_object", files.read_object)
    monkeypatch.setattr("atlas.capabilities.registry.write_object", files.write_object)
    monkeypatch.setattr("atlas.project.goal_assembly.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.project.goal_assembly.read_object", files.read_object)
    monkeypatch.setattr("atlas.project.goal_assembly.write_object", files.write_object)
    monkeypatch.setattr("atlas.reports.goal_assembly.list_objects", files.list_objects)
    return files


def test_goal_assembly_uses_project_reality_and_capability_rankings(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking
    from atlas.project.goal_assembly import build_goal_assembly, save_goal_assembly
    from atlas.reports.goal_assembly import goal_assembly_report, render_goal_assembly_markdown

    files.write_object("project_reality", "prj-sample_project", {
        "id": "prj-sample_project",
        "project_ref": "ExampleProject-v2",
        "project_path": "C:/ExampleProject",
        "source_ref": "inspector",
        "capability_inventory": [
            {
                "name": "Existing OpenTelemetry dependency",
                "summary": "Project already includes opentelemetry-api, but lacks agent run tracing.",
            }
        ],
    })
    files.write_object("plan_intent", "plan-sample_project", {
        "id": "plan-sample_project",
        "project_ref": "ExampleProject-v2",
        "source_refs": ["PLAN.md"],
        "active_goals": ["make agent runs observable with tracing and evals"],
        "known_gaps": ["missing agent observability and trace review"],
    })
    files.write_object("evidence", "ev-phoenix", {
        "id": "ev-phoenix",
        "project_ref": "ExampleProject-v2",
        "source_ref": "https://github.com/Arize-ai/phoenix",
        "summary": "Phoenix provides OpenTelemetry tracing, evals, and agent observability.",
        "captured_at": "2026-06-05T00:00:00Z",
        "source_candidate": {
            "id": "phoenix",
            "title": "Arize Phoenix",
            "source_type": "github",
            "source_ref": "https://github.com/Arize-ai/phoenix",
            "recommended_reuse_tier": "adapt_pattern",
            "metadata": {"license": "Apache-2.0"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 92, "confidence": "high", "strengths": ["agent observability", "tracing", "evals"]},
            "missing_proof": ["Prototype trace export against ExampleProject agent runs."],
        },
    })
    area = create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals", "OpenTelemetry"],
    )
    save_capability_area(area)
    ranking, profiles = build_capability_ranking(area, project_ref="ExampleProject-v2")
    save_capability_ranking(ranking, profiles)
    files.write_object("opportunity_matrix", "matrix-sample_project", {
        "id": "matrix-sample_project",
        "target_project": "ExampleProject-v2",
        "project_reality_ref": "prj-sample_project",
        "plan_intent_ref": "plan-sample_project",
        "rows": [{
            "candidate_name": "Arize Phoenix",
            "candidate_ref": "ev-phoenix",
            "capability_area_refs": ["caparea-agent-observability"],
            "plan_effect": "supports_existing_plan",
            "fit_rationale": "Phoenix maps to the observability gap.",
            "recommended_next_action": "Prototype trace export.",
            "confidence": 0.82,
            "missing_proof": ["Prototype trace export against ExampleProject agent runs."],
        }],
    })

    assembly = build_goal_assembly(project_ref="ExampleProject-v2", target_capability="agent observability tracing")
    payload = assembly.to_dict()
    save_goal_assembly(assembly)
    markdown = render_goal_assembly_markdown(payload)
    report = goal_assembly_report()

    assert payload["capability_area_refs"] == ["caparea-agent-observability"]
    assert payload["recommended_candidates"][0]["candidate_name"] == "Arize Phoenix"
    assert payload["existing_project_pieces"]
    assert "Prototype trace export against ExampleProject agent runs." in payload["missing_pieces"]
    assert "## Assembly Path" in markdown
    assert report["total"] == 1


def test_goal_assembly_respects_opportunity_matrix_order(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking
    from atlas.project.goal_assembly import build_goal_assembly

    files.write_object("project_reality", "prj-public-proof", {
        "id": "prj-public-proof",
        "project_ref": "PublicProofProject",
        "capability_inventory": [
            {"name": "opentelemetry-api", "summary": "Existing OpenTelemetry dependency."}
        ],
    })
    files.write_object("plan_intent", "plan-public-proof", {
        "id": "plan-public-proof",
        "project_ref": "PublicProofProject",
        "active_goals": ["agent observability and durable workflow"],
        "known_gaps": ["agent traces are missing and approval persistence is immature"],
    })
    files.write_object("evidence", "ev-public-phoenix", {
        "id": "ev-public-phoenix",
        "project_ref": "PublicProofProject",
        "summary": "Phoenix OpenTelemetry tracing and eval observability.",
        "source_candidate": {
            "id": "phoenix",
            "title": "Phoenix OpenTelemetry",
            "source_type": "web",
            "source_ref": "https://arize.com/docs/phoenix/",
            "recommended_reuse_tier": "adapt_pattern",
            "metadata": {"license": "Apache-2.0"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 88, "confidence": "high", "strengths": ["agent observability", "tracing", "evals"]},
            "missing_proof": ["Prototype trace export."],
            "capability_area_refs": ["caparea-public-agent-observability"],
        },
    })
    files.write_object("evidence", "ev-public-langgraph", {
        "id": "ev-public-langgraph",
        "project_ref": "PublicProofProject",
        "summary": "LangGraph workflow persistence and human approval.",
        "source_candidate": {
            "id": "langgraph",
            "title": "LangGraph human-in-the-loop persistence",
            "source_type": "web",
            "source_ref": "https://docs.langchain.com/oss/python/langgraph/human-in-the-loop",
            "recommended_reuse_tier": "reference_only",
            "metadata": {"license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 95, "confidence": "high", "strengths": ["workflow", "persistence", "human approval"]},
            "missing_proof": ["Prove a restart-safe approval checkpoint."],
            "capability_area_refs": ["caparea-public-agent-workflow"],
        },
    })

    for area in [
        create_capability_area(
            area_id="caparea-public-agent-observability",
            name="Public Agent Observability",
            description="Tracing and eval visibility.",
            keywords=["agent observability", "tracing", "evals", "OpenTelemetry"],
        ),
        create_capability_area(
            area_id="caparea-public-agent-workflow",
            name="Public Agent Workflow",
            description="Durable approval workflow.",
            keywords=["workflow", "persistence", "human", "approval", "LangGraph"],
        ),
    ]:
        save_capability_area(area)
        ranking, profiles = build_capability_ranking(area, project_ref="PublicProofProject")
        save_capability_ranking(ranking, profiles)

    files.write_object("opportunity_matrix", "matrix-public-proof", {
        "id": "matrix-public-proof",
        "target_project": "PublicProofProject",
        "project_reality_ref": "prj-public-proof",
        "plan_intent_ref": "plan-public-proof",
        "rows": [
            {
                "rank": 1,
                "candidate_name": "Phoenix OpenTelemetry",
                "candidate_ref": "ev-public-phoenix",
                "capability_area_refs": ["caparea-public-agent-observability"],
                "plan_effect": "supports_existing_plan",
                "recommended_next_action": "Prototype tracing first.",
                "fit_rationale": "Phoenix maps to the concrete tracing gap.",
                "confidence": 0.9,
                "missing_proof": ["Prototype trace export."],
            },
            {
                "rank": 2,
                "candidate_name": "LangGraph human-in-the-loop persistence",
                "candidate_ref": "ev-public-langgraph",
                "capability_area_refs": ["caparea-public-agent-workflow"],
                "plan_effect": "warns_against_current_plan",
                "recommended_next_action": "Avoid replacing workflow architecture yet.",
                "fit_rationale": "LangGraph is relevant but too large for the first step.",
                "confidence": 0.9,
                "missing_proof": ["Prove a restart-safe approval checkpoint."],
            },
        ],
    })

    assembly = build_goal_assembly(
        project_ref="PublicProofProject",
        target_capability="agent observability workflow upgrade",
    )

    assert assembly.recommended_candidates[0]["candidate_name"] == "Phoenix OpenTelemetry"
    assert assembly.assembly_steps[2].startswith("Evaluate `Phoenix OpenTelemetry`")
