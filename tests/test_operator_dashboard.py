def test_operator_dashboard_surfaces_attention_and_actions(monkeypatch):
    import atlas.reports.operator_dashboard as dashboard

    monkeypatch.setattr(dashboard, "atlas_status", lambda: {"counts": {"evidence": 2}})
    monkeypatch.setattr(dashboard, "queue_status", lambda: {
        "total": 1,
        "by_status": {"queued": 1},
        "by_priority": {"urgent": 1},
        "next_task": {
            "id": "task-1",
            "status": "queued",
            "priority": "urgent",
            "type": "source_review",
            "project_ref": "Atlas",
            "topic": "Review source",
            "provided_links": ["https://example.com"],
            "desired_output": "research_brief",
        },
    })
    monkeypatch.setattr(dashboard, "review_queue", lambda: {
        "total": 1,
        "items": [{
            "kind": "evidence",
            "id": "ev-1",
            "status": "unverified",
            "title": "Source evidence",
            "reason": "evidence is unverified",
        }],
    })
    monkeypatch.setattr(dashboard, "service_status", lambda: {
        "worker": {"paused": True},
        "stop": {"stop_requested": False},
        "health": {},
        "run_log": "run-log.jsonl",
    })
    monkeypatch.setattr(dashboard, "cost_status", lambda: {
        "mode": "free_only",
        "estimated_spend_usd": 0.0,
        "blocked_events": 0,
        "spend_by_lane_usd": {"free": 0.0},
        "policy": {"paid_api_enabled": False},
    })
    monkeypatch.setattr(dashboard, "security_audit", lambda: {"status": "clean", "warnings": []})
    monkeypatch.setattr(dashboard, "scan_state", lambda: {
        "scans": {
            "placeholder": {"status": "clean"},
            "bandit": {"status": "clean"},
            "pip-audit": {"status": "clean"},
        }
    })
    monkeypatch.setattr(dashboard, "scheduler_status", lambda: {"stale_claim_candidates": []})
    monkeypatch.setattr(dashboard, "stale_capability_rankings", lambda: [])

    report = dashboard.operator_dashboard_report()

    assert report["status"] == "attention_needed"
    assert "worker_paused" in report["attention_items"]
    assert "active_queue_items" in report["attention_items"]
    assert "review_backlog" in report["attention_items"]
    assert report["next_task"]["provided_link_count"] == 1
    assert report["recommended_actions"][0]["command"] == "python -m atlas.cli worker resume"


def test_operator_dashboard_markdown_has_control_room_sections(monkeypatch):
    import atlas.reports.operator_dashboard as dashboard

    report = {
        "status": "steady",
        "generated_at": "2026-06-07T00:00:00Z",
        "summary": {
            "queue_total": 0,
            "queue_by_status": {},
            "review_backlog": 0,
            "stale_capability_rankings": 0,
            "stale_claims": 0,
            "security_status": "clean",
            "security_warnings": [],
            "cost_mode": "free_only",
            "estimated_spend_usd": 0.0,
            "worker_paused": False,
            "service_stop_requested": False,
        },
        "recommended_actions": [{
            "priority": 10,
            "title": "Run a real project proof pass",
            "command": "python -m atlas.cli report operator-dashboard --markdown",
            "why": "Quiet operating surface.",
        }],
        "next_task": None,
        "review_sample": [],
        "stale_capability_rankings": [],
        "stale_claims": [],
        "rule": "Advisory dashboard only.",
    }

    md = dashboard.render_operator_dashboard_markdown(report)

    assert "Atlas Operator Dashboard" in md
    assert "At A Glance" in md
    assert "Recommended Actions" in md
    assert "Run a real project proof pass" in md
