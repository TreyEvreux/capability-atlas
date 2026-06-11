"""Read-only/task-intake MCP server for Capability Atlas."""

from __future__ import annotations

import sys
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

from atlas.agent_interface import agent_context, request_research_task
from atlas.research.scheduler import scheduler_status
from atlas.research.task_log import current_tasks, get_task, get_task_history, queue_status
from atlas.review import review_queue
from atlas.store.files import read_object
from atlas.store.query import atlas_status, search
from atlas.validation.plan_reality import validate_plan_reality


INSTRUCTIONS = """Capability Atlas exposes read-only capability intelligence and safe task intake.
External/project callers can search, request context, inspect queues, validate plan reality,
and enqueue research tasks. This server does not promote claims, mutate project repos,
install packages, execute external code, or mark review outcomes."""


def build_server() -> FastMCP:
    mcp = FastMCP("Capability Atlas", instructions=INSTRUCTIONS)

    @mcp.tool()
    def atlas_health() -> Dict[str, Any]:
        """Return Atlas store and queue status."""
        return {"status": atlas_status(), "queue": queue_status(), "review": review_queue(), "scheduler": scheduler_status()}

    @mcp.tool()
    def search_atlas(query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search Atlas truth objects."""
        return search(query, limit=limit)

    @mcp.tool()
    def get_atlas_object(kind: str, object_id: str) -> Dict[str, Any]:
        """Read one Atlas object by kind and id."""
        return read_object(kind, object_id)

    @mcp.tool()
    def get_agent_context(
        query: str,
        project_ref: Optional[str] = None,
        include_unverified: bool = False,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """Return project/agent context for a query."""
        return agent_context(
            query,
            project_ref=project_ref,
            include_unverified=include_unverified,
            limit=limit,
        )

    @mcp.tool()
    def request_research(
        topic: str,
        task_type: str = "custom",
        priority: str = "normal",
        requested_by: str = "mcp-client",
        project_ref: Optional[str] = None,
        provided_links: Optional[List[str]] = None,
        desired_output: str = "decision_packet",
    ) -> Dict[str, Any]:
        """Enqueue a governed Atlas research task."""
        return request_research_task(
            topic,
            task_type=task_type,
            priority=priority,
            requested_by=requested_by,
            project_ref=project_ref,
            provided_links=provided_links,
            desired_output=desired_output,
        )

    @mcp.tool()
    def list_research_queue() -> Dict[str, Any]:
        """Return current research queue status and tasks."""
        return {"status": queue_status(), "tasks": current_tasks()}

    @mcp.tool()
    def get_research_task(task_id: str) -> Dict[str, Any]:
        """Return one research task and its event history."""
        return {
            "task": get_task(task_id) or {},
            "history": get_task_history(task_id),
        }

    @mcp.tool()
    def validate_plan(project_ref: Optional[str] = None) -> Dict[str, Any]:
        """Validate modeled goals/capabilities against mechanical reality."""
        return validate_plan_reality(project_ref=project_ref)

    @mcp.tool()
    def list_review_items() -> Dict[str, Any]:
        """List reviewable artifacts. This tool does not mark outcomes."""
        return review_queue()

    @mcp.tool()
    def get_scheduler_status() -> Dict[str, Any]:
        """Return stale-recheck candidates, idle topics, and queued scheduler work."""
        return scheduler_status()

    return mcp


def help_text() -> str:
    return (
        "usage: atlas-mcp [--help]\n\n"
        "Run the Capability Atlas MCP server over stdio.\n\n"
        "The MCP surface is read-only/status/context plus governed task intake. "
        "It does not promote claims, mark reviews, install packages, execute code, "
        "or mutate projects."
    )


def main(argv: Optional[List[str]] = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if any(arg in {"-h", "--help"} for arg in args):
        print(help_text())
        return
    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
