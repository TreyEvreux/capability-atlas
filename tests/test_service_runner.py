from pathlib import Path


def _patch_runtime(monkeypatch, tmp_path: Path):
    import atlas.research.service_runner as service_runner
    import atlas.research.task_log as task_log
    import atlas.store.files as files

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    files.KIND_DIRS = {
        "capability": tmp_path / "data" / "capabilities",
        "claim": tmp_path / "data" / "claims",
        "evidence": tmp_path / "data" / "evidence",
        "goal": tmp_path / "data" / "goals",
        "opportunity": tmp_path / "data" / "opportunities",
        "decision_packet": tmp_path / "data" / "decision_packets",
        "source_review": tmp_path / "data" / "source_reviews",
        "research_brief": tmp_path / "data" / "research_briefs",
        "relation": tmp_path / "data" / "relations",
    }
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"
    service_runner.STOP_FILE = tmp_path / "data" / "control" / "service_stop.json"
    service_runner.HEALTH_FILE = tmp_path / "data" / "logs" / "service_health.json"
    service_runner.RUN_LOG_FILE = tmp_path / "data" / "logs" / "service_runs.jsonl"
    return service_runner


def test_service_cycle_writes_health_and_log(monkeypatch, tmp_path):
    service_runner = _patch_runtime(monkeypatch, tmp_path)

    result = service_runner.run_service_cycle(max_tasks=1)

    assert result["result"]["status"] == "idle"
    assert service_runner.HEALTH_FILE.exists()
    assert service_runner.RUN_LOG_FILE.exists()


def test_service_stop_blocks_cycles(monkeypatch, tmp_path):
    service_runner = _patch_runtime(monkeypatch, tmp_path)

    stop = service_runner.request_service_stop(reason="test stop")
    result = service_runner.run_bounded_service(cycles=2)

    assert stop["stop_requested"] is True
    assert result["results"][0]["result"]["status"] == "stopped"
    assert service_runner.service_status()["stop"]["stop_requested"] is True
    assert service_runner.clear_service_stop()["stop_requested"] is False


def test_service_cli_status(monkeypatch, tmp_path, capsys):
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)

    assert main(["service", "cycle", "--max-tasks", "1"]) == 0
    assert main(["service", "status"]) == 0
    assert "service_runs.jsonl" in capsys.readouterr().out
