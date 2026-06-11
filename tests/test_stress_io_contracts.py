import json
from pathlib import Path


def test_task_log_stress_counts_priority_and_malformed_lines(tmp_path: Path):
    from atlas.research.task_log import cancel_task, current_tasks, enqueue_task, next_task, queue_status, requeue_task, update_task_status
    from atlas.research.task_types import ResearchTask, TaskPriority, TaskStatus, TaskType

    path = tmp_path / "task_log.jsonl"
    priorities = [
        TaskPriority.IDLE,
        TaskPriority.BACKGROUND,
        TaskPriority.NORMAL,
        TaskPriority.STALE_RECHECK,
        TaskPriority.URGENT,
    ]
    tasks = []
    for index in range(75):
        task = ResearchTask.create(
            type=TaskType.CUSTOM,
            topic=f"Stress task {index}",
            priority=priorities[index % len(priorities)],
        )
        enqueue_task(task, path=path)
        tasks.append(task)

    path.write_text(path.read_text(encoding="utf-8") + "{bad json}\n", encoding="utf-8")
    update_task_status(tasks[0].id, TaskStatus.COMPLETE, result={"ok": True}, path=path)
    cancel_task(tasks[1].id, reason="stress cancel", path=path)
    requeue_task(tasks[1].id, reason="stress requeue", path=path)

    status = queue_status(path=path)
    assert status["total"] == 75
    assert status["by_status"]["queued"] == 74
    assert status["by_status"]["complete"] == 1
    assert status["by_priority"]["urgent"] == 15
    assert next_task(path=path)["priority"] == "urgent"
    assert len(current_tasks(path=path)) == 75


def test_local_doc_ingest_stress_limits_and_output_shape(monkeypatch, tmp_path: Path):
    import atlas.store.evidence_ledger as evidence_ledger
    import atlas.store.files as files
    from atlas.ingest.local_docs import MAX_FILE_BYTES, ingest_local_docs

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    files.KIND_DIRS = {"evidence": tmp_path / "data" / "evidence"}
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    docs = tmp_path / "docs"
    docs.mkdir()
    for index in range(8):
        (docs / f"doc-{index}.md").write_text(f"Useful doc {index}.", encoding="utf-8")
    (docs / "skip.exe").write_text("not allowed", encoding="utf-8")
    (docs / "too-large.txt").write_bytes(b"a" * (MAX_FILE_BYTES + 1))

    result = ingest_local_docs(str(docs), recursive=True, max_files=5, project_ref="Stress")

    assert result["success"] is True
    assert result["counts"]["ingested"] == 5
    assert result["counts"]["skipped"] == 5
    assert all("path" in item and "reason" in item for item in result["skipped"])
    assert len(files.list_objects("evidence")) == 5
    assert len(evidence_ledger.read_ledger()) == 5


def test_source_fetch_success_contract_without_real_network(monkeypatch):
    from atlas.research import source_fetch

    class FakeHeaders:
        def get(self, key, default=""):
            if key == "content-type":
                return "text/html; charset=utf-8"
            return default

    class FakeResponse:
        status = 200
        headers = FakeHeaders()

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self, _size):
            return b"<html><head><title>Stress Fetch</title><script>bad()</script></head><body>Useful external source.</body></html>"

    class FakeOpener:
        def open(self, _request, timeout):
            assert timeout == source_fetch.TIMEOUT_SECONDS
            return FakeResponse()

    monkeypatch.setattr(source_fetch, "validate_external_url", lambda url: type("Policy", (), {
        "ok": True,
        "normalized_url": "https://example.com/source",
    })())
    monkeypatch.setattr(source_fetch.urllib.request, "build_opener", lambda _handler: FakeOpener())

    fetched = source_fetch.fetch_url("https://example.com/source")

    assert fetched.ok is True
    assert fetched.status == 200
    assert fetched.title == "Stress Fetch"
    assert "Useful external source." in fetched.excerpt
    assert "script" not in fetched.excerpt.lower()
    assert fetched.bytes_read > 0
    assert fetched.to_dict()["security"]["grade"] == "low"


def test_url_policy_blocks_dns_resolution_to_private_ip(monkeypatch):
    import socket
    from atlas.security.url_policy import validate_external_url

    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", 443)),
    ])

    result = validate_external_url("https://example.com/private")

    assert result.ok is False
    assert result.risk_flags == ["private_or_local_address"]


def test_mcp_request_research_blocks_unsafe_link(monkeypatch, tmp_path: Path):
    import asyncio
    from atlas.mcp_server.server import build_server
    import atlas.research.task_log as task_log

    monkeypatch.setenv("CAPABILITY_ATLAS_HOME", str(tmp_path))
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"

    async def run():
        _content, meta = await build_server().call_tool("request_research", {
            "topic": "Unsafe MCP link",
            "provided_links": ["http://127.0.0.1:9000/secret"],
        })
        return meta["result"]

    result = asyncio.run(run())

    assert result["success"] is False
    assert result["error"] == "security gate blocked task intake"
    assert task_log.current_tasks() == []


def test_security_audit_json_serializable_and_stable(monkeypatch, tmp_path: Path):
    import atlas.research.task_log as task_log
    import atlas.store.files as files
    from atlas.reports.seed import seed_sample_project_objects
    from atlas.reports.source_review import write_initial_sample_project_source_reviews
    from atlas.security.audit import security_audit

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
    write_initial_sample_project_source_reviews()
    seed_sample_project_objects()

    report = security_audit()
    encoded = json.dumps(report, sort_keys=True)

    assert report["status"] == "clean"
    assert "mcp_surface" in encoded
    assert report["mcp_surface"]["write_tools_exposed"] == []
