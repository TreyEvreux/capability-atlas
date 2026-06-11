from atlas.research.fit_brief import (
    ROUTE_MEMORY_ONLY,
    ROUTE_SECURITY_REVIEW,
    ROUTE_SOURCE_REVIEW,
    normalize_fit_brief,
    to_opportunity,
)


def test_low_confidence_routes_memory_only():
    brief = normalize_fit_brief({
        "title": "Maybe useful",
        "source_ref": "manual",
        "confidence": "low",
        "evidence_refs": ["note"],
    })

    assert brief["recommended_route"] == ROUTE_MEMORY_ONLY


def test_security_language_routes_security_review():
    brief = normalize_fit_brief({
        "title": "Secret scanning tool",
        "source_ref": "https://example.test",
        "summary": "Find leaked credentials and tokens.",
        "evidence_refs": ["https://example.test"],
        "confidence": "high",
    })

    assert brief["recommended_route"] == ROUTE_SECURITY_REVIEW


def test_source_language_routes_source_review():
    brief = normalize_fit_brief({
        "title": "Reusable library",
        "source_ref": "https://example.test/repo",
        "summary": "A package we might copy or adopt.",
        "evidence_refs": ["https://example.test/repo"],
        "confidence": "high",
    })

    assert brief["recommended_route"] == ROUTE_SOURCE_REVIEW
    opportunity = to_opportunity(brief, now="2026-06-01T00:00:00Z")
    assert opportunity["id"] == brief["brief_id"]
    assert opportunity["capability_fit"]
