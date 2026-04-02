import re

from app.common.priority import (
    PRIORITY_SORT_WEIGHTS,
    VALID_PRIORITIES,
    get_priority_error_message as get_common_priority_error_message,
    normalize_priority_value,
)
from app.common.time import parse_iso_datetime, utc_now
from sqlalchemy import case

from app.models import Task, TaskList, WeeklyGoal
from app.services.notifications import SUPPORTED_NOTIFY_PROVIDERS
from app.services.tasks.helpers import ensure_user_tags, next_sort_order
from app.services.tasks.recurrence import (
    normalize_recurrence_rule,
    parse_recurrence_days,
)
from app.services.tasks.schedule_fields import sync_task_schedule_fields
from app.services.tasks.statuses import TASK_STATUSES, derive_task_status


VALID_STATUSES = TASK_STATUSES
PRIORITY_LABELS = {
    "high": "high",
    "medium": "medium",
    "low": "low",
}

INLINE_TAG_PATTERN = re.compile(r"#([^\s#]+)")


def get_priority_error_message():
    """Return one shared validation message for supported priorities."""
    return get_common_priority_error_message()


def normalize_priority(value):
    """Normalize priority text while keeping legacy values compatible."""
    return normalize_priority_value(value)


def build_priority_ordering(column):
    """Build a consistent SQL ordering expression for mixed priorities."""
    return case(
        PRIORITY_SORT_WEIGHTS,
        value=column,
        else_=0,
    )


def get_user_list(user_id, list_id):
    """Load one task list scoped to a user."""
    return TaskList.query.filter_by(id=list_id, user_id=user_id).first()


def get_user_task(user_id, task_id):
    """Load one task scoped to a user."""
    return Task.query.filter_by(id=task_id, user_id=user_id).first()


def parse_tags(value):
    """Validate and normalize incoming tag names."""
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ValueError("Tags must be an array of strings")

    normalized = []
    seen = set()
    for tag in value:
        if not isinstance(tag, str):
            raise ValueError("Tags must be an array of strings")
        cleaned = tag.strip().lower()
        if not cleaned:
            continue
        if cleaned not in seen:
            normalized.append(cleaned)
            seen.add(cleaned)
    return normalized


def extract_inline_tags(text):
    """Extract `#tag` fragments from free text and return cleaned text."""
    if not isinstance(text, str):
        return text, []

    raw_tags = INLINE_TAG_PATTERN.findall(text)
    tags = parse_tags(raw_tags)
    cleaned_text = INLINE_TAG_PATTERN.sub("", text)
    cleaned_text = re.sub(r"\s{2,}", " ", cleaned_text).strip()
    return cleaned_text, tags


def merge_tag_lists(*tag_groups):
    """Merge multiple tag lists while preserving order and uniqueness."""
    merged = []
    seen = set()
    for group in tag_groups:
        for tag in parse_tags(group):
            if tag not in seen:
                merged.append(tag)
                seen.add(tag)
    return merged


def parse_notify_channels(value):
    """Validate notification channels against the supported provider set."""
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ValueError("notify_channels must be an array of provider names")

    normalized = []
    seen = set()
    for channel in value:
        if not isinstance(channel, str):
            raise ValueError(
                "notify_channels must be an array of provider names"
            )
        cleaned = channel.strip().lower()
        if cleaned not in SUPPORTED_NOTIFY_PROVIDERS:
            raise ValueError("Unsupported notify channel: " + cleaned)
        if cleaned not in seen:
            normalized.append(cleaned)
            seen.add(cleaned)
    return normalized


def resequence_list(user_id, list_id):
    """Normalize in-list ordering after move, pin or delete operations."""
    tasks = (
        Task.query.filter_by(user_id=user_id, list_id=list_id)
        .order_by(Task.is_pinned.desc(), Task.sort_order.asc(), Task.id.asc())
        .all()
    )
    for index, item in enumerate(tasks):
        item.sort_order = index


def move_task_within_list(user_id, task, target_list_id, target_sort_order):
    """Move a task while preserving list-local ordering."""
    tasks = (
        Task.query.filter_by(user_id=user_id, list_id=target_list_id)
        .order_by(Task.is_pinned.desc(), Task.sort_order.asc(), Task.id.asc())
        .all()
    )

    tasks = [item for item in tasks if item.id != task.id]
    if target_sort_order > len(tasks):
        target_sort_order = len(tasks)

    task.list_id = target_list_id
    tasks.insert(target_sort_order, task)

    for index, item in enumerate(tasks):
        item.sort_order = index


def apply_task_payload(user_id, task, payload, partial=True):
    """Validate and apply a task payload to a Task model instance."""
    original_schedule = (
        task.start_at,
        task.due_date,
        task.reminder_at,
    )
    original_notify_state = (
        task.start_at,
        task.due_date,
        task.reminder_at,
        task.notify_enabled,
        task.notify_offset_minutes,
        tuple(task.notify_channels),
        task.status,
    )
    original_status = task.status

    required_fields = ("title", "list_id")
    if not partial:
        missing = [
            field for field in required_fields if not payload.get(field)
        ]
        if missing:
            return "Missing required fields: " + ", ".join(missing)

    if "title" in payload and not payload.get("title"):
        return "Title cannot be empty"

    if "status" in payload and payload["status"] not in VALID_STATUSES:
        return (
            "Status must be one of: pending, not_started, "
            "in_progress, overdue, completed"
        )

    normalized_priority = None
    if "priority" in payload:
        try:
            normalized_priority = normalize_priority(payload["priority"])
        except ValueError as exc:
            return str(exc)

    if "sort_order" in payload:
        try:
            sort_order = int(payload["sort_order"])
        except (TypeError, ValueError):
            return "sort_order must be an integer"
        if sort_order < 0:
            return "sort_order must be greater than or equal to 0"
    else:
        sort_order = None

    if "estimated_duration_minutes" in payload:
        if payload["estimated_duration_minutes"] in (None, ""):
            estimated_duration_minutes = 30
        else:
            try:
                estimated_duration_minutes = int(payload["estimated_duration_minutes"])
            except (TypeError, ValueError):
                return "estimated_duration_minutes must be an integer"
            if estimated_duration_minutes <= 0:
                return "estimated_duration_minutes must be greater than 0"
    else:
        estimated_duration_minutes = 30

    if "weekly_goal_id" in payload:
        if payload["weekly_goal_id"] in (None, ""):
            weekly_goal_id = None
        else:
            try:
                weekly_goal_id = int(payload["weekly_goal_id"])
            except (TypeError, ValueError):
                return "weekly_goal_id must be an integer"
            if weekly_goal_id <= 0:
                return "weekly_goal_id must be greater than 0"
            weekly_goal = WeeklyGoal.query.filter_by(
                id=weekly_goal_id,
                user_id=user_id,
            ).first()
            if weekly_goal is None:
                return "Weekly goal not found"
    else:
        weekly_goal_id = None

    if "is_pinned" in payload and not isinstance(payload["is_pinned"], bool):
        return "is_pinned must be a boolean"

    if "auto_complete_on_overdue" in payload and not isinstance(
        payload["auto_complete_on_overdue"], bool
    ):
        return "auto_complete_on_overdue must be a boolean"

    if "notify_enabled" in payload and not isinstance(
        payload["notify_enabled"], bool
    ):
        return "notify_enabled must be a boolean"

    if "notify_offset_minutes" in payload:
        try:
            notify_offset_minutes = int(payload["notify_offset_minutes"])
        except (TypeError, ValueError):
            return "notify_offset_minutes must be an integer"
        if notify_offset_minutes < 0:
            return "notify_offset_minutes must be greater than or equal to 0"
    else:
        notify_offset_minutes = None

    if "recurrence_interval" in payload:
        try:
            recurrence_interval = int(payload["recurrence_interval"])
        except (TypeError, ValueError):
            return "recurrence_interval must be an integer"
        if recurrence_interval < 1:
            return "recurrence_interval must be greater than or equal to 1"
    else:
        recurrence_interval = None

    if "tags" in payload:
        try:
            tags = parse_tags(payload["tags"])
        except ValueError as exc:
            return str(exc)
    else:
        tags = None

    if "notify_channels" in payload:
        try:
            notify_channels = parse_notify_channels(payload["notify_channels"])
        except ValueError as exc:
            return str(exc)
    else:
        notify_channels = None

    normalized_recurrence_rule = None
    if "recurrence_rule" in payload:
        try:
            normalized_recurrence_rule = normalize_recurrence_rule(
                payload["recurrence_rule"]
            )
        except ValueError as exc:
            return str(exc)

    if "recurrence_days" in payload:
        try:
            recurrence_days = parse_recurrence_days(
                payload["recurrence_days"]
            )
        except ValueError as exc:
            return str(exc)
    else:
        recurrence_days = None

    if "list_id" in payload:
        task_list = get_user_list(user_id, payload["list_id"])
        if task_list is None:
            return "List not found"
        task.list_id = task_list.id
    if "weekly_goal_id" in payload:
        task.weekly_goal_id = weekly_goal_id

    if "title" in payload:
        task.title = payload["title"]
    if "description" in payload:
        task.description = payload["description"]
    if "priority" in payload:
        task.priority = normalized_priority
    if "estimated_duration_minutes" in payload:
        task.estimated_duration_minutes = estimated_duration_minutes
    elif not partial and not task.estimated_duration_minutes:
        task.estimated_duration_minutes = 30
    if "start_at" in payload:
        if payload["start_at"] in (None, ""):
            task.start_at = None
        else:
            try:
                task.start_at = parse_iso_datetime(payload["start_at"])
            except ValueError:
                return "Invalid start_at format, use ISO 8601"
    if "due_date" in payload:
        if payload["due_date"] in (None, ""):
            task.due_date = None
            task.due_date_inferred = False
        else:
            try:
                task.due_date = parse_iso_datetime(payload["due_date"])
            except ValueError:
                return "Invalid due_date format, use ISO 8601"
    if "start_at" in payload and payload["start_at"] in (None, ""):
        task.start_at_inferred = False
    if (
        "start_at" in payload
        and payload["start_at"] not in (None, "")
        and "due_date" in payload
        and payload["due_date"] not in (None, "")
    ):
        task.start_at_inferred = False
        task.due_date_inferred = False
    if "reminder_at" in payload:
        if payload["reminder_at"] in (None, ""):
            task.reminder_at = None
        else:
            try:
                task.reminder_at = parse_iso_datetime(payload["reminder_at"])
            except ValueError:
                return "Invalid reminder_at format, use ISO 8601"
    if "recurrence_rule" in payload:
        task.recurrence_rule = normalized_recurrence_rule
        if (
            normalized_recurrence_rule != "weekly"
            and "recurrence_days" not in payload
        ):
            task.set_recurrence_days([])
    if "recurrence_interval" in payload:
        task.recurrence_interval = recurrence_interval
    elif not partial and not task.recurrence_interval:
        task.recurrence_interval = 1
    if "recurrence_days" in payload:
        task.set_recurrence_days(recurrence_days)
    if "recurrence_end_at" in payload:
        if payload["recurrence_end_at"] in (None, ""):
            task.recurrence_end_at = None
        else:
            try:
                task.recurrence_end_at = parse_iso_datetime(
                    payload["recurrence_end_at"]
                )
            except ValueError:
                return "Invalid recurrence_end_at format, use ISO 8601"
    if "status" in payload:
        if payload["status"] == "completed":
            task.status = "completed"
            task.completed_at = utc_now()
        else:
            task.completed_at = None
            try:
                sync_task_schedule_fields(task)
            except ValueError as exc:
                return str(exc)
            task.status = derive_task_status(task)
    if "is_pinned" in payload:
        task.is_pinned = payload["is_pinned"]
    if "auto_complete_on_overdue" in payload:
        task.auto_complete_on_overdue = payload["auto_complete_on_overdue"]
    if "notify_enabled" in payload:
        task.notify_enabled = payload["notify_enabled"]
    if notify_offset_minutes is not None:
        task.notify_offset_minutes = notify_offset_minutes
    if sort_order is not None:
        task.sort_order = sort_order
    elif not partial and task.list_id is not None and not task.sort_order:
        task.sort_order = next_sort_order(user_id, task.list_id)
    if tags is not None:
        task.set_tags(tags)
        ensure_user_tags(user_id, tags)
    if notify_channels is not None:
        task.set_notify_channels(notify_channels)

    try:
        sync_task_schedule_fields(task)
    except ValueError as exc:
        return str(exc)

    effective_recurrence_rule = task.recurrence_rule
    if effective_recurrence_rule:
        if not (task.start_at or task.due_date or task.reminder_at):
            return (
                "start_at, due_date or reminder_at is required "
                "when recurrence_rule is set"
            )
        if task.recurrence_interval < 1:
            return "recurrence_interval must be greater than or equal to 1"
        if (
            effective_recurrence_rule == "weekly"
            and not task.recurrence_days
        ):
            default_weekday = (
                task.start_at or task.due_date or task.reminder_at
            )
            task.set_recurrence_days([default_weekday.weekday()])
        if (
            effective_recurrence_rule != "weekly"
            and "recurrence_days" in payload
            and task.recurrence_days
        ):
            return (
                "recurrence_days is only supported "
                "when recurrence_rule is weekly"
            )
        if (
            effective_recurrence_rule != "weekly"
            and task.recurrence_days
        ):
            task.set_recurrence_days([])
        if task.recurrence_end_at:
            anchor = task.start_at or task.due_date or task.reminder_at
            if anchor and task.recurrence_end_at < anchor:
                if partial and "recurrence_end_at" not in payload:
                    task.recurrence_end_at = anchor
                else:
                    return "recurrence_end_at must be later than the task schedule"

    if task.status != "completed":
        task.completed_at = None
        task.status = derive_task_status(task)

    next_schedule = (
        task.start_at,
        task.due_date,
        task.reminder_at,
    )
    schedule_fields_changed = any(
        field in payload for field in ("start_at", "due_date", "reminder_at")
    )
    if (
        task.id is not None
        and schedule_fields_changed
        and original_schedule != next_schedule
        and any(value is not None for value in original_schedule)
    ):
        task.reschedule_count = int(task.reschedule_count or 0) + 1

    next_notify_state = (
        task.start_at,
        task.due_date,
        task.reminder_at,
        task.notify_enabled,
        task.notify_offset_minutes,
        tuple(task.notify_channels),
        task.status,
    )

    if next_notify_state != original_notify_state:
        task.notified_at = None

    if task.notify_enabled and not task.notify_channels:
        return "notify_channels is required when notify_enabled is true"

    if task.notify_enabled and not (
        task.reminder_at or task.start_at or task.due_date
    ):
        return (
            "start_at, due_date or reminder_at is required "
            "when notify_enabled is true"
        )

    return None
