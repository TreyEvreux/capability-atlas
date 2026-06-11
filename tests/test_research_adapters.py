from dataclasses import dataclass
import json


@dataclass
class _Policy:
    ok: bool = True
    normalized_url: str = "https://example.com"
    risk_flags: list = None
    error: str = ""

    def __post_init__(self):
        if self.risk_flags is None:
            self.risk_flags = []


@dataclass
class _Fetched:
    ok: bool = True
    status: int = 200
    content_type: str = "text/html"
    title: str = "Fetched Source"
    excerpt: str = "Useful adapter source text."
    bytes_read: int = 27
    security: dict = None

    def __post_init__(self):
        if self.security is None:
            self.security = {"grade": "low", "risk_flags": []}


def test_web_adapter_blocks_unapproved_domain():
    from atlas.research.adapters.web import fetch_approved_url

    result = fetch_approved_url("https://unapproved.example/source", approved_domains=["example.com"])

    assert result["policy"]["ok"] is False
    assert "domain_not_approved" in result["policy"]["risk_flags"]
    assert "execute_code" in result["forbidden_actions"]


def test_web_adapter_fetches_approved_url(monkeypatch):
    import atlas.research.adapters.web as web

    monkeypatch.setattr(web, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(web, "fetch_url", lambda url: _Fetched())

    result = web.fetch_approved_url("https://example.com/source", approved_domains=["example.com"])

    assert result["policy"]["ok"] is True
    assert result["title"] == "Fetched Source"
    assert result["recommended_reuse_tier"] == "reference_only"


def test_github_adapter_inspects_metadata_without_clone(monkeypatch):
    import atlas.research.adapters.github as github

    monkeypatch.setattr(github, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(github, "_fetch_github_repo_metadata", lambda owner, repo: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {
            "description": "Useful project",
            "language": "Python",
            "topics": ["agents", "research"],
            "stargazers_count": 1500,
            "forks_count": 100,
            "watchers_count": 1500,
            "open_issues_count": 12,
            "default_branch": "main",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "pushed_at": "2026-01-01T00:00:00Z",
            "archived": False,
            "disabled": False,
            "private": False,
            "is_template": False,
            "license": {"spdx_id": "MIT", "key": "mit"},
        },
    })
    monkeypatch.setattr(github, "_fetch_github_tree", lambda owner, repo, ref: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {
            "truncated": False,
            "tree": [
                {"type": "blob", "path": "README.md"},
                {"type": "blob", "path": "pyproject.toml"},
                {"type": "blob", "path": "requirements-dev.txt"},
                {"type": "blob", "path": "tests/test_project.py"},
                {"type": "blob", "path": ".github/workflows/ci.yml"},
                {"type": "blob", "path": "SECURITY.md"},
                {"type": "blob", "path": ".github/dependabot.yml"},
            ],
        },
    })

    result = github.inspect_github_url("https://github.com/example/project")

    assert result["metadata"]["owner"] == "example"
    assert result["metadata"]["repo"] == "project"
    assert result["metadata"]["license"] == "MIT"
    assert result["metadata"]["file_surface"]["dependency_manifests"]
    assert result["metadata"]["file_surface"]["has_tests"] is True
    assert result["metadata"]["file_surface"]["has_ci"] is True
    assert result["metadata"]["file_surface"]["has_security_policy"] is True
    assert result["metadata"]["file_surface"]["has_dependabot"] is True
    assert result["intelligence"]["score"] >= 70
    assert result["policy"]["tree_metadata_performed"] is True
    assert result["policy"]["clone_performed"] is False
    assert result["policy"]["execution_performed"] is False


def test_github_adapter_flags_truncated_tree(monkeypatch):
    import atlas.research.adapters.github as github

    monkeypatch.setattr(github, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(github, "_fetch_github_repo_metadata", lambda owner, repo: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {
            "description": "Large project",
            "stargazers_count": 1,
            "default_branch": "main",
            "pushed_at": "2026-01-01T00:00:00Z",
            "archived": False,
            "disabled": False,
            "license": {"spdx_id": "MIT", "key": "mit"},
        },
    })
    monkeypatch.setattr(github, "_fetch_github_tree", lambda owner, repo, ref: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {"truncated": True, "tree": [{"type": "blob", "path": "README.md"}]},
    })

    result = github.inspect_github_url("https://github.com/example/large")

    assert "github_tree_truncated" in result["policy"]["risk_flags"]
    assert result["metadata"]["file_surface"]["tree_truncated"] is True


def test_github_adapter_reports_file_surface_failure_without_clone(monkeypatch):
    import atlas.research.adapters.github as github

    monkeypatch.setattr(github, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(github, "_fetch_github_repo_metadata", lambda owner, repo: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {
            "description": "Repo with unavailable tree metadata",
            "stargazers_count": 50,
            "default_branch": "main",
            "pushed_at": "2026-01-01T00:00:00Z",
            "archived": False,
            "disabled": False,
            "license": {"spdx_id": "MIT", "key": "mit"},
        },
    })
    monkeypatch.setattr(github, "_fetch_github_tree", lambda owner, repo, ref: {
        "ok": False,
        "status": 403,
        "error": "metadata response exceeded fetch limit",
        "security": {"grade": "unknown", "risk_flags": ["metadata_response_too_large"], "matched_patterns": []},
        "data": {},
    })
    monkeypatch.setattr(github, "_fetch_github_contents", lambda owner, repo, path, ref: {
        "ok": False,
        "status": 404,
        "error": "content listing unavailable",
        "security": {"grade": "unknown", "risk_flags": [], "matched_patterns": []},
        "data": {},
    })

    result = github.inspect_github_url("https://github.com/example/unavailable")

    assert result["metadata"]["file_surface"]["tree_fetch_ok"] is False
    assert "GitHub file surface metadata fetch failed" in " ".join(result["missing_proof"])
    assert result["policy"]["clone_performed"] is False
    assert result["policy"]["execution_performed"] is False


def test_huggingface_adapter_inspects_model_metadata_without_download(monkeypatch):
    import atlas.research.adapters.huggingface as hf

    monkeypatch.setattr(hf, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(hf, "_fetch_hf_json", lambda url: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {
            "modelId": "example/model",
            "author": "example",
            "pipeline_tag": "text-generation",
            "library_name": "transformers",
            "tags": ["license:apache-2.0", "safetensors"],
            "downloads": 1200,
            "likes": 30,
            "lastModified": "2026-01-01T00:00:00.000Z",
            "siblings": [
                {"rfilename": "README.md"},
                {"rfilename": "model.safetensors"},
                {"rfilename": "modeling_example.py"},
            ],
            "safetensors": {"total": 1},
        },
    })

    result = hf.inspect_huggingface_url("https://huggingface.co/example/model")

    assert result["source_type"] == "huggingface_model"
    assert result["metadata"]["repo_id"] == "example/model"
    assert result["metadata"]["license"] == "apache-2.0"
    assert result["metadata"]["uses_safetensors"] is True
    assert result["intelligence"]["score"] > 0
    assert result["policy"]["download_performed"] is False
    assert result["policy"]["execution_performed"] is False
    assert "repo_contains_code_files" in result["policy"]["risk_flags"]


def test_huggingface_adapter_parses_dataset_and_space_urls(monkeypatch):
    import atlas.research.adapters.huggingface as hf

    monkeypatch.setattr(hf, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(hf, "_fetch_hf_json", lambda url: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {"id": "org/item", "siblings": [{"rfilename": "README.md"}], "cardData": {"license": "mit"}},
    })

    dataset = hf.inspect_huggingface_url("https://huggingface.co/datasets/org/item/tree/main")
    space = hf.inspect_huggingface_url("https://huggingface.co/spaces/org/item")

    assert dataset["source_type"] == "huggingface_dataset"
    assert dataset["metadata"]["repo_id"] == "org/item"
    assert space["source_type"] == "huggingface_space"


def test_huggingface_adapter_blocks_non_hf_url():
    from atlas.research.adapters.huggingface import inspect_huggingface_url

    result = inspect_huggingface_url("https://example.com/not/hf")

    assert result["policy"]["ok"] is False
    assert "not_huggingface_url" in result["policy"]["risk_flags"]


def test_document_adapter_inspects_explicit_file(tmp_path):
    from atlas.research.adapters.documents import inspect_document

    doc = tmp_path / "note.md"
    doc.write_text("A useful research note.", encoding="utf-8")

    result = inspect_document(str(doc))

    assert result["policy"]["ok"] is True
    assert result["title"] == "note.md"
    assert "unverified" in result["missing_proof"][0]


def test_compare_candidates_flags_risk_contradiction():
    from atlas.research.adapters.compare import compare_candidates

    safe = {"id": "safe", "title": "Safe", "policy": {"ok": True, "risk_flags": []}, "missing_proof": []}
    risky = {"id": "risky", "title": "Risky", "policy": {"ok": False, "risk_flags": ["blocked"]}, "missing_proof": ["blocked"]}

    result = compare_candidates([risky, safe])

    assert result["ranked"][0]["id"] == "safe"
    assert result["contradictions"]


def test_compare_candidates_uses_source_intelligence_score():
    from atlas.research.adapters.compare import compare_candidates

    low = {"id": "low", "title": "Low", "intelligence": {"score": 20, "confidence": "low"}}
    high = {"id": "high", "title": "High", "intelligence": {"score": 80, "confidence": "high"}}

    result = compare_candidates([low, high])

    assert result["ranked"][0]["id"] == "high"
    assert result["ranked"][0]["confidence"] == "high"


def test_adapter_cli_document_and_compare(tmp_path, capsys):
    from atlas.cli import main

    doc = tmp_path / "note.md"
    doc.write_text("A useful research note.", encoding="utf-8")
    cand_a = tmp_path / "a.json"
    cand_b = tmp_path / "b.json"
    cand_a.write_text(json.dumps({"id": "a", "policy": {"ok": True, "risk_flags": []}, "missing_proof": []}), encoding="utf-8")
    cand_b.write_text(json.dumps({"id": "b", "policy": {"ok": False, "risk_flags": ["blocked"]}, "missing_proof": ["blocked"]}), encoding="utf-8")

    assert main(["adapter", "document", str(doc)]) == 0
    assert main(["adapter", "compare", str(cand_a), str(cand_b)]) == 0
    output = capsys.readouterr().out
    assert "note.md" in output
    assert "contradictions" in output


def test_adapter_cli_huggingface(monkeypatch, capsys):
    import atlas.research.adapters.huggingface as hf
    from atlas.cli import main

    monkeypatch.setattr(hf, "validate_external_url", lambda url: _Policy(ok=True, normalized_url=url))
    monkeypatch.setattr(hf, "_fetch_hf_json", lambda url: {
        "ok": True,
        "status": 200,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
        "data": {"modelId": "example/model", "siblings": [{"rfilename": "README.md"}], "cardData": {"license": "mit"}},
    })

    assert main(["adapter", "huggingface", "https://huggingface.co/example/model"]) == 0
    output = capsys.readouterr().out
    assert "huggingface_model" in output
    assert "download_performed" in output
