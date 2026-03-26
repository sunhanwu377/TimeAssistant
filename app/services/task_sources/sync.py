from datetime import timedelta

from app.common.time import utc_now
from app.extensions import db
from app.models import Task, TaskSource, TaskSourceLink
from app.services.tasks import ensure_user_tags, next_sort_order
from app.services.tasks.schedule_fields import sync_task_schedule_fields
from app.services.tasks.service import normalize_priority
from app.services.task_sources import get_task_source_adapter


def get_task_source_link(task):
    if not task.source_task_source_id:
        return None
    return TaskSourceLink.query.filter_by(
        task_source_id=task.source_task_source_id,
        task_id=task.id,
    ).first()


def sync_task_source(task_source):
    adapter = get_task_source_adapter(task_source.provider)
    if adapter is None:
        raise ValueError("Unsupported provider")

    remote_tasks = adapter.pull_changes(task_source)
    remote_tasks = filter_remote_tasks(task_source, remote_tasks)
    synced_tasks = []

    for remote_task in remote_tasks:
        link = TaskSourceLink.query.filter_by(
            task_source_id=task_source.id,
            external_id=remote_task["external_id"],
            resource_type="task",
        ).first()
        task = link.task if link is not None else None

        if task is None:
            task = Task(
                title=remote_task["title"],
                user_id=task_source.user_id,
                list_id=task_source.list_id,
                sort_order=next_sort_order(task_source.user_id, task_source.list_id),
            )
            db.session.add(task)
            db.session.flush()

        if should_preserve_local_completion(task_source, task, remote_task):
            synced_tasks.append(task)
        else:
            apply_remote_task_to_local(task_source, task, remote_task)

        if link is None:
            link = TaskSourceLink(
                task_source_id=task_source.id,
                task_id=task.id,
                resource_type="task",
                external_id=remote_task["external_id"],
            )
            db.session.add(link)
        link.external_updated_at = remote_task.get("external_updated_at")
        link.last_event = "pull"
        link.last_pulled_at = utc_now()
        link.last_sync_direction = "pull"
        link.set_payload(remote_task.get("raw") or {})
        synced_tasks.append(task)

    task_source.last_synced_at = utc_now()
    task_source.last_error = None
    db.session.commit()
    return synced_tasks


def get_task_source_sync_interval_minutes(task_source):
    value = task_source.sync_config.get("sync_interval_minutes", 5)
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 5


def should_auto_sync_task_source(task_source, now=None):
    now = now or utc_now()
    if not task_source.enabled:
        return False
    adapter = get_task_source_adapter(task_source.provider)
    if adapter is None:
        return False
    capabilities = set(adapter.get_capabilities() or [])
    if "pull" not in capabilities:
        return False

    interval_minutes = get_task_source_sync_interval_minutes(task_source)
    if task_source.last_synced_at is None:
        return True
    return (now - task_source.last_synced_at) >= timedelta(minutes=interval_minutes)


def sync_due_task_sources(now=None):
    now = now or utc_now()
    synced_source_ids = []
    task_sources = TaskSource.query.filter_by(enabled=True).all()
    for task_source in task_sources:
        if not should_auto_sync_task_source(task_source, now=now):
            continue
        try:
            sync_task_source(task_source)
            synced_source_ids.append(task_source.id)
        except ValueError as exc:
            db.session.rollback()
            task_source.last_error = str(exc)
            db.session.add(task_source)
            db.session.commit()
    return synced_source_ids


def apply_remote_task_to_local(task_source, task, remote_task):
    tags = []
    for tag in remote_task.get("tags") or []:
        cleaned = str(tag or "").strip().lower()
        if cleaned:
            tags.append(cleaned)
    for tag in task_source.sync_config.get("default_tags") or []:
        cleaned = str(tag or "").strip().lower()
        if cleaned and cleaned not in tags:
            tags.append(cleaned)
    if tags:
        ensure_user_tags(task_source.user_id, tags)

    task.title = remote_task["title"]
    task.description = remote_task.get("description")
    task.status = remote_task.get("status") or "pending"
    task.completed_at = utc_now() if task.status == "completed" else None
    task.start_at = remote_task.get("start_at")
    task.due_date = remote_task.get("due_date")
    task.priority = normalize_priority(remote_task.get("priority") or "medium")
    task.notify_enabled = bool(remote_task.get("notify_enabled"))
    task.notify_offset_minutes = int(remote_task.get("notify_offset_minutes") or 30)
    task.set_tags(tags)
    task.source_kind = task_source.source_type
    task.source_provider = task_source.provider
    task.source_label = task_source.name
    task.source_external_id = remote_task["external_id"]
    task.source_sync_mode = task_source.sync_mode
    task.source_task_source_id = task_source.id
    task.created_via = "task_source"
    sync_task_schedule_fields(task)


def filter_remote_tasks(task_source, remote_tasks, now=None):
    tasks = list(remote_tasks or [])
    if task_source.source_type != "calendar":
        return tasks

    now = now or utc_now()
    cutoff = now - timedelta(days=get_calendar_lookback_days(task_source))
    filtered = []
    for remote_task in tasks:
        reference_time = (
            remote_task.get("start_at")
            or remote_task.get("due_date")
            or remote_task.get("external_updated_at")
        )
        if reference_time is not None and reference_time < cutoff:
            continue
        filtered.append(remote_task)
    return filtered


def get_calendar_lookback_days(task_source):
    value = task_source.sync_config.get("lookback_days", 7)
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 7


def should_preserve_local_completion(task_source, task, remote_task):
    if task_source.sync_mode != "import_only":
        return False
    if task.status != "completed":
        return False
    return (remote_task.get("status") or "pending") != "completed"


def sync_task_to_remote(task, operation):
    if task.source_sync_mode != "bidirectional" or not task.source_task_source_id:
        return None

    task_source = TaskSource.query.filter_by(
        id=task.source_task_source_id,
        enabled=True,
    ).first()
    if task_source is None:
        return None

    adapter = get_task_source_adapter(task_source.provider)
    if adapter is None:
        raise ValueError("Unsupported provider")

    link = get_task_source_link(task)
    if operation == "create":
        remote_task = adapter.create_remote_task(task_source, task)
        if link is None:
            link = TaskSourceLink(
                task_source_id=task_source.id,
                task_id=task.id,
                resource_type="task",
                external_id=remote_task["external_id"],
            )
            db.session.add(link)
        link.external_id = remote_task["external_id"]
        link.last_pushed_at = utc_now()
        link.last_sync_direction = "push"
        link.set_payload(remote_task.get("raw") or {})
        task.source_external_id = remote_task["external_id"]
        task.source_kind = task_source.source_type
        task.source_provider = task_source.provider
        task.source_label = task_source.name
        task.source_sync_mode = task_source.sync_mode
        task.created_via = task.created_via or "manual"
        return remote_task

    if link is None:
        raise ValueError("Task source link not found")

    if operation == "update":
        remote_task = adapter.update_remote_task(task_source, task, link)
    elif operation == "complete":
        remote_task = adapter.complete_remote_task(task_source, task, link)
    elif operation == "reopen":
        remote_task = adapter.reopen_remote_task(task_source, task, link)
    elif operation == "delete":
        remote_task = adapter.delete_remote_task(task_source, task, link)
    else:
        raise ValueError("Unsupported sync operation")

    link.last_pushed_at = utc_now()
    link.last_sync_direction = "push"
    link.last_event = operation
    link.set_payload(remote_task or {})
    task_source.last_error = None
    return remote_task
