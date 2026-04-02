from app.common.time import utc_now
from app.extensions import db
from app.models import Task, User
from app.services.tasks.recurrence import build_next_recurring_task
from app.services.tasks.schedule_fields import sync_task_schedule_fields

ACTIVE_TASK_STATUSES = ("pending", "not_started", "in_progress", "overdue")
TASK_STATUSES = ACTIVE_TASK_STATUSES + ("completed", )


def complete_task(task, completed_at=None):
    """Mark one task completed and create the next recurring instance."""
    if task.status == "completed":
        return None

    completed_at = completed_at or utc_now()
    task.status = "completed"
    task.completed_at = completed_at
    next_task = build_next_recurring_task(task)
    if next_task is not None:
        db.session.add(next_task)
    return next_task


def derive_task_status(task, now=None):
    """Derive one non-completed task status from its schedule fields."""
    now = now or utc_now()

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
    now = now or utc_now()
    schedule_changed = sync_task_schedule_fields(task, allow_repair=True)
    if task.status == "completed":
        return schedule_changed

    if (
        task.auto_complete_on_overdue
        and task.due_date is not None
        and task.due_date < now
    ):
        complete_task(task, completed_at=now)
        return True

    next_status = derive_task_status(task, now=now)
    if task.status == next_status:
        return schedule_changed

    task.status = next_status
    return True


def refresh_user_task_statuses(user_id, now=None):
    """Refresh all non-completed task statuses for one user."""
    now = now or utc_now()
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
    now = now or utc_now()
    changed_task_ids = []
    for user in User.query.all():
        changed_task_ids.extend(refresh_user_task_statuses(user.id, now=now))
    return changed_task_ids
