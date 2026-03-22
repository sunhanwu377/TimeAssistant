from datetime import datetime

from app.models import SubTask, Task


VALID_SUBTASK_STATUSES = ("pending", "completed")


def get_user_subtask(user_id, subtask_id):
    """Load one subtask scoped to a user."""
    return SubTask.query.filter_by(id=subtask_id, user_id=user_id).first()


def list_task_subtasks(user_id, task_id):
    """Return subtasks for one task in stable display order."""
    return (
        SubTask.query.filter_by(user_id=user_id, task_id=task_id)
        .order_by(SubTask.sort_order.asc(), SubTask.id.asc())
        .all()
    )


def next_subtask_sort_order(user_id, task_id):
    """Return the next available in-task subtask order."""
    last_subtask = (
        SubTask.query.filter_by(user_id=user_id, task_id=task_id)
        .order_by(SubTask.sort_order.desc(), SubTask.id.desc())
        .first()
    )
    return 0 if last_subtask is None else last_subtask.sort_order + 1


def resequence_subtasks(user_id, task_id):
    """Normalize subtask ordering after create, move or delete actions."""
    subtasks = list_task_subtasks(user_id, task_id)
    for index, subtask in enumerate(subtasks):
        subtask.sort_order = index


def apply_subtask_payload(user_id, subtask, payload, partial=True):
    """Validate and apply a subtask payload."""
    if not partial and not payload.get("title"):
        return "title is required"

    if "title" in payload and not payload.get("title"):
        return "title cannot be empty"

    if "status" in payload:
        if payload["status"] not in VALID_SUBTASK_STATUSES:
            return "status must be one of: pending, completed"

    if "sort_order" in payload:
        try:
            sort_order = int(payload["sort_order"])
        except (TypeError, ValueError):
            return "sort_order must be an integer"
        if sort_order < 0:
            return "sort_order must be greater than or equal to 0"
    else:
        sort_order = None

    if "task_id" in payload:
        parent_task = Task.query.filter_by(
            id=payload["task_id"],
            user_id=user_id,
        ).first()
        if parent_task is None:
            return "task not found"
        subtask.task_id = parent_task.id

    if "title" in payload:
        subtask.title = payload["title"]
    if "status" in payload:
        subtask.status = payload["status"]
        subtask.completed_at = (
            datetime.utcnow() if subtask.status == "completed" else None
        )
    if sort_order is not None:
        subtask.sort_order = sort_order
    elif not partial and not subtask.sort_order:
        subtask.sort_order = next_subtask_sort_order(user_id, subtask.task_id)

    return None
