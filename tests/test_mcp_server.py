import asyncio
from pathlib import Path


def _patch_runtime(monkeypatch, tmp_path: Path):
    import atlas.research.task_log as task_log
    import atlas.store.audit as audit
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
    audit.AUDIT_FILE = tmp_path / "data" / "audit" / "audit_log.jsonl"
    evidence_ledger.LEDGER_FILE = tmp_path / "data" / "evidence" / "evidence_ledger.jsonl"
    opportunities.OPPORTUNITY_DIR = tmp_path / "data" / "opportunities"
    opportunities.OPPORTUNITY_FILE = opportunities.OPPORTUNITY_DIR / "opportunities.json"
    task_log.TASK_DIR = tmp_path / "data" / "tasks"
    task_log.TASK_LOG_FILE = task_log.TASK_DIR / "task_log.jsonl"


def test_mcp_server_exposes_safe_tool_surface():
    from atlas.mcp_server.server import build_server

    async def run():
        tools = await build_server().list_tools()
        return {tool.name for tool in tools}

    names = asyncio.run(run())

    assert {
        "atlas_health",
        "search_atlas",
        "get_atlas_object",
        "get_agent_context",
        "request_research",
        "list_research_queue",
        "get_research_task",
        "validate_plan",
        "list_review_items",
        "get_scheduler_status",
    } == names
    assert "promote_claim" not in names
    assert "mark_reviewed" not in names


def test_mcp_help_text_documents_safe_boundary():
    from atlas.mcp_server.server import help_text

    text = help_text()

    assert "usage: atlas-mcp" in text
    assert "read-only" in text
    assert "mutate projects" in text


def test_mcp_tools_call_existing_contracts(monkeypatch, tmp_path):
    from atlas.mcp_server.server import build_server
    from atlas.reports.seed import seed_sample_project_objects

    _patch_runtime(monkeypatch, tmp_path)
    seed_sample_project_objects()

    async def run():
        server = build_server()
        _content, search_meta = await server.call_tool("search_atlas", {"query": "source review", "limit": 1})
        _content, request_meta = await server.call_tool("request_research", {
            "topic": "MCP task",
            "priority": "urgent",
            "requested_by": "ExampleProject",
            "project_ref": "ExampleProject",
        })
        _content, task_meta = await server.call_tool("get_research_task", {"task_id": request_meta["result"]["task_id"]})
        return search_meta, request_meta, task_meta

    search_meta, request_meta, task_meta = asyncio.run(run())

    assert search_meta["result"][0]["id"] == "cap-source-review"
    assert request_meta["result"]["success"] is True
    assert task_meta["result"]["task"]["topic"] == "MCP task"
