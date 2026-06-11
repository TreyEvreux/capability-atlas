import pytest

from atlas.schemas.core import ResearchBriefV2
from atlas.research.briefs import build_research_brief_v2
from atlas.reports.research_brief import render_human_research_brief_markdown, render_research_brief_markdown, research_brief_report
from atlas.store.files import list_objects, read_object, write_object


def test_research_brief_v2_serializes_required_decision_fields():
    brief = ResearchBriefV2(
        id="brief-source-review-upgrade",
        title="Source review upgrade opportunity",
        finding="A reusable source-review pattern can improve Atlas planning quality.",
        affected_project="Capability Atlas",
        linked_goal_refs=["goal-atlas-p0-proof"],
        linked_capability_refs=["cap-source-review"],
        source_refs=["sample_project/research/fit_brief.py"],
        evidence_refs=["ev-sample_project-routing-design"],
        source_review_refs=["sample_project-fit-brief"],
        benefit_hypothesis="Could reduce duplicated planning work by making source reuse explicit before implementation.",
        benefit_type="speed",
        baseline="Current plans can miss reusable source-review logic.",
        assumptions=["The candidate source still matches Atlas needs after cleanup."],
        benefit_method="Compare future build packets against source-review decisions before implementation.",
        confidence="medium",
        evidence_quality="seeded_internal_review",
        security_status="low_known_risk",
        license_status="internal",
        reuse_tier="copy_edit",
        risk_summary="Risk is mainly stale coupling to ExampleProject-specific names.",
        implementation_path=[
            "Keep Atlas-owned schema.",
            "Copy only reviewed logic.",
            "Remove ExampleProject-specific imports.",
        ],
        recommended_next_action="Review exact copy/edit surface before changing worker output.",
        validation_plan="After implementation, inspect generated briefs for goal links and missing proof.",
        missing_proof=["No current before/after time-saving measurement exists."],
        follow_up_tasks=["Measure whether v2 briefs reduce planning rework."],
    )

    payload = brief.to_dict()

    assert payload["id"] == "brief-source-review-upgrade"
    assert payload["benefit_status"] == "hypothesis"
    assert payload["linked_goal_refs"] == ["goal-atlas-p0-proof"]
    assert payload["missing_proof"]


def test_research_brief_v2_requires_evidence_or_missing_proof():
    brief = ResearchBriefV2(
        id="brief-without-proof",
        title="No proof",
        finding="A finding without evidence should not look complete.",
        affected_project="Capability Atlas",
        recommended_next_action="Add evidence or mark proof missing.",
    )

    with pytest.raises(ValueError, match="evidence_refs or explicit missing_proof"):
        brief.to_dict()


def test_research_brief_v2_numeric_forecast_requires_forecast_context():
    brief = ResearchBriefV2(
        id="brief-numeric-forecast",
        title="Numeric forecast",
        finding="A tool may improve throughput.",
        affected_project="Capability Atlas",
        evidence_refs=["ev-example"],
        benefit_hypothesis="Could improve review speed by 30%.",
        recommended_next_action="Review forecast assumptions.",
    )

    with pytest.raises(ValueError, match="numeric benefit forecasts require"):
        brief.to_dict()


def test_research_brief_v2_cannot_mark_benefit_validated_directly():
    brief = ResearchBriefV2(
        id="brief-validated-benefit",
        title="Validated benefit",
        finding="A tool may improve throughput.",
        affected_project="Capability Atlas",
        evidence_refs=["ev-example"],
        benefit_hypothesis="Could improve review quality.",
        benefit_status="validated",
        recommended_next_action="Promote a claim instead.",
    )

    with pytest.raises(ValueError, match="cannot be validated without a promoted claim"):
        brief.to_dict()


def test_research_brief_is_first_class_store_kind(monkeypatch, tmp_path):
    import atlas.store.files as files

    monkeypatch.setattr(files, "KIND_DIRS", {
        "research_brief": tmp_path / "data" / "research_briefs",
    })
    payload = ResearchBriefV2(
        id="brief-store-kind",
        title="Stored brief",
        finding="Research briefs are now stored as first-class objects.",
        affected_project="Capability Atlas",
        evidence_refs=["ev-example"],
        recommended_next_action="Use this object in worker outputs next.",
    ).to_dict()

    path = write_object("research_brief", payload["id"], payload)

    assert path.name == "brief-store-kind.json"
    assert read_object("research_brief", "brief-store-kind")["title"] == "Stored brief"
    assert list_objects("research_brief")[0]["id"] == "brief-store-kind"


def test_research_brief_markdown_is_reviewable():
    payload = ResearchBriefV2(
        id="brief-markdown",
        title="Markdown brief",
        finding="A source may improve Atlas planning.",
        affected_project="Capability Atlas",
        linked_goal_refs=["goal-atlas-p0-proof"],
        evidence_refs=["ev-example"],
        source_review_refs=["src-example"],
        benefit_hypothesis="May improve planning quality.",
        recommended_next_action="Review source and decide whether to deepen.",
        validation_plan="Check whether the source improves one concrete plan.",
        missing_proof=["No outcome measurement yet."],
    ).to_dict()

    markdown = render_research_brief_markdown(payload)

    assert "## Finding" in markdown
    assert "## Missing Proof" in markdown
    assert "goal-atlas-p0-proof" in markdown
    assert "Review source and decide whether to deepen." in markdown


def test_research_brief_report_summarizes_store(monkeypatch, tmp_path):
    import atlas.store.files as files

    monkeypatch.setattr(files, "KIND_DIRS", {
        "research_brief": tmp_path / "data" / "research_briefs",
    })
    payload = ResearchBriefV2(
        id="brief-report",
        title="Report brief",
        finding="Report summaries should expose next action.",
        affected_project="Capability Atlas",
        evidence_refs=["ev-example"],
        recommended_next_action="Inspect the brief.",
        missing_proof=["No linked goal yet."],
    ).to_dict()
    write_object("research_brief", payload["id"], payload)

    report = research_brief_report()

    assert report["total"] == 1
    assert report["briefs"][0]["id"] == "brief-report"
    assert report["briefs"][0]["missing_proof_count"] == 1


def test_builder_turns_gap_requests_into_actionable_proof_checks():
    brief = build_research_brief_v2(
        brief_id="brief-gap-check",
        task={
            "topic": "Identify source verification gaps and next proof checks.",
            "project_ref": "Sample Research Project",
            "provided_links": [],
        },
        evidence_records=[
            {
                "id": "ev-source-triage",
                "source_ref": "C:/paper/Source_Triage_For_Diagnostic_Paper.md",
                "summary": "Source triage with official revenue sources and links.",
                "risk_flags": [],
            },
            {
                "id": "ev-data-verification",
                "source_ref": "C:/paper/Data_Verification_Report.md",
                "summary": "Data verification rows for fiscal claims.",
                "risk_flags": [],
            },
            {
                "id": "ev-dossier",
                "source_ref": "C:/paper/Research_Dossier.txt",
                "summary": "Research dossier with speculative and strong material.",
                "risk_flags": ["prompt_injection_possible"],
            },
        ],
        source_reviews=[],
        fit_brief={
            "title": "Paper proof check",
            "improves": "May improve paper source quality.",
            "confidence": "medium",
            "linked_capability_refs": ["cap-decision-packet"],
        },
        related_search_results=[],
    )

    assert "Top review targets" in brief["finding"]
    assert "verify each cited source/link" in brief["finding"]
    assert "prompt_injection_possible" in brief["risk_summary"]
    assert brief["recommended_next_action"].startswith("Source_Triage_For_Diagnostic_Paper.md:")
    assert any("Data_Verification_Report.md" in item for item in brief["missing_proof"])


def test_human_brief_renderer_hides_machine_shape_and_surfaces_next_steps():
    brief = {
        "id": "brief-human",
        "title": "Research task: Final V1 proof: using only Sample Research Project Atlas evidence, list concrete source-verification gaps and next proof checks.",
        "affected_project": "Sample Research Project",
        "confidence": "medium",
        "finding": (
            "Top review targets: Source_Triage_For_Diagnostic_Paper.md, Clean_Argument_Outline.md. "
            "Initial proof gaps: Source_Triage_For_Diagnostic_Paper.md: verify each cited source/link, "
            "then promote only the claims with confirmed source, date, and quote/page context. "
            "Clean_Argument_Outline.md: map every major thesis step to at least one promoted evidence record "
            "or mark the step as an argument gap."
        ),
        "recommended_next_action": "Source_Triage_For_Diagnostic_Paper.md: verify each cited source/link.",
        "follow_up_tasks": ["Clean_Argument_Outline.md: map thesis steps to evidence."],
        "risk_summary": "prompt_injection_possible",
        "license_status": "unknown",
        "source_refs": [
            "C:/paper/Source_Triage_For_Diagnostic_Paper.md",
            "C:/paper/Clean_Argument_Outline.md",
        ],
        "evidence_refs": ["ev-source-triage", "ev-clean-outline"],
    }

    markdown = render_human_research_brief_markdown(brief)

    assert "## Bottom Line" in markdown
    assert "## Concrete Checks" in markdown
    assert "Source_Triage_For_Diagnostic_Paper.md: verify each cited source/link" in markdown
    assert "Risk flag to respect: prompt_injection_possible." in markdown
    assert "ev-source-triage" not in markdown
    assert "## Source Files" in markdown
