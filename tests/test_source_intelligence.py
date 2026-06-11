def test_source_intelligence_scores_known_safe_github_candidate_higher():
    from atlas.research.source_intelligence import source_intelligence

    candidate = {
        "source_type": "github",
        "metadata": {
            "license": "MIT",
            "stars": 1200,
            "description": "Useful project",
            "pushed_at": "2026-01-01T00:00:00Z",
            "archived": False,
            "file_surface": {
                "tree_fetch_ok": True,
                "dependency_manifests": ["pyproject.toml"],
                "package_ecosystems": ["python"],
                "has_tests": True,
                "test_files_count": 12,
                "has_ci": True,
                "has_security_policy": True,
                "has_dependabot": True,
            },
        },
        "policy": {"ok": True, "risk_flags": []},
        "missing_proof": ["No dependency audit yet."],
    }

    result = source_intelligence(candidate)

    assert result["score"] >= 70
    assert result["confidence"] in {"medium", "high"}
    assert result["recommended_reuse_tier"] in {"adapt_pattern", "copy_edit"}
    assert any("Dependency manifests observed" in item for item in result["strengths"])
    assert any("Test surface observed" in item for item in result["strengths"])
    assert result["next_actions"]


def test_source_intelligence_rejects_failed_policy_candidate():
    from atlas.research.source_intelligence import source_intelligence

    result = source_intelligence({
        "source_type": "web",
        "metadata": {"license": "unknown"},
        "policy": {"ok": False, "risk_flags": ["domain_not_approved"]},
        "missing_proof": [],
    })

    assert result["score"] < 40
    assert result["recommended_reuse_tier"] == "reject"
    assert "domain_not_approved" in result["risk_flags"]


def test_source_intelligence_keeps_restrictive_license_reference_only():
    from atlas.research.source_intelligence import source_intelligence

    candidate = {
        "source_type": "github",
        "metadata": {
            "license": "AGPL-3.0",
            "stars": 35000,
            "description": "Useful research system",
            "pushed_at": "2026-01-01T00:00:00Z",
            "file_surface": {
                "tree_fetch_ok": True,
                "dependency_manifests": ["pyproject.toml"],
                "has_tests": True,
                "test_files_count": 20,
                "has_ci": True,
            },
        },
        "policy": {"ok": True, "risk_flags": []},
        "missing_proof": [],
    }

    result = source_intelligence(candidate)

    assert result["recommended_reuse_tier"] == "reference_only"
    assert "license_requires_explicit_review_before_copy_or_adapt" in result["risk_flags"]
    assert any("reference-only" in action for action in result["next_actions"])


def test_source_intelligence_treats_noassertion_as_unknown_license():
    from atlas.research.source_intelligence import source_intelligence

    candidate = {
        "source_type": "github",
        "metadata": {
            "license": "NOASSERTION",
            "stars": 100000,
            "description": "Large source-available system",
            "pushed_at": "2026-01-01T00:00:00Z",
            "file_surface": {
                "tree_fetch_ok": True,
                "dependency_manifests": ["package.json"],
                "has_tests": True,
                "test_files_count": 10,
                "has_ci": True,
            },
        },
        "policy": {"ok": True, "risk_flags": []},
        "missing_proof": [],
    }

    result = source_intelligence(candidate)

    assert result["recommended_reuse_tier"] == "reference_only"
    assert any("Verify license" in action for action in result["next_actions"])
