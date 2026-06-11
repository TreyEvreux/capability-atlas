def test_cost_governor_defaults_to_free_only(monkeypatch, tmp_path):
    import atlas.cost.governor as governor

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))

    free = governor.authorize_spend(lane="free", estimated_cost_usd=0, reason="free check")
    paid = governor.authorize_spend(lane="paid_api", estimated_cost_usd=0.01, reason="paid check")
    status = governor.cost_status()

    assert free["ok"] is True
    assert paid["ok"] is False
    assert paid["reason"] == "paid_api_disabled_by_policy"
    assert status["mode"] == "free_only"
    assert status["blocked_events"] == 1


def test_cost_policy_can_allow_paid_with_explicit_task_budget(monkeypatch, tmp_path):
    import atlas.cost.governor as governor

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    governor.write_policy({"paid_api_enabled": True, "daily_cap_usd": 1.0})
    task = {
        "id": "task-cost",
        "project_ref": "Atlas",
        "budget": {"max_cost_usd": 0.05},
    }

    allowed = governor.authorize_spend(
        lane="paid_api",
        estimated_cost_usd=0.04,
        task=task,
        reason="paid but budgeted",
    )
    blocked = governor.authorize_spend(
        lane="paid_api",
        estimated_cost_usd=0.06,
        task=task,
        reason="too expensive",
    )

    assert allowed["ok"] is True
    assert blocked["ok"] is False
    assert blocked["reason"] == "task_budget_exceeded"


def test_local_model_lane_can_be_disabled(monkeypatch, tmp_path):
    import atlas.cost.governor as governor

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    governor.write_policy({"local_model_enabled": False})

    result = governor.authorize_spend(lane="local_model", estimated_cost_usd=0, reason="local model")

    assert result["ok"] is False
    assert result["reason"] == "local_model_lane_disabled"


def test_cost_cli_status_and_authorize(monkeypatch, tmp_path, capsys):
    from atlas.cli import main

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))

    assert main(["cost", "status"]) == 0
    assert main(["cost", "authorize", "--lane", "paid_api", "--estimated-cost-usd", "0.01"]) == 1
    output = capsys.readouterr().out

    assert "free_only" in output
    assert "paid_api_disabled_by_policy" in output


def test_cost_cli_authorize_returns_zero_when_allowed(monkeypatch, tmp_path, capsys):
    from atlas.cli import main

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))

    assert main(["cost", "authorize", "--lane", "free", "--estimated-cost-usd", "0"]) == 0
    output = capsys.readouterr().out

    assert '"ok": true' in output
