from calendar import monthrange
from datetime import timedelta

from app.common.time import utc_now
from app.models import Task
from app.services.user_preferences import get_workday_weekdays, get_user_week_start_day


VALID_RECURRENCE_RULES = ("daily", "weekly", "weekdays", "monthly")
VALID_WEEKDAY_VALUES = tuple(range(7))


def get_recurrence_error_message():
    """Return one shared validation message for supported rules."""
    return (
        "recurrence_rule must be one of: daily, weekly, weekdays, monthly"
    )


def normalize_recurrence_rule(value):
    """Normalize recurrence rule text while allowing null to disable it."""
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ValueError(get_recurrence_error_message())

    normalized = value.strip().lower()
    if normalized not in VALID_RECURRENCE_RULES:
        raise ValueError(get_recurrence_error_message())
    return normalized


def parse_recurrence_days(value):
    """Normalize weekday indexes used by weekly recurring tasks."""
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ValueError("recurrence_days must be an array of weekday numbers")

    normalized = []
    seen = set()
    for item in value:
        try:
            weekday = int(item)
        except (TypeError, ValueError):
            raise ValueError(
                "recurrence_days must contain weekday numbers 0 through 6"
            )
        if weekday not in VALID_WEEKDAY_VALUES:
            raise ValueError(
                "recurrence_days must contain weekday numbers 0 through 6"
            )
        if weekday not in seen:
            normalized.append(weekday)
            seen.add(weekday)
    return sorted(normalized)


def add_months(dt_value, months):
    """Shift one datetime by whole months while clamping day overflow."""
    month_index = (dt_value.month - 1) + months
    year = dt_value.year + (month_index // 12)
    month = (month_index % 12) + 1
    day = min(dt_value.day, monthrange(year, month)[1])
    return dt_value.replace(year=year, month=month, day=day)


def next_weekly_datetime(reference, interval, weekdays):
    """Find the next matching weekday after the reference datetime."""
    weekdays = weekdays or [reference.weekday()]
    candidate = reference
    reference_week_start = reference.date() - timedelta(
        days=reference.weekday()
    )
    searched_days = 0
    limit = max(14 * interval, 14)

    while searched_days < limit:
        candidate = candidate + timedelta(days=1)
        searched_days += 1
        candidate_week_start = candidate.date() - timedelta(
            days=candidate.weekday()
        )
        week_block = (
            candidate_week_start - reference_week_start
        ).days // 7
        if (
            candidate.weekday() in weekdays
            and candidate > reference
            and week_block % interval == 0
        ):
            return candidate

    raise ValueError("Unable to compute next weekly occurrence")


def _compute_next_weekday_occurrence(reference, interval, week_start_day):
    workdays = set(get_workday_weekdays(week_start_day))
    candidate = reference
    remaining = interval
    while remaining > 0:
        candidate = candidate + timedelta(days=1)
        if candidate.weekday() in workdays:
            remaining -= 1
    return candidate


def _compute_previous_weekday_occurrence(reference, interval, week_start_day):
    workdays = set(get_workday_weekdays(week_start_day))
    candidate = reference
    remaining = interval
    while remaining > 0:
        candidate = candidate - timedelta(days=1)
        if candidate.weekday() in workdays:
            remaining -= 1
    return candidate


def compute_next_occurrence(reference, rule, interval, recurrence_days=None, user_id=None, week_start_day=None):
    """Return the next datetime for a recurring schedule anchor."""
    if rule == "daily":
        return reference + timedelta(days=interval)
    if rule == "weekdays":
        effective_week_start_day = week_start_day or (
            get_user_week_start_day(user_id) if user_id else "monday"
        )
        return _compute_next_weekday_occurrence(
            reference, interval, effective_week_start_day
        )
    if rule == "weekly":
        return next_weekly_datetime(reference, interval, recurrence_days)
    if rule == "monthly":
        return add_months(reference, interval)
    raise ValueError(get_recurrence_error_message())


def _get_task_schedule_offsets(task, reference):
    start_offset = None
    due_offset = None
    reminder_offset = None

    if task.start_at:
        start_offset = task.start_at - reference
    if task.due_date:
        due_offset = task.due_date - reference
    if task.reminder_at:
        reminder_offset = task.reminder_at - reference
    return start_offset, due_offset, reminder_offset


def _apply_task_schedule_offsets(task, reference, start_offset, due_offset, reminder_offset):
    if start_offset is not None:
        task.start_at = reference + start_offset
    if due_offset is not None:
        task.due_date = reference + due_offset
    if reminder_offset is not None:
        task.reminder_at = reference + reminder_offset


def realign_weekday_recurring_tasks_for_week_start_change(
    user_id,
    previous_week_start_day,
    next_week_start_day,
    now=None,
):
    if previous_week_start_day == next_week_start_day:
        return 0

    now = now or utc_now()
    tasks = Task.query.filter(
        Task.user_id == user_id,
        Task.status != "completed",
        Task.recurrence_rule == "weekdays",
    ).all()
    updated_count = 0

    for task in tasks:
        reference = task.start_at or task.due_date or task.reminder_at
        if reference is None or reference <= now:
            continue

        interval = max(task.recurrence_interval or 1, 1)
        previous_reference = _compute_previous_weekday_occurrence(
            reference,
            interval,
            previous_week_start_day,
        )
        next_reference = compute_next_occurrence(
            previous_reference,
            "weekdays",
            interval,
            week_start_day=next_week_start_day,
        )
        if next_reference == reference:
            continue
        if task.recurrence_end_at and next_reference > task.recurrence_end_at:
            continue

        start_offset, due_offset, reminder_offset = _get_task_schedule_offsets(
            task, reference
        )
        _apply_task_schedule_offsets(
            task,
            next_reference,
            start_offset,
            due_offset,
            reminder_offset,
        )
        task.reschedule_count = int(task.reschedule_count or 0) + 1
        updated_count += 1

    return updated_count


def build_next_recurring_task(task):
    """Create the next task instance after one recurring task is completed."""
    if not task.recurrence_rule:
        return None

    reference = task.start_at or task.due_date or task.reminder_at
    if reference is None:
        return None

    interval = max(task.recurrence_interval or 1, 1)
    recurrence_days = task.recurrence_days
    next_reference = compute_next_occurrence(
        reference,
        task.recurrence_rule,
        interval,
        recurrence_days=recurrence_days,
        user_id=task.user_id,
    )
    if task.recurrence_end_at and next_reference > task.recurrence_end_at:
        return None

    start_offset = None
    due_offset = None
    reminder_offset = None

    start_offset, due_offset, reminder_offset = _get_task_schedule_offsets(
        task, reference
    )

    next_task = Task(
        title=task.title,
        description=task.description,
        status="pending",
        priority=task.priority,
        estimated_duration_minutes=task.estimated_duration_minutes,
        recurrence_rule=task.recurrence_rule,
        recurrence_interval=interval,
        recurrence_end_at=task.recurrence_end_at,
        auto_complete_on_overdue=task.auto_complete_on_overdue,
        is_pinned=task.is_pinned,
        sort_order=task.sort_order,
        notify_enabled=task.notify_enabled,
        notify_offset_minutes=task.notify_offset_minutes,
        user_id=task.user_id,
        list_id=task.list_id,
        weekly_goal_id=task.weekly_goal_id,
    )
    next_task.set_tags(task.tags)
    next_task.set_notify_channels(task.notify_channels)
    next_task.set_recurrence_days(recurrence_days)

    _apply_task_schedule_offsets(
        next_task,
        next_reference,
        start_offset,
        due_offset,
        reminder_offset,
    )

    return next_task
