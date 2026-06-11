from pathlib import Path


def _patch_store(monkeypatch, tmp_path: Path):
    import atlas.store.audit as audit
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
    audit.AUDIT_FILE = tmp_path / "data" / "audit" / "audit_log.jsonl"
    return files, audit


def test_promote_claim_requires_trusted_evidence(monkeypatch, tmp_path):
    from atlas.promotion import promote_claim, promote_evidence
    from atlas.schemas.core import Claim, Evidence

    files, audit = _patch_store(monkeypatch, tmp_path)
    files.write_object("evidence", "ev-untrusted", Evidence(
        id="ev-untrusted",
        source_type="url",
        source_ref="https://example.com",
        summary="Untrusted source.",
    ).to_dict())
    files.write_object("claim", "claim-one", Claim(
        id="claim-one",
        subject_ref="cap-one",
        claim_type="fit",
        statement="Capability one fits.",
        evidence_refs=["ev-untrusted"],
        method="human review",
    ).to_dict())

    blocked = promote_claim("claim-one", tier="system_verified", reason="not enough")
    assert blocked["success"] is False
    assert blocked["error"] == "claim references untrusted evidence"

    promoted_evidence = promote_evidence("ev-untrusted", tier="system_verified", reason="source reviewed")
    assert promoted_evidence["success"] is True
    promoted_claim = promote_claim(
        "claim-one",
        tier="system_verified",
        promoted_by="operator",
        reason="Evidence now reviewed.",
        confidence="high",
    )
    assert promoted_claim["success"] is True
    claim = files.read_object("claim", "claim-one")
    assert claim["tier"] == "system_verified"
    assert claim["verified_by"] == "operator"
    assert claim["confidence"] == "high"
    assert audit.read_audit_log()[-1]["event"] == "CLAIM_PROMOTED"


def test_forecast_claim_requires_promotion_fields(monkeypatch, tmp_path):
    from atlas.promotion import promote_claim, promote_evidence
    from atlas.schemas.core import Claim, Evidence

    files, _audit = _patch_store(monkeypatch, tmp_path)
    files.write_object("evidence", "ev-forecast", Evidence(
        id="ev-forecast",
        source_type="benchmark",
        source_ref="local",
        summary="Benchmark result.",
    ).to_dict())
    promote_evidence("ev-forecast", tier="system_verified", reason="benchmark reviewed")
    files.write_object("claim", "claim-forecast", Claim(
        id="claim-forecast",
        subject_ref="opp-one",
        claim_type="forecast",
        statement="Could improve planning speed by 30%.",
        evidence_refs=["ev-forecast"],
    ).to_dict())

    blocked = promote_claim("claim-forecast", tier="system_verified", reason="missing fields")
    assert blocked["success"] is False
    assert set(blocked["missing"]) == {"baseline", "assumptions", "method", "validation_plan"}

    claim = files.read_object("claim", "claim-forecast")
    claim["baseline"] = "Current planning pass takes 10 hours."
    claim["assumptions"] = ["Comparable plans use the same source-review process."]
    claim["method"] = "before/after comparison"
    claim["validation_plan"] = "Measure next three planning passes."
    files.write_object("claim", "claim-forecast", claim)

    promoted = promote_claim("claim-forecast", tier="system_verified", reason="forecast fields complete")
    assert promoted["success"] is True


def test_promote_cli(monkeypatch, tmp_path, capsys):
    import json
    import atlas.store.files as files
    from atlas.cli import main
    from atlas.schemas.core import Claim, Evidence

    _patch_store(monkeypatch, tmp_path)
    files.write_object("evidence", "ev-cli", Evidence(
        id="ev-cli",
        source_type="file",
        source_ref="local",
        summary="CLI evidence.",
    ).to_dict())
    files.write_object("claim", "claim-cli", Claim(
        id="claim-cli",
        subject_ref="cap-cli",
        claim_type="fact",
        statement="CLI claim.",
        evidence_refs=["ev-cli"],
        method="manual review",
    ).to_dict())

    assert main(["promote", "list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["total"] == 2

    assert main(["promote", "evidence", "ev-cli", "--tier", "system_verified", "--reason", "reviewed"]) == 0
    assert json.loads(capsys.readouterr().out)["success"] is True
    assert main(["promote", "claim", "claim-cli", "--tier", "system_verified", "--reason", "evidence reviewed"]) == 0
    assert json.loads(capsys.readouterr().out)["success"] is True
