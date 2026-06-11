from pathlib import Path


def test_placeholder_scan_records_state(monkeypatch, tmp_path):
    import atlas.security.scanners as scanners

    monkeypatch.setattr(scanners, "SCAN_STATE_FILE", tmp_path / "data" / "security" / "scan_state.json")
    monkeypatch.setattr(scanners, "code_root", lambda: tmp_path)
    monkeypatch.setattr(scanners, "data_dir", lambda: tmp_path / "data")
    (tmp_path / "atlas").mkdir()
    (tmp_path / "atlas" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")

    result = scanners.run_scanner("placeholder")

    assert result["status"] == "clean"
    assert scanners.scan_state()["scans"]["placeholder"]["status"] == "clean"


def test_placeholder_scan_finds_active_residue_and_ignores_runtime_output(monkeypatch, tmp_path):
    import atlas.security.scanners as scanners

    monkeypatch.setattr(scanners, "SCAN_STATE_FILE", tmp_path / "data" / "security" / "scan_state.json")
    monkeypatch.setattr(scanners, "code_root", lambda: tmp_path)
    monkeypatch.setattr(scanners, "data_dir", lambda: tmp_path / "data")
    (tmp_path / "atlas").mkdir()
    (tmp_path / "atlas" / "feature.py").write_text("value = 'mock data'\n", encoding="utf-8")
    (tmp_path / "data" / "security").mkdir(parents=True)
    (tmp_path / "data" / "security" / "scan_state.json").write_text("mock data\n", encoding="utf-8")
    (tmp_path / "atlas" / "__pycache__").mkdir()
    (tmp_path / "atlas" / "__pycache__" / "feature.pyc").write_text("mock data\n", encoding="utf-8")

    result = scanners.run_scanner("placeholder")

    assert result["status"] == "findings"
    assert len(result["findings"]) == 1
    assert result["findings"][0]["path"].endswith("feature.py")


def test_semgrep_unavailable_is_visible(monkeypatch, tmp_path):
    import atlas.security.scanners as scanners

    monkeypatch.setattr(scanners, "SCAN_STATE_FILE", tmp_path / "data" / "security" / "scan_state.json")
    monkeypatch.setattr(scanners.shutil, "which", lambda name: None)

    result = scanners.run_scanner("semgrep")

    assert result["status"] == "unavailable"
    assert "not found" in result["error"]


def test_quarantine_records_source_candidate(monkeypatch, tmp_path):
    import atlas.security.quarantine as quarantine

    monkeypatch.setattr(quarantine, "SOURCE_CANDIDATE_FILE", tmp_path / "data" / "quarantine" / "source_candidates.jsonl")

    result = quarantine.record_source_candidate(
        "manual-source",
        source_type="manual",
        reason="Review before use.",
    )

    assert result["status"] == "quarantined"
    assert "execute_code" in result["forbidden_actions"]
    assert quarantine.list_source_candidates()[0]["id"] == result["id"]


def test_security_cli_scan_and_quarantine(monkeypatch, tmp_path, capsys):
    import atlas.security.quarantine as quarantine
    import atlas.security.scanners as scanners
    from atlas.cli import main

    monkeypatch.setattr(scanners, "SCAN_STATE_FILE", tmp_path / "data" / "security" / "scan_state.json")
    monkeypatch.setattr(scanners, "code_root", lambda: tmp_path)
    monkeypatch.setattr(scanners, "data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(quarantine, "SOURCE_CANDIDATE_FILE", tmp_path / "data" / "quarantine" / "source_candidates.jsonl")
    (tmp_path / "atlas").mkdir()

    assert main(["security", "scan", "placeholder"]) == 0
    assert main(["security", "scan-status"]) == 0
    assert main(["security", "quarantine-source", "manual-source", "--source-type", "manual"]) == 0
    assert main(["security", "quarantine-list"]) == 0
    output = capsys.readouterr().out
    assert "manual-source" in output
