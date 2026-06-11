import json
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
    monkeypatch.setattr("atlas.project.opportunity_matrix.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.project.opportunity_matrix.read_object", files.read_object)
    monkeypatch.setattr("atlas.project.opportunity_matrix.write_object", files.write_object)
    monkeypatch.setattr("atlas.project.inspector.write_object", files.write_object)
    monkeypatch.setattr("atlas.project.plans.write_object", files.write_object)
    monkeypatch.setattr("atlas.capabilities.registry.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.capabilities.registry.read_object", files.read_object)
    monkeypatch.setattr("atlas.capabilities.registry.write_object", files.write_object)
    monkeypatch.setattr("atlas.reports.opportunity_matrix.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.evals.quality.list_objects", files.list_objects)
    return files


def _write_inspector_artifacts(root: Path):
    root.mkdir(parents=True)
    (root / "trust_envelope.json").write_text(json.dumps({
        "inspector_version": "2.0.0",
        "scan_timestamp": "2026-05-13T04:07:43Z",
        "commit_sha": "abc123",
        "depth_level": "deep",
        "project_path": str(root.parent),
        "files_scanned": 12,
        "languages_parsed": ["python"],
        "tool_availability": {"semgrep": "ok", "gitleaks": "ok"},
        "limitations": [{"area": "tests", "detail": "coverage mapping failed"}],
    }), encoding="utf-8")
    (root / "analysis_status.json").write_text(json.dumps({
        "limitations": [{"area": "dependency_scan", "detail": "offline DB only"}],
        "errors": ["Test mapping failed"],
    }), encoding="utf-8")
    (root / "health_score.json").write_text(json.dumps({"score": 41, "grade": "F", "scoring_scope": "product_first_party"}), encoding="utf-8")
    (root / "dependency_scan.json").write_text(json.dumps({
        "statistics": {"total_dependencies": 2, "total_vulnerabilities": 0, "data_source": "offline_db_only"},
        "dependencies": [
            {"name": "opentelemetry-api", "version": "1.20", "ecosystem": "pypi", "file_path": "pyproject.toml"},
            {"name": "fastapi", "version": "0.100", "ecosystem": "pypi", "license": "MIT", "file_path": "pyproject.toml"},
        ],
    }), encoding="utf-8")
    (root / "strategic_review.json").write_text(json.dumps({
        "risk_intersections": [{
            "title": "Security issue in agent worker",
            "category": "risk_intersection",
            "severity": "critical",
            "evidence": ["File: sample_project/worker.py"],
            "impact": "Agent safety review is risky without traceability",
            "recommendation": "Add tracing and guardrail tests before expansion",
        }],
        "blockers": [{
            "title": "Circular dependency blocks workflow extraction",
            "category": "blocker",
            "severity": "high",
            "evidence": ["Cycle: agent -> workflow -> agent"],
            "impact": "Blocks clean durable workflow design",
            "recommendation": "Create adapter boundary",
        }],
        "quick_wins": [],
        "metrics_dashboard": {
            "security_exposure": {"critical": 1, "total": 2},
            "dead_code_pct": {"dead_functions": 4},
        },
    }), encoding="utf-8")


def test_inspector_intake_keeps_raw_findings_candidate(tmp_path):
    from atlas.project.inspector import build_project_reality_from_inspector

    artifacts = tmp_path / "inspector"
    _write_inspector_artifacts(artifacts)

    packet = build_project_reality_from_inspector(str(artifacts), project_ref="ExampleProject-v2")
    payload = packet.to_dict()

    assert payload["project_ref"] == "ExampleProject-v2"
    assert payload["candidate_findings"]
    assert payload["candidate_findings"][0]["trust_status"] == "candidate"
    assert payload["verified_findings"] == []
    assert payload["scan_profile"]["caveats"]
    assert "opentelemetry-api" in {item["name"] for item in payload["capability_inventory"]}


def test_plan_intent_extracts_intent_without_claiming_reality(tmp_path):
    from atlas.project.plans import build_plan_intent_packet

    doc = tmp_path / "ROADMAP.md"
    doc.write_text(
        "# Roadmap\n"
        "- Goal: improve agent observability and tracing.\n"
        "- Gap: missing red-team guardrail evaluation for tool calls.\n"
        "- Constraint: must stay governed and low cost.\n"
        "- Defer: full autonomous discovery until later.\n",
        encoding="utf-8",
    )

    packet = build_plan_intent_packet([str(doc)], project_ref="ExampleProject-v2")

    assert packet.active_goals
    assert packet.known_gaps
    assert packet.stated_constraints
    assert "intent" in packet.scan_notes[0].lower()


def test_opportunity_matrix_links_project_plan_and_research(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.project.inspector import build_project_reality_from_inspector, save_project_reality
    from atlas.project.opportunity_matrix import build_opportunity_matrix, save_opportunity_matrix
    from atlas.project.plans import build_plan_intent_packet, save_plan_intent
    from atlas.capabilities.registry import create_capability_area, save_capability_area
    from atlas.evals.quality import evaluate_opportunity_matrix_payload

    artifacts = tmp_path / "inspector"
    _write_inspector_artifacts(artifacts)
    project = build_project_reality_from_inspector(str(artifacts), project_ref="ExampleProject-v2")
    save_project_reality(project)

    doc = tmp_path / "PLAN.md"
    doc.write_text(
        "- Goal: make agent runs observable with tracing and evals.\n"
        "- Gap: missing prompt injection and red-team security tests.\n"
        "- Roadmap: add durable human approval workflows.\n",
        encoding="utf-8",
    )
    plan = build_plan_intent_packet([str(doc)], project_ref="ExampleProject-v2")
    save_plan_intent(plan)
    save_capability_area(create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals", "OpenTelemetry"],
    ))

    files.write_object("evidence", "ev-candidate-phoenix", {
        "id": "ev-candidate-phoenix",
        "project_ref": "ExampleProject-v2",
        "summary": "Phoenix OpenTelemetry tracing and eval observability",
        "source_candidate": {
            "id": "phoenix",
            "title": "Phoenix OpenTelemetry",
            "source_type": "web",
            "source_ref": "https://arize.com/docs/phoenix/",
            "recommended_reuse_tier": "adapt_pattern",
            "metadata": {"license": "Apache-2.0"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"confidence": "high", "score": 88, "strengths": ["tracing", "evals"]},
            "missing_proof": ["Prototype trace export in ExampleProject."],
        },
    })
    files.write_object("evidence", "ev-candidate-promptfoo", {
        "id": "ev-candidate-promptfoo",
        "project_ref": "ExampleProject-v2",
        "summary": "Promptfoo red-team prompt injection security tests",
        "source_candidate": {
            "id": "promptfoo",
            "title": "Promptfoo red-team",
            "source_type": "web",
            "source_ref": "https://www.promptfoo.dev/docs/red-team/quickstart/",
            "recommended_reuse_tier": "reference_only",
            "metadata": {"license": "MIT"},
            "policy": {"ok": True, "risk_flags": ["untrusted_web_content"]},
            "intelligence": {"confidence": "medium", "score": 72, "strengths": ["red-team"]},
            "missing_proof": ["Run a gated adversarial suite on ExampleProject tool calls."],
        },
    })
    files.write_object("evidence", "ev-candidate-langgraph", {
        "id": "ev-candidate-langgraph",
        "project_ref": "ExampleProject-v2",
        "summary": "LangGraph durable workflow human approval persistence",
        "source_candidate": {
            "id": "langgraph",
            "title": "LangGraph human-in-the-loop persistence",
            "source_type": "web",
            "source_ref": "https://docs.langchain.com/oss/python/langgraph/human-in-the-loop",
            "recommended_reuse_tier": "reference_only",
            "metadata": {"license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"confidence": "medium", "score": 75, "strengths": ["workflow"]},
            "missing_proof": ["Compare against ExampleProject governance before replacing anything."],
        },
    })
    files.write_object("evidence", "ev-candidate-local-plan", {
        "id": "ev-candidate-local-plan",
        "project_ref": "ExampleProject-v2",
        "summary": "Local plan doc",
        "source_candidate": {
            "id": "local-plan",
            "title": "017_oss_security_gated_intake_matrix.md",
            "source_type": "document",
            "source_ref": str(doc),
            "recommended_reuse_tier": "reference_only",
            "policy": {"ok": True, "risk_flags": []},
            "missing_proof": ["Document claims are unverified."],
        },
    })

    matrix = build_opportunity_matrix(project_ref="ExampleProject-v2", max_rows=5)
    payload = matrix.to_dict()
    save_opportunity_matrix(matrix)

    assert len(payload["rows"]) >= 3
    assert payload["rows"][0]["project_evidence_refs"]
    assert payload["rows"][0]["plan_evidence_refs"]
    assert payload["rows"][0]["research_evidence_refs"]
    assert any(row["plan_effect"] == "adds_required_gate" for row in payload["rows"])
    assert any("caparea-agent-observability" in row.get("capability_area_refs", []) for row in payload["rows"])
    assert not any(row["candidate_name"].endswith(".md") for row in payload["rows"])
    assert not any("and" in row["improves"].split(", ") for row in payload["rows"])
    assert matrix.rejected_candidates
    assert evaluate_opportunity_matrix_payload(payload)["passed"] is True


def test_opportunity_matrix_quality_rejects_generic_output():
    from atlas.evals.quality import evaluate_opportunity_matrix_payload

    result = evaluate_opportunity_matrix_payload({
        "id": "matrix-thin",
        "title": "Thin",
        "rows": [{"candidate_name": "Tool"}],
    })

    assert result["passed"] is False
    failed = {item["criterion"] for item in result["failed"]}
    assert "project_reality_linked" in failed
    assert "evidence_layers_present" in failed
