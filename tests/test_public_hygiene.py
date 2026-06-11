from pathlib import Path


def test_public_hygiene_flags_tracked_private_references(tmp_path: Path):
    from atlas.security.public_hygiene import public_hygiene_report

    user_path = "C:" + "\\\\" + "Us" + "ers" + "\\\\" + "example" + "\\\\" + "Desk" + "top"
    (tmp_path / "notes.md").write_text(
        f"Do not publish ZetaProject from {user_path}.\n",
        encoding="utf-8",
    )
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "runtime.json").write_text("{}", encoding="utf-8")
    patterns_file = tmp_path / "hygiene_local_patterns.json"
    patterns_file.write_text(
        '[{"category": "private_project_ref", "id": "private_project_codename", "regex": "\\\\bZetaProject\\\\b"}]',
        encoding="utf-8",
    )

    report = public_hygiene_report(
        root=tmp_path,
        tracked_files=["notes.md", "data/runtime.json"],
        local_patterns_file=patterns_file,
    )

    assert report["status"] == "attention_needed"
    assert report["tracked_runtime_file_count"] == 1
    assert report["checks"]["no_tracked_runtime_data"] is False
    assert report["findings_by_category"]["local_path"] >= 1
    assert report["findings_by_category"]["private_project_ref"] == 1
    assert report["local_pattern_count"] == 1


def test_public_hygiene_loads_local_patterns_from_env_path(monkeypatch, tmp_path: Path):
    from atlas.security.public_hygiene import public_hygiene_report

    patterns_file = tmp_path / "operator_patterns.json"
    patterns_file.write_text(
        '[{"category": "personal_identifier", "id": "operator_alias", "regex": "exampleoperator"}]',
        encoding="utf-8",
    )
    monkeypatch.setenv("ATLAS_HYGIENE_LOCAL_PATTERNS", str(patterns_file))

    scan_root = tmp_path / "scan_root"
    scan_root.mkdir()
    (scan_root / "notes.md").write_text("Written by ExampleOperator today.\n", encoding="utf-8")

    report = public_hygiene_report(root=scan_root, tracked_files=["notes.md"])

    assert report["local_pattern_count"] == 1
    assert report["status"] == "attention_needed"
    assert report["findings_by_category"]["personal_identifier"] == 1
    assert report["checks"]["no_personal_identifiers"] is False


def test_public_hygiene_invalid_local_patterns_fail_closed(tmp_path: Path):
    from atlas.security.public_hygiene import public_hygiene_report

    (tmp_path / "README.md").write_text("Public project docs.\n", encoding="utf-8")
    patterns_file = tmp_path / "hygiene_local_patterns.json"
    patterns_file.write_text(
        '[{"category": "private_project_ref", "id": "broken", "regex": "[unclosed"},'
        ' {"category": "not_a_category", "id": "bad", "regex": "x"}]',
        encoding="utf-8",
    )

    report = public_hygiene_report(
        root=tmp_path,
        tracked_files=["README.md"],
        local_patterns_file=patterns_file,
    )

    assert report["status"] == "attention_needed"
    assert report["local_pattern_count"] == 0
    assert len(report["local_pattern_errors"]) == 2
    assert report["checks"]["no_local_pattern_errors"] is False


def test_public_hygiene_redacts_secret_like_tokens(tmp_path: Path):
    from atlas.security.public_hygiene import public_hygiene_report, render_public_hygiene_markdown

    token = "sk-" + "a" * 24
    (tmp_path / "config.txt").write_text(f"token={token}\n", encoding="utf-8")

    report = public_hygiene_report(root=tmp_path, tracked_files=["config.txt"])
    markdown = render_public_hygiene_markdown(report)

    assert report["status"] == "attention_needed"
    assert report["findings"][0]["category"] == "secret_like"
    assert token not in report["findings"][0]["excerpt"]
    assert "[REDACTED]" in markdown


def test_public_hygiene_clean_when_tracked_files_are_generic(monkeypatch, tmp_path: Path):
    from atlas.security.public_hygiene import public_hygiene_report

    monkeypatch.setenv("ATLAS_HYGIENE_LOCAL_PATTERNS", str(tmp_path / "absent_patterns.json"))
    (tmp_path / "README.md").write_text("Public project docs.\n", encoding="utf-8")

    report = public_hygiene_report(root=tmp_path, tracked_files=["README.md"])

    assert report["status"] == "clean"
    assert report["findings"] == []
    assert report["local_pattern_count"] == 0
    assert all(report["checks"].values())


def test_public_hygiene_can_scan_export_tree_without_git(tmp_path: Path):
    from atlas.security.public_hygiene import export_tree_files, public_hygiene_report

    (tmp_path / "docs").mkdir()
    user_path = "C:" + "\\\\" + "Us" + "ers" + "\\\\" + "Example" + "\\\\" + "secret"
    (tmp_path / "docs" / "private.md").write_text(f"Do not ship {user_path}\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    ignored_path = "C:" + "\\\\" + "Us" + "ers" + "\\\\" + "ignored"
    (tmp_path / ".git" / "ignored").write_text(f"{ignored_path}\n", encoding="utf-8")

    files = export_tree_files(tmp_path)
    report = public_hygiene_report(root=tmp_path, tracked_files=files)

    assert files == ["docs/private.md"]
    assert report["status"] == "attention_needed"
    assert report["findings_by_category"]["local_path"] == 1


def test_public_hygiene_cli_export_tree_mode(monkeypatch, tmp_path: Path, capsys):
    monkeypatch.setenv("ATLAS_HYGIENE_LOCAL_PATTERNS", str(tmp_path / "absent_patterns.json"))
    (tmp_path / "README.md").write_text("Capability Atlas\n", encoding="utf-8")

    from atlas.cli import main

    assert main(["security", "public-hygiene", "--root", str(tmp_path), "--all-files"]) == 0
    payload = capsys.readouterr().out
    assert '"status": "clean"' in payload


def test_public_hygiene_default_scans_code_root_even_with_runtime_home(monkeypatch, tmp_path: Path):
    import atlas.security.public_hygiene as public_hygiene

    runtime_home = tmp_path / "runtime_home"
    code_home = tmp_path / "code_home"
    code_home.mkdir()
    (code_home / "README.md").write_text("Capability Atlas\n", encoding="utf-8")
    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(runtime_home))
    monkeypatch.setenv("ATLAS_HYGIENE_LOCAL_PATTERNS", str(tmp_path / "absent_patterns.json"))
    monkeypatch.setattr(public_hygiene, "code_root", lambda: code_home)
    monkeypatch.setattr(public_hygiene, "_tracked_files", lambda root: ["README.md"])

    report = public_hygiene.public_hygiene_report()

    assert report["tracked_file_count"] == 1
    assert report["status"] == "clean"
