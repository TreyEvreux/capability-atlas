import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest


def _patch_runtime(monkeypatch, tmp_path: Path):
    import atlas.research.task_log as task_log
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    import atlas.store.opportunities as opportunities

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
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    opportunities.OPPORTUNITY_DIR = tmp_path / "data" / "opportunities"
    opportunities.OPPORTUNITY_FILE = opportunities.OPPORTUNITY_DIR / "opportunities.json"
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"


def test_current_cli_surface_runs_end_to_end(monkeypatch, tmp_path, capsys):
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("def run():\n    return 'ok'\n", encoding="utf-8")
    local_doc = tmp_path / "local_doc.md"
    local_doc.write_text("Surface local document.", encoding="utf-8")

    assert main(["seed"]) == 0
    assert main(["status"]) == 0
    assert main(["list", "capability"]) == 0
    assert main(["show", "capability", "cap-source-review"]) == 0
    assert main(["search", "source review", "--limit", "3"]) == 0
    assert main(["report", "source-reuse", "--write"]) == 0
    assert main(["report", "source-intelligence", "--markdown"]) == 0
    assert main(["report", "gaps"]) == 0
    assert main(["report", "opportunities"]) == 0
    assert main(["report", "research-briefs", "--markdown"]) == 0
    assert main(["report", "all", "--write", "--markdown"]) == 0
    assert main([
        "source-review",
        "add",
        "--id",
        "manual-reference-only",
        "--source",
        "https://example.com/tool",
        "--candidate-for",
        "Atlas manual review",
        "--reuse-tier",
        "reference_only",
        "--decision",
        "reference_only",
        "--reason",
        "Reviewed manually as reference material only.",
    ]) == 0
    assert main([
        "task",
        "add",
        "Review Atlas CLI surface",
        "--type",
        "custom",
        "--priority",
        "urgent",
        "--project-ref",
        "QA",
    ]) == 0
    assert main(["task", "list"]) == 0
    assert main(["task", "status"]) == 0
    assert main(["task", "next"]) == 0
    assert main(["task", "run"]) == 0
    from atlas.store.files import list_objects

    briefs = list_objects("research_brief")
    assert briefs
    assert main(["brief", "human", briefs[0]["id"], "--write"]) == 0
    assert main(["task", "run"]) == 0
    assert main(["worker", "status"]) == 0
    assert main(["worker", "pause", "--reason", "surface check"]) == 0
    assert main(["worker", "status"]) == 0
    assert main(["worker", "resume"]) == 0
    assert main(["worker", "run-loop", "--max-tasks", "1"]) == 0
    assert main(["review", "list"]) == 0
    assert main(["promote", "list"]) == 0
    assert main(["agent", "context", "source review", "--limit", "2"]) == 0
    assert main(["agent", "request", "Project agent request", "--priority", "background"]) == 0
    assert main(["idea", "align", "source review automation", "--project-ref", "QA"]) == 0
    assert main(["validate", "plan-reality"]) == 0
    assert main(["ingest", "local-docs", str(local_doc), "--project-ref", "QA"]) == 0
    assert main(["schedule", "status"]) == 0
    assert main(["schedule", "idle-topic", "Surface idle topic", "--reason", "approved"]) == 0
    assert main(["schedule", "idle", "--limit", "1"]) == 0
    assert main(["eval", "golden-queries"]) == 0
    assert main(["eval", "quality"]) == 0
    assert main(["cost", "status"]) == 0
    assert main(["cost", "policy"]) == 0
    assert main(["security", "audit"]) == 0
    assert main(["adapter", "huggingface", "https://example.com/not-hf"]) == 0
    assert main(["adapter", "document", str(local_doc), "--save", "--project-ref", "QA"]) == 0
    assert main(["report", "source-intelligence"]) == 0
    assert main(["report", "v1-readiness", "--markdown", "--write"]) == 0
    assert main(["inventory", str(repo), "--project-id", "qa-repo"]) == 0
    capsys.readouterr()

    assert (tmp_path / "generated" / "reports" / "all.json").exists()
    assert (tmp_path / "generated" / "reports" / "all.md").exists()
    assert list((tmp_path / "generated" / "reports").glob("human_*.md"))
    assert (tmp_path / "generated" / "inventories" / "qa-repo" / "inventory.json").exists()


def test_task_control_cli_commands(monkeypatch, tmp_path, capsys):
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)
    assert main([
        "task",
        "add",
        "Control task",
        "--type",
        "custom",
        "--priority",
        "urgent",
    ]) == 0
    payload = json.loads(capsys.readouterr().out)
    task_id = payload["task_id"]

    assert main(["task", "show", task_id]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["topic"] == "Control task"

    assert main(["task", "history", task_id]) == 0
    history = json.loads(capsys.readouterr().out)
    assert history[0]["event"] == "TASK_QUEUED"

    assert main(["task", "cancel", task_id, "--reason", "cli test"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "cancelled"
    assert main(["task", "requeue", task_id, "--reason", "cli test"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "queued"


def test_task_cli_rejects_unknown_type_before_queueing(monkeypatch, tmp_path):
    from atlas.cli import main

    _patch_runtime(monkeypatch, tmp_path)

    with pytest.raises(SystemExit):
        main(["task", "add", "Bad type", "--type", "source_scan"])


class _HtmlHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<html><head><title>Atlas Fetch Test</title><script>bad()</script></head><body>Useful source text.</body></html>"
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return None


def test_fetch_url_http_blocks_localhost_by_default():
    from atlas.research.source_fetch import fetch_url

    server = HTTPServer(("127.0.0.1", 0), _HtmlHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        fetched = fetch_url(f"http://127.0.0.1:{server.server_port}/source")
    finally:
        server.shutdown()
        thread.join(timeout=2)

    assert fetched.ok is False
    assert "private_or_local_address" in fetched.security["risk_flags"]


def test_strip_html_removes_script_content():
    from atlas.research.source_fetch import _strip_html

    title, body = _strip_html("<html><head><title>Atlas Fetch Test</title><script>bad()</script></head><body>Useful source text.</body></html>")

    assert title == "Atlas Fetch Test"
    assert "Useful source text." in body
    assert "script" not in body.lower()


def test_ledger_and_task_serialization_edge_cases(tmp_path):
    from atlas.research.task_types import ResearchTask, ResearchTaskQueue, TaskStatus, TaskType
    from atlas.store.evidence_ledger import append_ledger_record, read_ledger

    ledger = tmp_path / "ledger.jsonl"
    assert read_ledger(path=ledger) == []
    append_ledger_record({"id": "ev-1"}, path=ledger)
    ledger.write_text(ledger.read_text(encoding="utf-8") + "{bad json}\n", encoding="utf-8")
    assert [row["id"] for row in read_ledger(path=ledger)] == ["ev-1"]

    task = ResearchTask.create(type=TaskType.CUSTOM, topic="Serialize")
    assert task.is_pending()
    task.update_status(TaskStatus.RUNNING)
    assert task.is_active()
    task.set_result({"ok": True})
    assert task.is_complete()

    queue = ResearchTaskQueue(max_size=1)
    assert queue.add(task)
    assert not queue.add(ResearchTask.create(type=TaskType.CUSTOM, topic="Too many"))
    restored = ResearchTaskQueue.from_dict(json.loads(json.dumps(queue.to_dict())))
    assert restored.count == 1
    assert restored.get_by_id(task.id).result == {"ok": True}
