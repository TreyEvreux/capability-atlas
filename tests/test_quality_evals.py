import json
from pathlib import Path

from atlas.evals.quality import evaluate_research_brief_payload, run_quality_evals


FIXTURES = Path(__file__).parent / "fixtures" / "quality"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_quality_eval_passes_good_brief():
    result = evaluate_research_brief_payload(_load("good_brief.json"))

    assert result["passed"] is True
    assert result["score"] >= result["threshold"]
    assert not result["failed"]


def test_quality_eval_fails_thin_brief():
    result = evaluate_research_brief_payload(_load("thin_brief.json"))

    assert result["passed"] is False
    assert {item["criterion"] for item in result["failed"]} >= {
        "evidence_grounded",
        "goal_or_capability_linked",
        "benefit_hypothesis",
    }


def test_quality_eval_rejects_unpromoted_validated_forecast():
    result = evaluate_research_brief_payload(_load("unsafe_forecast.json"))

    assert result["passed"] is False
    assert any(
        item["criterion"] == "no_unpromoted_validated_benefit"
        for item in result["failed"]
    )


def test_run_quality_evals_reads_current_store(monkeypatch, tmp_path):
    import atlas.store.files as files

    monkeypatch.setattr(files, "KIND_DIRS", {
        "research_brief": tmp_path / "data" / "research_briefs",
        "opportunity": tmp_path / "data" / "opportunities",
        "decision_packet": tmp_path / "data" / "decision_packets",
    })
    files.write_object("research_brief", "brief-good", _load("good_brief.json"))

    result = run_quality_evals()

    assert result["total"] == 1
    assert result["passed"] == 1
    assert result["success"] is True
