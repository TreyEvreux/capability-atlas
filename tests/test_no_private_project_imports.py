from pathlib import Path


def test_core_atlas_code_has_no_sample_project_imports():
    root = Path(__file__).resolve().parents[1] / "atlas"
    offenders = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("import sample_project") or stripped.startswith("from sample_project"):
                offenders.append(f"{path}: {line}")

    assert offenders == []
