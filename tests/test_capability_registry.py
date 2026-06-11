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
        "relation": tmp_path / "data" / "relations",
        "project_reality": tmp_path / "data" / "project_reality",
        "plan_intent": tmp_path / "data" / "plan_intents",
        "opportunity_matrix": tmp_path / "data" / "opportunity_matrices",
    }
    monkeypatch.setattr("atlas.capabilities.registry.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.capabilities.registry.read_object", files.read_object)
    monkeypatch.setattr("atlas.capabilities.registry.write_object", files.write_object)
    monkeypatch.setattr("atlas.reports.capability_registry.list_objects", files.list_objects)
    monkeypatch.setattr("atlas.reports.capability_registry.read_object", files.read_object)
    return files


def _seed_observability_candidates(files):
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
            "intelligence": {
                "score": 92,
                "confidence": "high",
                "strengths": ["agent observability", "tracing", "evals", "OpenTelemetry"],
            },
            "missing_proof": ["Prototype trace export against ExampleProject agent runs."],
        },
    })
    files.write_object("evidence", "ev-openai-tracing", {
        "id": "ev-openai-tracing",
        "project_ref": "ExampleProject-v2",
        "source_ref": "https://openai.github.io/openai-agents-python/tracing/",
        "summary": "OpenAI Agents SDK tracing is a fast prototype path for OpenAI agent projects.",
        "captured_at": "2026-06-05T00:00:00Z",
        "source_candidate": {
            "id": "openai-agents-tracing",
            "title": "OpenAI Agents SDK Tracing",
            "source_type": "web",
            "source_ref": "https://openai.github.io/openai-agents-python/tracing/",
            "recommended_reuse_tier": "adapt_pattern",
            "metadata": {"license": "MIT"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {
                "score": 76,
                "confidence": "medium",
                "strengths": ["tracing", "agent observability", "fast prototype"],
            },
            "missing_proof": ["Confirm ExampleProject is using the OpenAI Agents SDK path."],
        },
    })
    files.write_object("evidence", "ev-langsmith", {
        "id": "ev-langsmith",
        "project_ref": "ExampleProject-v2",
        "source_ref": "https://docs.smith.langchain.com/",
        "summary": "LangSmith provides tracing and evals but may add SaaS cost/dependency constraints.",
        "captured_at": "2026-06-05T00:00:00Z",
        "risk_flags": ["paid_saas_dependency"],
        "source_candidate": {
            "id": "langsmith",
            "title": "LangSmith",
            "source_type": "web",
            "source_ref": "https://docs.smith.langchain.com/",
            "recommended_reuse_tier": "reference_only",
            "metadata": {"license": "not_reviewed"},
            "policy": {"ok": True, "risk_flags": ["paid_saas_dependency"]},
            "intelligence": {
                "score": 70,
                "confidence": "medium",
                "strengths": ["tracing", "evals"],
            },
            "missing_proof": ["Check cost and data-retention constraints."],
        },
    })


def test_capability_registry_ranks_top_candidates_with_context(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking

    _seed_observability_candidates(files)
    area = create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals", "OpenTelemetry"],
        freshness_days=14,
    )
    save_capability_area(area)

    ranking, profiles = build_capability_ranking(area, max_candidates=3, project_ref="ExampleProject-v2")
    payload = ranking.to_dict()
    result = save_capability_ranking(ranking, profiles)

    assert len(payload["ranked_candidates"]) == 3
    assert payload["ranked_candidates"][0]["candidate_name"] == "Arize Phoenix"
    assert payload["ranked_candidates"][0]["when_it_loses"]
    assert payload["ranked_candidates"][0]["missing_proof"]
    assert "arize-ai-phoenix" in payload["context_winners"]["overall_first"]
    assert "fastest_prototype" in payload["context_winners"]
    assert result["system_profiles"]
    assert files.read_object("capability_area", "caparea-agent-observability")["ranking_refs"] == [payload["id"]]


def test_capability_registry_merges_canonical_system_identities(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import (
        build_capability_ranking,
        canonical_system_identity,
        create_capability_area,
        save_capability_ranking,
    )

    files.write_object("evidence", "ev-phoenix-github", {
        "id": "ev-phoenix-github",
        "source_ref": "https://github.com/Arize-ai/phoenix",
        "summary": "Phoenix supports agent observability, tracing, and evals.",
        "source_candidate": {
            "id": "phoenix-a",
            "title": "Arize Phoenix",
            "source_type": "github",
            "source_ref": "https://github.com/Arize-ai/phoenix",
            "metadata": {"owner": "Arize-ai", "repo": "phoenix", "license": "Apache-2.0"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 92, "strengths": ["agent observability", "tracing", "evals"]},
            "recommended_reuse_tier": "adapt_pattern",
            "missing_proof": ["Prototype against target traces."],
        },
    })
    files.write_object("evidence", "ev-phoenix-docs", {
        "id": "ev-phoenix-docs",
        "source_ref": "https://github.com/arize-ai/phoenix/tree/main/docs",
        "summary": "Phoenix docs describe tracing and eval workflows for agent observability.",
        "source_candidate": {
            "id": "phoenix-b",
            "title": "Phoenix docs",
            "source_type": "github",
            "source_ref": "https://github.com/arize-ai/phoenix/tree/main/docs",
            "metadata": {"license": "Apache-2.0"},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 70, "strengths": ["agent observability", "tracing", "evals"]},
            "recommended_reuse_tier": "reference_only",
            "missing_proof": ["Docs-only evidence needs implementation review."],
        },
    })
    area = create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals"],
    )

    ranking, profiles = build_capability_ranking(area, max_candidates=3)
    saved = save_capability_ranking(ranking, profiles)
    ranked = saved["ranking"]["ranked_candidates"]
    profile = saved["system_profiles"][0]["profile"]
    hf_identity = canonical_system_identity({
        "source_type": "huggingface_model",
        "source_ref": "https://huggingface.co/openai/whisper-tiny",
        "metadata": {"repo_type": "model", "repo_id": "openai/whisper-tiny"},
    })

    assert len(ranked) == 1
    assert ranked[0]["candidate_name"] == "Arize Phoenix"
    assert profile["canonical_key"] == "github:arize-ai/phoenix"
    assert profile["canonical_source"] == "github"
    assert sorted(profile["evidence_refs"]) == ["ev-phoenix-docs", "ev-phoenix-github"]
    assert sorted(profile["source_refs"]) == [
        "https://github.com/Arize-ai/phoenix",
        "https://github.com/arize-ai/phoenix/tree/main/docs",
    ]
    assert hf_identity["key"] == "huggingface:model:openai/whisper-tiny"


def test_capability_registry_ignores_noisy_metadata_when_matching(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area

    files.write_object("evidence", "ev-noisy-observability", {
        "id": "ev-noisy-observability",
        "source_ref": "https://github.com/example/observability",
        "summary": "This source is for AI observability and evaluation.",
        "source_candidate": {
            "id": "noisy-observability",
            "title": "Noisy Observability Repo",
            "source_type": "github",
            "source_ref": "https://github.com/example/observability",
            "recommended_reuse_tier": "copy_edit",
            "metadata": {
                "license": "MIT",
                "description": "AI observability and evaluation.",
                "file_surface": {
                    "ci_files": [".github/workflows/workflow-engine-check.yml"],
                    "docs_files": ["docs/orchestration.md"],
                },
            },
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {
                "score": 95,
                "strengths": ["CI workflow files observed.", "Dependency manifests observed for python."],
            },
            "missing_proof": ["No workflow orchestration fit has been proven."],
        },
    })
    files.write_object("evidence", "ev-temporal", {
        "id": "ev-temporal",
        "source_ref": "https://github.com/temporalio/temporal",
        "summary": "Temporal supports durable workflow orchestration and long-running workflow execution.",
        "source_candidate": {
            "id": "temporal",
            "title": "Temporal",
            "source_type": "github",
            "source_ref": "https://github.com/temporalio/temporal",
            "recommended_reuse_tier": "reference_only",
            "metadata": {"license": "MIT", "description": "Durable workflow orchestration engine."},
            "policy": {"ok": True, "risk_flags": []},
            "intelligence": {"score": 80, "strengths": ["durable workflow", "workflow orchestration"]},
            "missing_proof": ["Validate durable workflow need before adoption."],
        },
    })
    area = create_capability_area(
        area_id="caparea-durable-workflow-orchestration",
        name="Durable Workflow Orchestration",
        description="Durable long-running workflow engines.",
        keywords=["durable workflow", "workflow orchestration", "workflow engine"],
        required_terms=["durable workflow", "workflow orchestration"],
        excluded_terms=["observability"],
    )

    ranking, _profiles = build_capability_ranking(area, max_candidates=3)
    names = [row["candidate_name"] for row in ranking.to_dict()["ranked_candidates"]]

    assert area.to_dict()["required_terms"] == ["durable workflow", "workflow orchestration"]
    assert area.to_dict()["excluded_terms"] == ["observability"]
    assert names == ["Temporal"]


def test_capability_registry_report_and_markdown_are_human_readable(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking
    from atlas.reports.capability_registry import capability_registry_report, render_capability_ranking_markdown, render_capability_registry_markdown
    from atlas.reports.planning import render_markdown_report

    _seed_observability_candidates(files)
    area = create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals"],
    )
    save_capability_area(area)
    ranking, profiles = build_capability_ranking(area, max_candidates=3)
    save_capability_ranking(ranking, profiles)

    report = capability_registry_report()
    markdown = render_capability_ranking_markdown(ranking.to_dict())
    overview = render_capability_registry_markdown(report)
    generic = render_markdown_report(report)

    assert report["total_areas"] == 1
    assert report["areas"][0]["top_candidate"] == "Arize Phoenix"
    assert report["areas"][0]["top_candidates"][0]["candidate_name"] == "Arize Phoenix"
    assert report["areas"][0]["top_candidates"][0]["canonical_key"] == "github:arize-ai/phoenix"
    assert "## Context Winners" in markdown
    assert "## Ranked Shortlist" in markdown
    assert "When it loses" in markdown
    assert "Missing proof" in markdown
    assert "# Master Capability Registry" in overview
    assert "## Recommended Review Order" in overview
    assert "## Capability Areas" in overview
    assert "Current first choice: **Arize Phoenix**." in overview
    assert "Canonical identity: `github:arize-ai/phoenix`" in overview
    assert "These rankings are advisory." in overview
    assert generic == overview


def test_capability_registry_marks_stale_rankings(monkeypatch, tmp_path):
    files = _patch_store(monkeypatch, tmp_path)
    from atlas.capabilities.registry import build_capability_ranking, create_capability_area, save_capability_area, save_capability_ranking, stale_capability_rankings
    from atlas.reports.capability_registry import capability_registry_report, render_capability_ranking_markdown

    _seed_observability_candidates(files)
    area = create_capability_area(
        area_id="caparea-agent-observability",
        name="Agent Observability",
        description="Tracing and eval visibility for agent runs.",
        keywords=["agent observability", "tracing", "evals"],
    )
    save_capability_area(area)
    ranking, profiles = build_capability_ranking(area, max_candidates=3)
    saved = save_capability_ranking(ranking, profiles)
    payload = saved["ranking"]
    payload["refresh_after"] = "2000-01-01T00:00:00Z"
    files.write_object("capability_ranking", payload["id"], payload)

    stale = stale_capability_rankings()
    report = capability_registry_report()
    markdown = render_capability_ranking_markdown(payload)

    assert stale[0]["ranking_id"] == payload["id"]
    assert stale[0]["stale_reason"] == "refresh_after elapsed"
    assert report["stale_ranking_count"] == 1
    assert report["areas"][0]["freshness"]["stale"] is True
    assert "Stale: `True`" in markdown
