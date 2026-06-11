"""Research task type definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid


class TaskType(str, Enum):
    CAPABILITY_REVIEW = "capability_review"
    SOURCE_REVIEW = "source_review"
    LINK_REVIEW = "link_review"
    CODEBASE_INVENTORY = "codebase_inventory"
    DEPENDENCY_REVIEW = "dependency_review"
    SECURITY_REVIEW = "security_review"
    PLAN_VALIDATION = "plan_validation"
    OPPORTUNITY_SCAN = "opportunity_scan"
    CUSTOM = "custom"


class TaskPriority(str, Enum):
    URGENT = "urgent"
    NORMAL = "normal"
    BACKGROUND = "background"
    STALE_RECHECK = "stale_recheck"
    IDLE = "idle"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    BLOCKED = "blocked"
    NEEDS_REVIEW = "needs_review"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class ResearchTask:
    id: str
    type: TaskType
    topic: str
    requested_by: str = "operator"
    project_ref: Optional[str] = None
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.QUEUED
    allowed_sources: List[str] = field(default_factory=lambda: ["atlas_only"])
    provided_links: List[str] = field(default_factory=list)
    desired_output: str = "decision_packet"
    budget: Dict[str, Any] = field(default_factory=lambda: {
        "max_runtime_minutes": 30,
        "max_sources": 20,
        "max_cost_usd": 0,
    })
    stop_condition: str = ""
    created_at: str = ""
    updated_at: str = ""
    result: Optional[Dict[str, Any]] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = now_utc()
        if not self.updated_at:
            self.updated_at = self.created_at

    @classmethod
    def create(
        cls,
        *,
        type: TaskType,
        topic: str,
        requested_by: str = "operator",
        priority: TaskPriority = TaskPriority.NORMAL,
        project_ref: Optional[str] = None,
        allowed_sources: Optional[List[str]] = None,
        provided_links: Optional[List[str]] = None,
        desired_output: str = "decision_packet",
        budget: Optional[Dict[str, Any]] = None,
        stop_condition: str = "",
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "ResearchTask":
        return cls(
            id=f"task_{uuid.uuid4().hex[:12]}",
            type=type,
            topic=topic,
            requested_by=requested_by,
            project_ref=project_ref,
            priority=priority,
            allowed_sources=allowed_sources or ["atlas_only"],
            provided_links=provided_links or [],
            desired_output=desired_output,
            budget=budget or {
                "max_runtime_minutes": 30,
                "max_sources": 20,
                "max_cost_usd": 0,
            },
            stop_condition=stop_condition,
            tags=tags or [],
            metadata=metadata or {},
        )

    def update_status(self, status: TaskStatus) -> None:
        self.status = status
        self.updated_at = now_utc()

    def set_result(self, result: Dict[str, Any]) -> None:
        self.result = result
        self.update_status(TaskStatus.COMPLETE)

    def is_pending(self) -> bool:
        return self.status in {TaskStatus.QUEUED, TaskStatus.BLOCKED}

    def is_active(self) -> bool:
        return self.status == TaskStatus.RUNNING

    def is_complete(self) -> bool:
        return self.status in {TaskStatus.COMPLETE, TaskStatus.FAILED, TaskStatus.CANCELLED}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type.value,
            "topic": self.topic,
            "requested_by": self.requested_by,
            "project_ref": self.project_ref,
            "priority": self.priority.value,
            "status": self.status.value,
            "allowed_sources": self.allowed_sources,
            "provided_links": self.provided_links,
            "desired_output": self.desired_output,
            "budget": self.budget,
            "stop_condition": self.stop_condition,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "result": self.result,
            "tags": self.tags,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResearchTask":
        return cls(
            id=data["id"],
            type=TaskType(data.get("type", "custom")),
            topic=data["topic"],
            requested_by=data.get("requested_by", "unknown"),
            project_ref=data.get("project_ref"),
            priority=TaskPriority(data.get("priority", "normal")),
            status=TaskStatus(data.get("status", "queued")),
            allowed_sources=list(data.get("allowed_sources", [])),
            provided_links=list(data.get("provided_links", [])),
            desired_output=data.get("desired_output", "decision_packet"),
            budget=dict(data.get("budget", {})),
            stop_condition=data.get("stop_condition", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            result=data.get("result"),
            tags=list(data.get("tags", [])),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass
class ResearchTaskQueue:
    tasks: List[ResearchTask] = field(default_factory=list)
    max_size: int = 500

    @property
    def count(self) -> int:
        return len(self.tasks)

    @property
    def pending_count(self) -> int:
        return sum(1 for task in self.tasks if task.is_pending())

    def add(self, task: ResearchTask) -> bool:
        if len(self.tasks) >= self.max_size:
            return False
        self.tasks.append(task)
        return True

    def get_next(self) -> Optional[ResearchTask]:
        pending = [task for task in self.tasks if task.status == TaskStatus.QUEUED]
        if not pending:
            return None
        priority_order = {
            TaskPriority.URGENT: 0,
            TaskPriority.STALE_RECHECK: 1,
            TaskPriority.NORMAL: 2,
            TaskPriority.BACKGROUND: 3,
            TaskPriority.IDLE: 4,
        }
        pending.sort(key=lambda task: (priority_order[task.priority], task.created_at))
        return pending[0]

    def get_by_id(self, task_id: str) -> Optional[ResearchTask]:
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {"version": 1, "tasks": [task.to_dict() for task in self.tasks]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResearchTaskQueue":
        return cls(tasks=[ResearchTask.from_dict(item) for item in data.get("tasks", [])])
