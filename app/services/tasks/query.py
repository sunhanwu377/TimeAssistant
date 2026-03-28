from sqlalchemy import or_

from app.common.time import parse_iso_datetime
from app.models import Task
from app.services.tasks.service import normalize_priority


VALID_TIME_FIELDS = (
    "start_at",
    "due_date",
    "reminder_at",
    "created_at",
    "updated_at",
)


def build_task_search_query(user_id, filters):
    """Build a filtered task query for task list/search endpoints."""
    query = Task.query.filter_by(user_id=user_id)

    list_id = filters.get("list_id")
    list_ids = filters.get("list_ids")
    status = filters.get("status")
    priority = filters.get("priority")
    keyword = filters.get("q")
    tag = filters.get("tag")
    pinned = filters.get("pinned")
    due_before = filters.get("due_before")
    due_after = filters.get("due_after")
    reminder_before = filters.get("reminder_before")
    notify_enabled = filters.get("notify_enabled")
    notify_channel = filters.get("notify_channel")
    time_field = filters.get("time_field")
    time_from = filters.get("time_from")
    time_to = filters.get("time_to")

    if list_id is not None:
        query = query.filter_by(list_id=list_id)
    if list_ids:
        query = query.filter(Task.list_id.in_(list_ids))
    if status:
        normalized_status = status.strip().lower()
        if normalized_status == "pending":
            query = query.filter(Task.status != "completed")
        else:
            query = query.filter_by(status=normalized_status)
    if priority:
        query = query.filter_by(priority=normalize_priority(priority))
    if keyword:
        like_pattern = "%" + keyword.strip() + "%"
        query = query.filter(
            or_(
                Task.title.ilike(like_pattern),
                Task.description.ilike(like_pattern),
                Task.tags_raw.ilike(like_pattern),
            )
        )
    if tag:
        query = query.filter(
            Task.tags_raw.ilike('%"' + tag.strip().lower() + '"%')
        )
    if pinned is not None:
        normalized_pinned = pinned.strip().lower()
        if normalized_pinned not in ("true", "false"):
            raise ValueError("pinned must be true or false")
        query = query.filter_by(is_pinned=(normalized_pinned == "true"))
    if due_before:
        try:
            query = query.filter(
                Task.due_date <= parse_iso_datetime(due_before)
            )
        except ValueError:
            raise ValueError("Invalid due_before format")
    if due_after:
        try:
            query = query.filter(
                Task.due_date >= parse_iso_datetime(due_after)
            )
        except ValueError:
            raise ValueError("Invalid due_after format")
    if reminder_before:
        try:
            query = query.filter(
                Task.reminder_at <= parse_iso_datetime(reminder_before)
            )
        except ValueError:
            raise ValueError("Invalid reminder_before format")
    if notify_enabled is not None:
        normalized_notify_enabled = notify_enabled.strip().lower()
        if normalized_notify_enabled not in ("true", "false"):
            raise ValueError("notify_enabled must be true or false")
        query = query.filter_by(
            notify_enabled=(normalized_notify_enabled == "true")
        )
    if notify_channel:
        query = query.filter(
            Task.notify_channels_raw.ilike(
                '%"' + notify_channel.strip().lower() + '"%'
            )
        )
    if time_field:
        if time_field not in VALID_TIME_FIELDS:
            raise ValueError(
                "time_field must be one of: " + ", ".join(VALID_TIME_FIELDS)
            )
        target_column = getattr(Task, time_field)
        if time_from:
            try:
                query = query.filter(
                    target_column >= parse_iso_datetime(time_from)
                )
            except ValueError:
                raise ValueError("Invalid time_from format")
        if time_to:
            try:
                query = query.filter(
                    target_column <= parse_iso_datetime(time_to)
                )
            except ValueError:
                raise ValueError("Invalid time_to format")

    return query
