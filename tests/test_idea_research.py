def test_idea_research_routes_local_saved_sources_through_atlas_only():
    from atlas.reports.idea_research import suggested_idea_research_tasks

    report = {
        "idea": "Improve research operations",
        "project_ref": "FreshQA",
        "best_fit_candidates": [
            {
                "candidate_id": "cand-local",
                "title": "project_notes.md",
                "source_ref": "C:\\example\\project_notes.md",
                "missing_proof": ["Document claims are unverified."],
                "risk_flags": [],
            },
            {
                "candidate_id": "cand-web",
                "title": "Example Domain",
                "source_ref": "https://example.com/",
                "missing_proof": ["License still needs review."],
                "risk_flags": [],
            },
        ],
    }

    tasks = suggested_idea_research_tasks(report, priority="urgent", max_tasks=2)

    assert tasks[0]["allowed_sources"] == ["atlas_only"]
    assert tasks[0]["provided_links"] == []
    assert tasks[1]["allowed_sources"] == ["provided_links"]
    assert tasks[1]["provided_links"] == ["https://example.com/"]
