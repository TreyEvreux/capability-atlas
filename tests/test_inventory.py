from pathlib import Path

from atlas.inventory.repo_inventory import inventory_repo


def test_inventory_repo_counts_python_files(tmp_path: Path):
    pkg = tmp_path / "pkg"
    tests = tmp_path / "tests"
    pkg.mkdir()
    tests.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "mod.py").write_text("import json\n\ndef f():\n    return json.dumps({})\n", encoding="utf-8")
    (tests / "test_mod.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    inv = inventory_repo(str(tmp_path), project_id="sample")

    assert inv["module_count"] == 3
    assert inv["test_file_count"] == 1
    mod = [m for m in inv["modules"] if m["path"] == "pkg/mod.py"][0]
    assert "json" in mod["imports"]
    assert "f" in mod["functions"]


def test_inventory_repo_excludes_generated_and_artifact_surfaces(tmp_path: Path):
    pkg = tmp_path / "pkg"
    artifacts = tmp_path / "artifacts" / "snapshot"
    generated = tmp_path / "generated"
    pkg.mkdir()
    artifacts.mkdir(parents=True)
    generated.mkdir()
    (pkg / "live.py").write_text("def live():\n    return True\n", encoding="utf-8")
    (artifacts / "old.py").write_text("def old():\n    return True\n", encoding="utf-8")
    (generated / "report.py").write_text("def generated():\n    return True\n", encoding="utf-8")

    inv = inventory_repo(str(tmp_path), project_id="sample")

    paths = {module["path"] for module in inv["modules"]}
    assert paths == {"pkg/live.py"}
