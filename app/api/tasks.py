from datetime import date, datetime, time, timedelta

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.common.auth import jwt_required
from app.common.nlp import parse_natural_language_task
from app.common.time import parse_iso_datetime
from app.extensions import db
from app.models import Task, TaskList
from app.services.notifications import SUPPORTED_NOTIFY_PROVIDERS
from app.services.tasks import ensure_user_tags, next_sort_order

tasks_bp = Blueprint("tasks", __name__)

VALID_STATUSES = ("pending", "completed")
VALID_PRIORITIES = ("low", "medium", "high")
VALID_TIME_FIELDS = ("start_at", "due_date", "reminder_at", "created_at",
                     "updated_at")
VALID_CALENDAR_VIEWS = ("week", "month")


def get_list_or_404(list_id):
    """Load a list scoped to the current user.

    The helper returns a tuple so route handlers can reuse one lookup path
    without duplicating response creation logic.
    """
    task_list = TaskList.query.filter_by(id=list_id,
                                         user_id=g.current_user.id).first()
    if task_list is None:
        return None, (jsonify({"message": "List not found"}), 404)
    return task_list, None


def get_task_or_404(task_id):
    """Load a task scoped to the current user."""
    task = Task.query.filter_by(id=task_id, user_id=g.current_user.id).first()
    if task is None:
        return None, (jsonify({"message": "Task not found"}), 404)
    return task, None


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
                "notify_channels must be an array of provider names")
        cleaned = channel.strip().lower()
        if cleaned not in SUPPORTED_NOTIFY_PROVIDERS:
            raise ValueError("Unsupported notify channel: " + cleaned)
        if cleaned not in seen:
            normalized.append(cleaned)
            seen.add(cleaned)
    return normalized


def resequence_list(list_id):
    """Normalize in-list ordering after move, pin or delete operations."""
    tasks = (Task.query.filter_by(user_id=g.current_user.id,
                                  list_id=list_id).order_by(
                                      Task.is_pinned.desc(),
                                      Task.sort_order.asc(),
                                      Task.id.asc()).all())
    for index, item in enumerate(tasks):
        item.sort_order = index


def move_task_within_list(task, target_list_id, target_sort_order):
    """Move a task while preserving list-local ordering."""
    tasks = (Task.query.filter_by(user_id=g.current_user.id,
                                  list_id=target_list_id).order_by(
                                      Task.is_pinned.desc(),
                                      Task.sort_order.asc(),
                                      Task.id.asc()).all())

    tasks = [item for item in tasks if item.id != task.id]
    if target_sort_order > len(tasks):
        target_sort_order = len(tasks)

    task.list_id = target_list_id
    tasks.insert(target_sort_order, task)

    for index, item in enumerate(tasks):
        item.sort_order = index


def parse_calendar_date(value):
    """Parse a calendar anchor date from `YYYY-MM-DD` or ISO datetime text."""
    if not value:
        return datetime.utcnow().date()

    normalized = value.strip()
    try:
        if "T" in normalized:
            return parse_iso_datetime(normalized).date()
        return datetime.strptime(normalized, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Invalid date format, use YYYY-MM-DD or ISO 8601")


def get_calendar_range(view, anchor_date):
    """Return the inclusive date range covered by a week or month view."""
    if view == "week":
        range_start = anchor_date - timedelta(days=anchor_date.weekday())
        range_end = range_start + timedelta(days=6)
        return range_start, range_end

    month_start = anchor_date.replace(day=1)
    if anchor_date.month == 12:
        next_month = anchor_date.replace(year=anchor_date.year + 1,
                                         month=1,
                                         day=1)
    else:
        next_month = anchor_date.replace(month=anchor_date.month + 1, day=1)
    month_end = next_month - timedelta(days=1)

    range_start = month_start - timedelta(days=month_start.weekday())
    range_end = month_end + timedelta(days=(6 - month_end.weekday()))
    return range_start, range_end


def task_calendar_dates(task, range_start, range_end):
    """Expand one task into the calendar dates it should appear on."""
    start_value = task.start_at.date() if task.start_at else None
    due_value = task.due_date.date() if task.due_date else None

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
        (task.start_at or task.due_date).date().isoformat()
        if (task.start_at or task.due_date) else None
    )
    payload["has_schedule"] = bool(task.start_at or task.due_date)
    payload["schedule_span"] = (
        "range"
        if (
            task.start_at and task.due_date
            and task.start_at.date() != task.due_date.date()
        )
        else "single_day"
    )
    return payload


def apply_task_payload(task, payload, partial=True):
    # Reuse one validation path for create, update and natural-language flows.
    """Validate and apply a task payload to a Task model instance.

    The function centralizes all task mutation rules so REST create/update
    endpoints and webhook-driven flows can share the same business constraints.
    Returning an error string keeps route handlers simple and consistent with
    the existing API error style.
    """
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
        return "Status must be one of: pending, completed"

    if "priority" in payload and payload["priority"] not in VALID_PRIORITIES:
        return "Priority must be one of: low, medium, high"

    if "sort_order" in payload:
        try:
            sort_order = int(payload["sort_order"])
        except (TypeError, ValueError):
            return "sort_order must be an integer"
        if sort_order < 0:
            return "sort_order must be greater than or equal to 0"
    else:
        sort_order = None

    if "is_pinned" in payload and not isinstance(payload["is_pinned"], bool):
        return "is_pinned must be a boolean"

    if "notify_enabled" in payload and not isinstance(
            payload["notify_enabled"], bool):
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

    if "list_id" in payload:
        task_list = TaskList.query.filter_by(
            id=payload["list_id"], user_id=g.current_user.id).first()
        if task_list is None:
            return "List not found"
        task.list_id = task_list.id

    if "title" in payload:
        task.title = payload["title"]
    if "description" in payload:
        task.description = payload["description"]
    if "priority" in payload:
        task.priority = payload["priority"]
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
        else:
            try:
                task.due_date = parse_iso_datetime(payload["due_date"])
            except ValueError:
                return "Invalid due_date format, use ISO 8601"
    if "reminder_at" in payload:
        if payload["reminder_at"] in (None, ""):
            task.reminder_at = None
        else:
            try:
                task.reminder_at = parse_iso_datetime(payload["reminder_at"])
            except ValueError:
                return "Invalid reminder_at format, use ISO 8601"
    if "status" in payload:
        task.status = payload["status"]
        task.completed_at = datetime.utcnow(
        ) if task.status == "completed" else None
    if "is_pinned" in payload:
        task.is_pinned = payload["is_pinned"]
    if "notify_enabled" in payload:
        task.notify_enabled = payload["notify_enabled"]
    if notify_offset_minutes is not None:
        task.notify_offset_minutes = notify_offset_minutes
    if sort_order is not None:
        task.sort_order = sort_order
    elif not partial and task.list_id is not None and not task.sort_order:
        task.sort_order = next_sort_order(g.current_user.id, task.list_id)
    if tags is not None:
        task.set_tags(tags)
        ensure_user_tags(g.current_user.id, tags)
    if notify_channels is not None:
        task.set_notify_channels(notify_channels)

    if ("start_at" in payload or "due_date" in payload
            or "reminder_at" in payload or "notify_enabled" in payload
            or "notify_offset_minutes" in payload
            or "notify_channels" in payload or "status" in payload):
        task.notified_at = None

    if task.notify_enabled and not task.notify_channels:
        return "notify_channels is required when notify_enabled is true"

    if task.notify_enabled and not (task.reminder_at or task.start_at
                                    or task.due_date):
        return (
            "start_at, due_date or reminder_at is required "
            "when notify_enabled is true"
        )

    return None


@tasks_bp.route("/lists", methods=["GET"])
@jwt_required
def list_lists():
    task_lists = (TaskList.query.filter_by(user_id=g.current_user.id).order_by(
        TaskList.created_at.desc()).all())
    return jsonify(
        [task_list.to_dict(include_counts=True) for task_list in task_lists])


@tasks_bp.route("/lists", methods=["POST"])
@jwt_required
def create_list():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    if not name:
        return jsonify({"message": "List name is required"}), 400

    task_list = TaskList(
        name=name,
        description=payload.get("description"),
        user_id=g.current_user.id,
    )
    db.session.add(task_list)
    db.session.commit()
    return jsonify(task_list.to_dict(include_counts=True)), 201


@tasks_bp.route("/lists/<int:list_id>", methods=["GET"])
@jwt_required
def get_list(list_id):
    task_list, error = get_list_or_404(list_id)
    if error:
        return error
    return jsonify(task_list.to_dict(include_counts=True))


@tasks_bp.route("/lists/<int:list_id>", methods=["PATCH"])
@jwt_required
def update_list(list_id):
    task_list, error = get_list_or_404(list_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    if "name" in payload and not payload.get("name"):
        return jsonify({"message": "List name cannot be empty"}), 400

    if "name" in payload:
        task_list.name = payload["name"]
    if "description" in payload:
        task_list.description = payload["description"]

    db.session.commit()
    return jsonify(task_list.to_dict(include_counts=True))


@tasks_bp.route("/lists/<int:list_id>", methods=["DELETE"])
@jwt_required
def delete_list(list_id):
    task_list, error = get_list_or_404(list_id)
    if error:
        return error

    db.session.delete(task_list)
    db.session.commit()
    return jsonify({"message": "List deleted successfully"})


@tasks_bp.route("/tasks", methods=["GET"])
@jwt_required
def list_tasks():
    """Return the current user's tasks with a unified search surface."""
    query = Task.query.filter_by(user_id=g.current_user.id)

    list_id = request.args.get("list_id", type=int)
    status = request.args.get("status")
    priority = request.args.get("priority")
    keyword = request.args.get("q")
    tag = request.args.get("tag")
    pinned = request.args.get("pinned")
    due_before = request.args.get("due_before")
    due_after = request.args.get("due_after")
    reminder_before = request.args.get("reminder_before")
    notify_enabled = request.args.get("notify_enabled")
    notify_channel = request.args.get("notify_channel")
    time_field = request.args.get("time_field")
    time_from = request.args.get("time_from")
    time_to = request.args.get("time_to")

    if list_id is not None:
        query = query.filter_by(list_id=list_id)
    if status:
        query = query.filter_by(status=status)
    if priority:
        if priority not in VALID_PRIORITIES:
            return jsonify(
                {"message": "priority must be one of: low, medium, high"}), 400
        query = query.filter_by(priority=priority)
    if keyword:
        like_pattern = "%" + keyword.strip() + "%"
        query = query.filter(
            or_(
                Task.title.ilike(like_pattern),
                Task.description.ilike(like_pattern),
                Task.tags_raw.ilike(like_pattern),
            ))
    if tag:
        query = query.filter(
            Task.tags_raw.ilike('%"' + tag.strip().lower() + '"%'))
    if pinned is not None:
        normalized_pinned = pinned.strip().lower()
        if normalized_pinned not in ("true", "false"):
            return jsonify({"message": "pinned must be true or false"}), 400
        query = query.filter_by(is_pinned=(normalized_pinned == "true"))
    if due_before:
        try:
            query = query.filter(
                Task.due_date <= parse_iso_datetime(due_before))
        except ValueError:
            return jsonify({"message": "Invalid due_before format"}), 400
    if due_after:
        try:
            query = query.filter(
                Task.due_date >= parse_iso_datetime(due_after))
        except ValueError:
            return jsonify({"message": "Invalid due_after format"}), 400
    if reminder_before:
        try:
            query = query.filter(
                Task.reminder_at <= parse_iso_datetime(reminder_before))
        except ValueError:
            return jsonify({"message": "Invalid reminder_before format"}), 400
    if notify_enabled is not None:
        normalized_notify_enabled = notify_enabled.strip().lower()
        if normalized_notify_enabled not in ("true", "false"):
            return jsonify({"message":
                            "notify_enabled must be true or false"}), 400
        query = query.filter_by(
            notify_enabled=(normalized_notify_enabled == "true"))
    if notify_channel:
        query = query.filter(
            Task.notify_channels_raw.ilike('%"' +
                                           notify_channel.strip().lower() +
                                           '"%'))
    if time_field:
        if time_field not in VALID_TIME_FIELDS:
            return (
                jsonify({
                    "message":
                    "time_field must be one of: " +
                    ", ".join(VALID_TIME_FIELDS)
                }),
                400,
            )
        target_column = getattr(Task, time_field)
        if time_from:
            try:
                query = query.filter(
                    target_column >= parse_iso_datetime(time_from))
            except ValueError:
                return jsonify({"message": "Invalid time_from format"}), 400
        if time_to:
            try:
                query = query.filter(
                    target_column <= parse_iso_datetime(time_to))
            except ValueError:
                return jsonify({"message": "Invalid time_to format"}), 400

    tasks = query.order_by(
        Task.is_pinned.desc(),
        Task.sort_order.asc(),
        Task.due_date.is_(None),
        Task.due_date.asc(),
        Task.created_at.desc(),
    ).all()
    return jsonify([task.to_dict() for task in tasks])


@tasks_bp.route("/tasks/calendar", methods=["GET"])
@jwt_required
def get_calendar_view():
    """Return a week or month oriented task calendar view."""
    view = request.args.get("view", "week").strip().lower()
    if view not in VALID_CALENDAR_VIEWS:
        return jsonify({"message": "view must be one of: week, month"}), 400

    try:
        anchor_date = parse_calendar_date(request.args.get("date"))
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    include_unscheduled = request.args.get(
        "include_unscheduled", "true"
    ).strip().lower()
    if include_unscheduled not in ("true", "false"):
        return jsonify(
            {"message": "include_unscheduled must be true or false"}
        ), 400

    range_start, range_end = get_calendar_range(view, anchor_date)
    query = Task.query.filter_by(user_id=g.current_user.id)

    list_id = request.args.get("list_id", type=int)
    status = request.args.get("status")
    priority = request.args.get("priority")
    tag = request.args.get("tag")

    if list_id is not None:
        query = query.filter_by(list_id=list_id)
    if status:
        query = query.filter_by(status=status)
    if priority:
        if priority not in VALID_PRIORITIES:
            return jsonify(
                {"message": "priority must be one of: low, medium, high"}
            ), 400
        query = query.filter_by(priority=priority)
    if tag:
        query = query.filter(
            Task.tags_raw.ilike('%"' + tag.strip().lower() + '"%')
        )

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

    return jsonify(
        {
            "view": view,
            "anchor_date": anchor_date.isoformat(),
            "range_start": datetime.combine(
                range_start, time.min
            ).isoformat() + "Z",
            "range_end": datetime.combine(
                range_end, time.max.replace(microsecond=0)
            ).isoformat() + "Z",
            "days": days,
            "unscheduled_tasks": unscheduled_tasks,
            "summary": {
                "scheduled_task_count": scheduled_task_count,
                "unscheduled_task_count": len(unscheduled_tasks),
                "day_count": len(days),
            },
        }
    )


@tasks_bp.route("/tasks", methods=["POST"])
@jwt_required
def create_task():
    """Create a task from a JSON payload."""
    payload = request.get_json(silent=True) or {}
    task = Task(user_id=g.current_user.id)

    error = apply_task_payload(task, payload, partial=False)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@tasks_bp.route("/tasks/natural-language", methods=["POST"])
@jwt_required
def create_task_from_natural_language():
    """Create a task by parsing a Chinese natural-language sentence."""
    payload = request.get_json(silent=True) or {}
    text = payload.get("text")
    list_id = payload.get("list_id")
    if not text:
        return jsonify({"message": "text is required"}), 400
    if not list_id:
        return jsonify({"message": "list_id is required"}), 400

    try:
        parsed = parse_natural_language_task(text)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    task_payload = {
        "title": parsed["title"],
        "list_id": list_id,
        "start_at": parsed["scheduled_at"].isoformat(),
        "due_date": parsed["scheduled_at"].isoformat(),
    }

    optional_fields = (
        "description",
        "priority",
        "status",
        "reminder_at",
        "is_pinned",
        "sort_order",
        "tags",
        "notify_enabled",
        "notify_offset_minutes",
        "notify_channels",
    )
    for field in optional_fields:
        if field in payload:
            task_payload[field] = payload[field]

    task = Task(user_id=g.current_user.id)
    error = apply_task_payload(task, task_payload, partial=False)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    db.session.commit()
    return jsonify({"task": task.to_dict(), "parsed": parsed}), 201


@tasks_bp.route("/tasks/<int:task_id>", methods=["GET"])
@jwt_required
def get_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>", methods=["PATCH"])
@jwt_required
def update_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    original_list_id = task.list_id
    payload = request.get_json(silent=True) or {}
    error = apply_task_payload(task, payload, partial=True)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code

    if (
        "list_id" in payload
        and original_list_id != task.list_id
        and "sort_order" not in payload
    ):
        task.sort_order = next_sort_order(task.list_id)
        resequence_list(original_list_id)

    if "sort_order" in payload or "is_pinned" in payload:
        resequence_list(task.list_id)

    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
@jwt_required
def delete_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    db.session.delete(task)
    db.session.commit()
    return jsonify({"message": "Task deleted successfully"})


@tasks_bp.route("/tasks/<int:task_id>/complete", methods=["POST"])
@jwt_required
def complete_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    task.status = "completed"
    task.completed_at = datetime.utcnow()
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>/reopen", methods=["POST"])
@jwt_required
def reopen_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    task.status = "pending"
    task.completed_at = None
    task.notified_at = None
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>/postpone", methods=["POST"])
@jwt_required
def postpone_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    due_date = payload.get("due_date")
    if not due_date:
        return jsonify({"message": "due_date is required"}), 400

    try:
        task.due_date = parse_iso_datetime(due_date)
    except ValueError:
        return jsonify({"message":
                        "Invalid due_date format, use ISO 8601"}), 400

    task.notified_at = None
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>/move", methods=["POST"])
@jwt_required
def move_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    target_list_id = payload.get("list_id", task.list_id)
    target_sort_order = payload.get("sort_order")

    if target_sort_order is None:
        return jsonify({"message": "sort_order is required"}), 400

    try:
        target_sort_order = int(target_sort_order)
    except (TypeError, ValueError):
        return jsonify({"message": "sort_order must be an integer"}), 400

    if target_sort_order < 0:
        return jsonify(
            {"message": "sort_order must be greater than or equal to 0"}), 400

    task_list = TaskList.query.filter_by(id=target_list_id,
                                         user_id=g.current_user.id).first()
    if task_list is None:
        return jsonify({"message": "List not found"}), 404

    original_list_id = task.list_id
    move_task_within_list(task, task_list.id, target_sort_order)
    if original_list_id != task.list_id:
        resequence_list(original_list_id)

    db.session.commit()
    return jsonify(task.to_dict())
