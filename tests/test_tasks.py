from pathlib import Path

from atlas.research.task_log import cancel_task, current_tasks, enqueue_task, get_task, get_task_history, queue_status, requeue_task, update_task_status
from atlas.research.task_types import ResearchTask, ResearchTaskQueue, TaskPriority, TaskStatus, TaskType


def test_task_queue_priority_order():
    queue = ResearchTaskQueue()
    background = ResearchTask.create(type=TaskType.CUSTOM, topic="Background", priority=TaskPriority.BACKGROUND)
    urgent = ResearchTask.create(type=TaskType.CUSTOM, topic="Urgent", priority=TaskPriority.URGENT)
    queue.add(background)
    queue.add(urgent)

    assert queue.get_next() is urgent


def test_task_log_current_state(tmp_path: Path):
    path = tmp_path / "task_log.jsonl"
    task = ResearchTask.create(type=TaskType.SOURCE_REVIEW, topic="Review source")

    enqueue_task(task, path=path)
    update_task_status(task.id, TaskStatus.COMPLETE, reason="done", result={"ok": True}, path=path)

    tasks = current_tasks(path=path)
    assert len(tasks) == 1
    assert tasks[0]["status"] == "complete"
    assert tasks[0]["result"] == {"ok": True}


def test_task_log_show_history_cancel_requeue_and_status(tmp_path: Path):
    path = tmp_path / "task_log.jsonl"
    urgent = ResearchTask.create(type=TaskType.CUSTOM, topic="Urgent", priority=TaskPriority.URGENT)
    background = ResearchTask.create(type=TaskType.CUSTOM, topic="Background", priority=TaskPriority.BACKGROUND)

    enqueue_task(background, path=path)
    enqueue_task(urgent, path=path)
    assert queue_status(path=path)["next_task"]["id"] == urgent.id
    assert get_task(urgent.id, path=path)["topic"] == "Urgent"

    cancelled = cancel_task(urgent.id, reason="not needed", path=path)
    assert cancelled["success"] is True
    assert get_task(urgent.id, path=path)["status"] == "cancelled"
    assert get_task_history(urgent.id, path=path)[-1]["reason"] == "not needed"

    requeued = requeue_task(urgent.id, reason="needed again", path=path)
    assert requeued["success"] is True
    assert get_task(urgent.id, path=path)["status"] == "queued"
    status = queue_status(path=path)
    assert status["by_priority"]["urgent"] == 1
    assert status["by_status"]["queued"] == 2
