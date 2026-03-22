from datetime import datetime

from app.extensions import db
from app.models import Task, User

ACTIVE_TASK_STATUSES = ("pending", "not_started", "in_progress", "overdue")
TASK_STATUSES = ACTIVE_TASK_STATUSES + ("completed", )


def derive_task_status(task, now=None):
    """Derive one non-completed task status from its schedule fields."""
    now = now or datetime.now()

    if task.status == "completed":
        return "completed"

    if task.due_date and task.due_date < now:
        return "overdue"
    if task.start_at and task.start_at > now:
        return "not_started"
    if task.start_at or task.due_date or task.reminder_at:
        return "in_progress"
    return "pending"


def refresh_task_status(task, now=None):
    """Refresh one task in-place and return whether the status changed."""
    now = now or datetime.now()
    if task.status == "completed":
        return False

    next_status = derive_task_status(task, now=now)
    if task.status == next_status:
        return False

    task.status = next_status
    return True


def refresh_user_task_statuses(user_id, now=None):
    """Refresh all non-completed task statuses for one user."""
    now = now or datetime.now()
    tasks = Task.query.filter(
        Task.user_id == user_id,
        Task.status != "completed",
    ).all()

    changed_task_ids = []
    for task in tasks:
        if refresh_task_status(task, now=now):
            changed_task_ids.append(task.id)

    if changed_task_ids:
        db.session.commit()

    return changed_task_ids


def refresh_all_task_statuses(now=None):
    """Refresh all non-completed task statuses for every user."""
    now = now or datetime.now()
    changed_task_ids = []
    for user in User.query.all():
        changed_task_ids.extend(refresh_user_task_statuses(user.id, now=now))
    return changed_task_ids
