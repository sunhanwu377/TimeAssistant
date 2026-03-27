from datetime import datetime, time, timedelta

from app.common.time import local_date, local_now, serialize_local_datetime
from app.models import Task
from app.services.tasks.query import build_task_search_query
from app.services.tasks.service import normalize_priority
from app.services.user_preferences import get_user_week_start_day, get_week_start_date


VALID_CALENDAR_VIEWS = ("week", "month")


def parse_calendar_date(value, parse_iso_datetime):
    """Parse a calendar anchor date from `YYYY-MM-DD` or ISO datetime text."""
    if not value:
        return local_now().date()

    normalized = value.strip()
    try:
        if "T" in normalized:
            return local_date(parse_iso_datetime(normalized))
        return datetime.strptime(normalized, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Invalid date format, use YYYY-MM-DD or ISO 8601")


def get_calendar_range(view, anchor_date, week_start_day="monday"):
    """Return the inclusive date range covered by a week or month view."""
    if view == "week":
        range_start = get_week_start_date(anchor_date, week_start_day)
        range_end = range_start + timedelta(days=6)
        return range_start, range_end

    month_start = anchor_date.replace(day=1)
    if anchor_date.month == 12:
        next_month = anchor_date.replace(
            year=anchor_date.year + 1,
            month=1,
            day=1,
        )
    else:
        next_month = anchor_date.replace(month=anchor_date.month + 1, day=1)
    month_end = next_month - timedelta(days=1)

    range_start = get_week_start_date(month_start, week_start_day)
    range_end = get_week_start_date(month_end, week_start_day) + timedelta(days=6)
    return range_start, range_end


def task_calendar_dates(task, range_start, range_end):
    """Expand one task into the calendar dates it should appear on."""
    start_value = local_date(task.start_at) if task.start_at else None
    due_value = local_date(task.due_date) if task.due_date else None

    if start_value and due_value:
        event_start = min(start_value, due_value)
        event_end = max(start_value, due_value)
    else:
        event_start = start_value or due_value
        event_end = event_start

    if event_start is None or event_end is None:
        return []

    clipped_start = max(event_start, range_start)
    clipped_end = min(event_end, range_end)
    if clipped_start > clipped_end:
        return []

    current = clipped_start
    dates = []
    while current <= clipped_end:
        dates.append(current)
        current += timedelta(days=1)
    return dates


def build_calendar_task_payload(task):
    """Return task data enriched for calendar rendering."""
    payload = task.to_dict()
    payload["calendar_date"] = (
        local_date(task.start_at or task.due_date).isoformat()
        if (task.start_at or task.due_date)
        else None
    )
    payload["has_schedule"] = bool(task.start_at or task.due_date)
    payload["schedule_span"] = (
        "range"
        if (
            task.start_at
            and task.due_date
            and local_date(task.start_at) != local_date(task.due_date)
        )
        else "single_day"
    )
    return payload


def build_task_calendar_view(user_id, filters, parse_iso_datetime):
    """Build a week or month oriented task calendar payload."""
    view = filters.get("view", "week").strip().lower()
    if view not in VALID_CALENDAR_VIEWS:
        raise ValueError("view must be one of: week, month")

    anchor_date = parse_calendar_date(filters.get("date"), parse_iso_datetime)
    include_unscheduled = filters.get(
        "include_unscheduled", "true"
    ).strip().lower()
    if include_unscheduled not in ("true", "false"):
        raise ValueError("include_unscheduled must be true or false")

    week_start_day = get_user_week_start_day(user_id)
    range_start, range_end = get_calendar_range(view, anchor_date, week_start_day)
    search_filters = {
        "list_id": filters.get("list_id"),
        "status": filters.get("status"),
        "priority": filters.get("priority"),
        "tag": filters.get("tag"),
    }
    if search_filters["priority"]:
        search_filters["priority"] = normalize_priority(
            search_filters["priority"]
        )

    query = build_task_search_query(user_id, search_filters)
    tasks = query.order_by(
        Task.is_pinned.desc(),
        Task.start_at.asc(),
        Task.due_date.asc(),
        Task.sort_order.asc(),
        Task.created_at.asc(),
    ).all()

    day_map = {}
    current_day = range_start
    while current_day <= range_end:
        day_map[current_day.isoformat()] = []
        current_day += timedelta(days=1)

    unscheduled_tasks = []
    scheduled_task_count = 0

    for task in tasks:
        calendar_dates = task_calendar_dates(task, range_start, range_end)
        if not calendar_dates:
            if (
                include_unscheduled == "true"
                and not (task.start_at or task.due_date)
            ):
                unscheduled_tasks.append(task.to_dict())
            continue

        scheduled_task_count += 1
        payload = build_calendar_task_payload(task)
        for calendar_date in calendar_dates:
            day_map[calendar_date.isoformat()].append(payload)

    days = []
    for day_key in sorted(day_map.keys()):
        days.append(
            {
                "date": day_key,
                "weekday": datetime.strptime(
                    day_key, "%Y-%m-%d"
                ).date().weekday(),
                "tasks": day_map[day_key],
            }
        )

    return {
        "view": view,
        "anchor_date": anchor_date.isoformat(),
        "week_start_day": week_start_day,
        "range_start": serialize_local_datetime(datetime.combine(range_start, time.min)),
        "range_end": serialize_local_datetime(
            datetime.combine(range_end, time.max.replace(microsecond=0))
        ),
        "days": days,
        "unscheduled_tasks": unscheduled_tasks,
        "summary": {
            "scheduled_task_count": scheduled_task_count,
            "unscheduled_task_count": len(unscheduled_tasks),
            "day_count": len(days),
        },
    }
