from flask import Blueprint, g, jsonify, request
from dateutil import parser as dateutil_parser
from datetime import datetime, timedelta
from sqlalchemy import and_, or_

from app.common.auth import jwt_required
from app.common.nlp import parse_natural_language_task
from app.common.time import local_now_naive, parse_iso_datetime, utc_now
from app.extensions import db
from app.models import Task, TaskSource
from app.services.daily_capacity import (
    build_daily_capacity_display_payload,
    build_daily_capacity_payload,
    parse_capacity_date,
)
from app.services.daily_rituals import (
    build_daily_ritual_payload,
    complete_drift_card,
    save_daily_ritual,
)
from app.services.llm import (
    get_llm_config_for_user,
    parse_natural_language_task_with_llm,
)
from app.services.tasks import (
    build_task_search_query,
    build_task_calendar_view,
    build_today_overview_payload,
    apply_task_payload,
    complete_task as complete_task_instance,
    derive_task_status,
    extract_inline_tags,
    get_user_list,
    get_user_task,
    merge_tag_lists,
    move_task_within_list,
    next_sort_order,
    refresh_user_task_statuses,
    resequence_list,
    resolve_schedule_triplet,
    sync_task_schedule_fields,
)
from app.services.task_sources.sync import sync_task_to_remote

tasks_bp = Blueprint("tasks", __name__)


def _parse_bool_query_arg(name, default=False):
    raw = request.args.get(name)
    if raw is None:
        return default
    normalized = str(raw).strip().lower()
    if normalized in ("true", "1", "yes", "on"):
        return True
    if normalized in ("false", "0", "no", "off"):
        return False
    raise ValueError(f"{name} must be true or false")


def _parse_list_ids_query_arg():
    raw = request.args.get("list_ids")
    if raw in (None, ""):
        return None
    values = []
    for item in str(raw).split(","):
        cleaned = item.strip()
        if not cleaned:
            continue
        try:
            values.append(int(cleaned))
        except ValueError:
            raise ValueError("list_ids must be a comma-separated list of integers")
    return values or None


def _build_recent_cutoff(days):
    if days is None:
        return None
    return utc_now() - timedelta(days=days)


def _build_recent_activity_filter(cutoff):
    return or_(
        Task.completed_at >= cutoff,
        Task.updated_at >= cutoff,
        Task.created_at >= cutoff,
        Task.start_at >= cutoff,
        Task.due_date >= cutoff,
        Task.reminder_at >= cutoff,
    )


def _build_not_recent_activity_filter(cutoff):
    return and_(
        or_(Task.completed_at.is_(None), Task.completed_at < cutoff),
        or_(Task.updated_at.is_(None), Task.updated_at < cutoff),
        or_(Task.created_at.is_(None), Task.created_at < cutoff),
        or_(Task.start_at.is_(None), Task.start_at < cutoff),
        or_(Task.due_date.is_(None), Task.due_date < cutoff),
        or_(Task.reminder_at.is_(None), Task.reminder_at < cutoff),
    )


def _build_task_stats(user_id):
    pending_count = Task.query.filter(
        Task.user_id == user_id,
        Task.status != "completed",
    ).count()
    completed_count = Task.query.filter_by(
        user_id=user_id,
        status="completed",
    ).count()
    scheduled_pending_count = Task.query.filter(
        Task.user_id == user_id,
        Task.status != "completed",
        or_(Task.start_at.isnot(None), Task.due_date.isnot(None)),
    ).count()
    return {
        "pending_count": pending_count,
        "active_count": pending_count,
        "completed_count": completed_count,
        "scheduled_pending_count": scheduled_pending_count,
    }


def _parse_local_datetime_text(value):
    if value in (None, ""):
        return None
    try:
        parsed = dateutil_parser.isoparse(str(value).strip())
    except (TypeError, ValueError):
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
            try:
                parsed = datetime.strptime(str(value).strip(), fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError("Invalid datetime format")
    return parsed.replace(tzinfo=None)


def _resolve_natural_language_parse_now(payload):
    return local_now_naive()


def _parse_natural_language_task_with_compatible_now(text, parse_now):
    if parse_now is None:
        return parse_natural_language_task(text)
    try:
        return parse_natural_language_task(text, now=parse_now)
    except TypeError as exc:
        if "unexpected keyword argument 'now'" not in str(exc):
            raise
        return parse_natural_language_task(text)


def _merge_deterministic_schedule_fallback(task_payload, parsed, text, parse_now):
    if task_payload.get("start_at") or task_payload.get("due_date"):
        return task_payload, parsed

    try:
        deterministic_parsed = _parse_natural_language_task_with_compatible_now(
            text,
            parse_now,
        )
    except ValueError:
        return task_payload, parsed

    if deterministic_parsed.get("scheduled_at"):
        scheduled_at = deterministic_parsed["scheduled_at"].isoformat()
        task_payload["start_at"] = scheduled_at
        task_payload["due_date"] = scheduled_at

    if (
        task_payload.get("estimated_duration_minutes") in (None, "")
        and deterministic_parsed.get("estimated_duration_minutes")
    ):
        task_payload["estimated_duration_minutes"] = deterministic_parsed[
            "estimated_duration_minutes"
        ]

    if isinstance(parsed, dict):
        if parsed.get("start_at") in (None, "") and deterministic_parsed.get("scheduled_at"):
            parsed["start_at"] = deterministic_parsed["scheduled_at"].isoformat()
        if (
            parsed.get("estimated_duration_minutes") in (None, "")
            and deterministic_parsed.get("estimated_duration_minutes")
        ):
            parsed["estimated_duration_minutes"] = deterministic_parsed[
                "estimated_duration_minutes"
            ]
        if not parsed.get("tags") and deterministic_parsed.get("tags"):
            parsed["tags"] = deterministic_parsed["tags"]
    return task_payload, parsed


def apply_task_source_payload(task, payload, fallback_user_id=None):
    source = payload.get("source")
    if source is None:
        if task.source_kind is None:
            task.source_kind = "manual"
            task.source_provider = "timeassistant"
            task.source_label = "TimeAssistant"
            task.created_via = "manual"
        return None

    if not isinstance(source, dict):
        return "source must be an object"

    provider = str(source.get("provider") or "").strip()
    label = str(source.get("label") or "").strip()
    if not provider:
        return "source.provider is required"
    if not label:
        return "source.label is required"

    task.source_kind = str(source.get("kind") or "api").strip() or "api"
    task.source_provider = provider
    task.source_label = label
    task.source_external_id = (
        str(source.get("external_id")).strip()
        if source.get("external_id") not in (None, "")
        else None
    )
    task.source_sync_mode = (
        str(source.get("sync_mode")).strip()
        if source.get("sync_mode") not in (None, "")
        else "import_only"
    )
    task.created_via = str(source.get("created_via") or "api").strip() or "api"

    task_source_id = source.get("task_source_id")
    if task_source_id not in (None, ""):
        task_source = TaskSource.query.filter_by(
            id=task_source_id,
            user_id=fallback_user_id or task.user_id,
        ).first()
        if task_source is None:
            return "Task source not found"
        task.source_task_source_id = task_source.id
        task.source_kind = task_source.source_type
        task.source_provider = task_source.provider
        task.source_label = task_source.name
        task.source_sync_mode = task_source.sync_mode

    return None


def get_task_or_404(task_id):
    """Load a task scoped to the current user."""
    task = get_user_task(g.current_user.id, task_id)
    if task is None:
        return None, (jsonify({"message": "Task not found"}), 404)
    return task, None


def _build_task_payload_from_natural_language(user, payload, require_list_id=True):
    text = payload.get("text")
    list_id = payload.get("list_id")
    manual_schedule_fields = (
        "start_at",
        "due_date",
        "estimated_duration_minutes",
    )
    has_manual_schedule_override = any(
        payload.get(field) not in (None, "")
        for field in manual_schedule_fields
    )
    if not text:
        raise ValueError("text is required")
    llm_config = get_llm_config_for_user(user.id)
    use_llm_parser = (
        llm_config is not None
        and llm_config.enabled
        and not has_manual_schedule_override
    )

    if require_list_id and not list_id and not use_llm_parser:
        raise ValueError("list_id is required")

    parse_now = _resolve_natural_language_parse_now(payload)
    parsed = None
    if use_llm_parser:
        llm_result = parse_natural_language_task_with_llm(
            user,
            text,
            fallback_list_id=list_id,
        )
        task_payload = llm_result["task_payload"]
        parsed = llm_result["raw_response"]
        task_payload, parsed = _merge_deterministic_schedule_fallback(
            task_payload,
            parsed,
            text,
            parse_now,
        )
    else:
        try:
            parsed = _parse_natural_language_task_with_compatible_now(
                text,
                parse_now,
            )
        except ValueError as exc:
            if not has_manual_schedule_override:
                raise exc
            parsed = {
                "title": text,
                "source_text": text,
            }

        task_payload = {
            "title": parsed["title"],
        }
        if list_id not in (None, ""):
            task_payload["list_id"] = list_id
        if parsed.get("scheduled_at"):
            task_payload["start_at"] = parsed["scheduled_at"].isoformat()
            task_payload["due_date"] = parsed["scheduled_at"].isoformat()
        if parsed.get("estimated_duration_minutes"):
            task_payload["estimated_duration_minutes"] = parsed[
                "estimated_duration_minutes"
            ]

    optional_fields = (
        "description",
        "priority",
        "estimated_duration_minutes",
        "start_at",
        "due_date",
        "status",
        "reminder_at",
        "is_pinned",
        "auto_complete_on_overdue",
        "sort_order",
        "tags",
        "notify_enabled",
        "notify_offset_minutes",
        "notify_channels",
        "recurrence_rule",
        "recurrence_interval",
        "recurrence_days",
        "recurrence_end_at",
        "weekly_goal_id",
    )
    for field in optional_fields:
        if field in payload:
            task_payload[field] = payload[field]

    parsed_tags = parsed.get("tags", []) if isinstance(parsed, dict) else []
    task_payload["title"], inline_tags = extract_inline_tags(task_payload["title"])
    merged_tags = merge_tag_lists(parsed_tags, inline_tags, task_payload.get("tags"))
    if merged_tags:
        task_payload["tags"] = merged_tags

    normalized_start_at = (
        _parse_local_datetime_text(task_payload["start_at"])
        if task_payload.get("start_at")
        else None
    )
    normalized_due_date = (
        _parse_local_datetime_text(task_payload["due_date"])
        if task_payload.get("due_date")
        else None
    )
    if (
        normalized_start_at is not None
        and normalized_due_date is not None
        and normalized_start_at == normalized_due_date
        and task_payload.get("estimated_duration_minutes") not in (None, "")
    ):
        normalized_due_date = None

    resolved_start_at, resolved_due_date, resolved_duration = resolve_schedule_triplet(
        start_at=normalized_start_at,
        due_date=normalized_due_date,
        estimated_duration_minutes=task_payload.get("estimated_duration_minutes"),
    )
    if resolved_start_at is not None:
        task_payload["start_at"] = resolved_start_at.isoformat()
        if isinstance(parsed, dict) and parsed.get("start_at") in (None, ""):
            parsed["start_at"] = resolved_start_at.isoformat()
    if resolved_due_date is not None:
        task_payload["due_date"] = resolved_due_date.isoformat()
        if isinstance(parsed, dict) and parsed.get("due_date") in (None, ""):
            parsed["due_date"] = resolved_due_date.isoformat()
    if resolved_duration is not None:
        task_payload["estimated_duration_minutes"] = resolved_duration
        if (
            isinstance(parsed, dict)
            and parsed.get("estimated_duration_minutes") in (None, "")
        ):
            parsed["estimated_duration_minutes"] = resolved_duration

    return task_payload, parsed


@tasks_bp.route("/tasks", methods=["GET"])
@jwt_required
def list_tasks():
    """Return the current user's tasks with a unified search surface."""
    refresh_user_task_statuses(g.current_user.id)
    try:
        paginate = _parse_bool_query_arg("paginate", default=False)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    page = request.args.get("page", 1, type=int)
    page_size = request.args.get("page_size", 100, type=int)
    recent_days = request.args.get("recent_days", type=int)
    exclude_recent_days = request.args.get("exclude_recent_days", type=int)
    if page < 1:
        return jsonify({"message": "page must be greater than or equal to 1"}), 400
    if page_size < 1 or page_size > 500:
        return jsonify({"message": "page_size must be between 1 and 500"}), 400
    if recent_days is not None and recent_days < 0:
        return jsonify({"message": "recent_days must be greater than or equal to 0"}), 400
    if exclude_recent_days is not None and exclude_recent_days < 0:
        return jsonify({"message": "exclude_recent_days must be greater than or equal to 0"}), 400
    if recent_days is not None and exclude_recent_days is not None:
        return jsonify({"message": "recent_days and exclude_recent_days cannot be used together"}), 400

    try:
        query = build_task_search_query(
            g.current_user.id,
            {
                "list_id": request.args.get("list_id", type=int),
                "list_ids": _parse_list_ids_query_arg(),
                "status": request.args.get("status"),
                "priority": request.args.get("priority"),
                "q": request.args.get("q"),
                "tag": request.args.get("tag"),
                "pinned": request.args.get("pinned"),
                "due_before": request.args.get("due_before"),
                "due_after": request.args.get("due_after"),
                "reminder_before": request.args.get("reminder_before"),
                "notify_enabled": request.args.get("notify_enabled"),
                "notify_channel": request.args.get("notify_channel"),
                "time_field": request.args.get("time_field"),
                "time_from": request.args.get("time_from"),
                "time_to": request.args.get("time_to"),
            },
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    if recent_days is not None:
        query = query.filter(_build_recent_activity_filter(_build_recent_cutoff(recent_days)))
    if exclude_recent_days is not None:
        query = query.filter(_build_not_recent_activity_filter(_build_recent_cutoff(exclude_recent_days)))

    ordered_query = query.order_by(
        Task.is_pinned.desc(),
        Task.sort_order.asc(),
        Task.due_date.is_(None),
        Task.due_date.asc(),
        Task.created_at.desc(),
    )
    if not paginate:
        tasks = ordered_query.all()
        return jsonify([task.to_dict() for task in tasks])

    total = ordered_query.count()
    items = ordered_query.offset((page - 1) * page_size).limit(page_size).all()
    return jsonify({
        "items": [task.to_dict() for task in items],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": (page * page_size) < total,
        },
        "stats": _build_task_stats(g.current_user.id),
    })


@tasks_bp.route("/tasks/calendar", methods=["GET"])
@jwt_required
def get_calendar_view():
    """Return a week or month oriented task calendar view."""
    refresh_user_task_statuses(g.current_user.id)
    try:
        payload = build_task_calendar_view(
            g.current_user.id,
            {
                "view": request.args.get("view", "week"),
                "date": request.args.get("date"),
                "include_unscheduled": request.args.get(
                    "include_unscheduled",
                    "true",
                ),
                "list_id": request.args.get("list_id", type=int),
                "status": request.args.get("status"),
                "priority": request.args.get("priority"),
                "tag": request.args.get("tag"),
            },
            parse_iso_datetime,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(payload)


@tasks_bp.route("/tasks/daily-capacity", methods=["GET"])
@jwt_required
def get_daily_capacity():
    try:
        target_date = parse_capacity_date(request.args.get("date"))
    except ValueError:
        return jsonify({"message": "Invalid date format"}), 400
    return jsonify(build_daily_capacity_display_payload(g.current_user.id, target_date))


@tasks_bp.route("/tasks/today", methods=["GET"])
@jwt_required
def get_today_overview():
    refresh_user_task_statuses(g.current_user.id)
    try:
        target_date = parse_capacity_date(request.args.get("date"))
    except ValueError:
        return jsonify({"message": "Invalid date format"}), 400
    return jsonify(build_today_overview_payload(g.current_user.id, target_date))


@tasks_bp.route("/tasks/daily-ritual", methods=["GET"])
@jwt_required
def get_daily_ritual():
    try:
        target_date = parse_capacity_date(request.args.get("date"))
        mode = request.args.get("mode") or "morning"
    except ValueError:
        return jsonify({"message": "Invalid date format"}), 400
    try:
        return jsonify(build_daily_ritual_payload(g.current_user.id, target_date, mode=mode))
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400


@tasks_bp.route("/tasks/daily-ritual", methods=["PUT"])
@jwt_required
def save_daily_ritual_route():
    payload = request.get_json(silent=True) or {}
    try:
        target_date = parse_capacity_date(payload.get("date") or request.args.get("date"))
        result = save_daily_ritual(
            g.current_user.id,
            target_date,
            payload,
            mark_completed=False,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(result)


@tasks_bp.route("/tasks/daily-ritual/complete", methods=["POST"])
@jwt_required
def complete_daily_ritual():
    payload = request.get_json(silent=True) or {}
    try:
        target_date = parse_capacity_date(payload.get("date") or request.args.get("date"))
        result = save_daily_ritual(
            g.current_user.id,
            target_date,
            payload,
            mark_completed=True,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(result)


@tasks_bp.route("/tasks/daily-ritual/drift/complete", methods=["POST"])
@jwt_required
def complete_daily_ritual_drift_card():
    payload = request.get_json(silent=True) or {}
    try:
        target_date = parse_capacity_date(payload.get("date") or request.args.get("date"))
        result = complete_drift_card(g.current_user.id, target_date)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(result)


@tasks_bp.route("/tasks", methods=["POST"])
@jwt_required
def create_task():
    """Create a task from a JSON payload."""
    payload = request.get_json(silent=True) or {}
    if "title" in payload:
        payload["title"], inline_tags = extract_inline_tags(payload["title"])
        if inline_tags or "tags" in payload:
            payload["tags"] = merge_tag_lists(inline_tags, payload.get("tags"))
    task = Task(user_id=g.current_user.id)

    error = apply_task_payload(g.current_user.id, task, payload, partial=False)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code
    error = apply_task_source_payload(task, payload, fallback_user_id=g.current_user.id)
    if error:
        status_code = 404 if error == "Task source not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    try:
        sync_task_to_remote(task, "create")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.commit()
    return jsonify(task.to_dict()), 201


@tasks_bp.route("/tasks/natural-language", methods=["POST"])
@jwt_required
def create_task_from_natural_language():
    """Create a task by parsing a Chinese natural-language sentence."""
    payload = request.get_json(silent=True) or {}
    try:
        task_payload, parsed = _build_task_payload_from_natural_language(
            g.current_user,
            payload,
            require_list_id=True,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    task = Task(user_id=g.current_user.id)
    error = apply_task_payload(
        g.current_user.id,
        task,
        task_payload,
        partial=False,
    )
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code
    error = apply_task_source_payload(task, payload, fallback_user_id=g.current_user.id)
    if error:
        status_code = 404 if error == "Task source not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    try:
        sync_task_to_remote(task, "create")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.commit()
    return jsonify({"task": task.to_dict(), "parsed": parsed}), 201


@tasks_bp.route("/tasks/natural-language/parse", methods=["POST"])
@jwt_required
def parse_task_from_natural_language():
    payload = request.get_json(silent=True) or {}
    try:
        task_payload, parsed = _build_task_payload_from_natural_language(
            g.current_user,
            payload,
            require_list_id=False,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify({"task_payload": task_payload, "parsed": parsed})


@tasks_bp.route("/tasks/<int:task_id>", methods=["GET"])
@jwt_required
def get_task(task_id):
    refresh_user_task_statuses(g.current_user.id)
    task, error = get_task_or_404(task_id)
    if error:
        return error
    return jsonify(task.to_dict(include_subtasks=True))


@tasks_bp.route("/tasks/<int:task_id>", methods=["PATCH"])
@jwt_required
def update_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    original_list_id = task.list_id
    payload = request.get_json(silent=True) or {}
    error = apply_task_payload(g.current_user.id, task, payload, partial=True)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code
    if "source" in payload:
        error = apply_task_source_payload(task, payload, fallback_user_id=g.current_user.id)
        if error:
            status_code = 404 if error == "Task source not found" else 400
            return jsonify({"message": error}), status_code

    if (
        "list_id" in payload
        and original_list_id != task.list_id
        and "sort_order" not in payload
    ):
        task.sort_order = next_sort_order(g.current_user.id, task.list_id)
        resequence_list(g.current_user.id, original_list_id)

    if "sort_order" in payload or "is_pinned" in payload:
        resequence_list(g.current_user.id, task.list_id)

    try:
        sync_task_to_remote(task, "update")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
@jwt_required
def delete_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    try:
        sync_task_to_remote(task, "delete")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.delete(task)
    db.session.commit()
    return jsonify({"message": "Task deleted successfully"})


@tasks_bp.route("/tasks/<int:task_id>/complete", methods=["POST"])
@jwt_required
def complete_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    next_task = complete_task_instance(task, completed_at=utc_now())
    try:
        sync_task_to_remote(task, "complete")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.commit()
    payload = {"task": task.to_dict()}
    if next_task is not None:
        payload["next_task"] = next_task.to_dict()
    return jsonify(payload)


@tasks_bp.route("/external/tasks", methods=["POST"])
@jwt_required
def create_external_task():
    payload = request.get_json(silent=True) or {}
    if "source" not in payload:
        return jsonify({"message": "source is required"}), 400

    task = Task(user_id=g.current_user.id)
    error = apply_task_payload(g.current_user.id, task, payload, partial=False)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code
    error = apply_task_source_payload(task, payload, fallback_user_id=g.current_user.id)
    if error:
        status_code = 404 if error == "Task source not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    try:
        sync_task_to_remote(task, "create")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    db.session.commit()
    return jsonify(task.to_dict()), 201


@tasks_bp.route("/tasks/<int:task_id>/reopen", methods=["POST"])
@jwt_required
def reopen_task(task_id):
    task, error = get_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    due_date = payload.get("due_date")
    if due_date:
        try:
            task.due_date = parse_iso_datetime(due_date)
        except ValueError:
            return jsonify({"message":
                            "Invalid due_date format, use ISO 8601"}), 400
        if task.due_date < utc_now():
            return jsonify({
                "message": "due_date must be greater than or equal to now"
            }), 400
        try:
            sync_task_schedule_fields(task)
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400

    task.completed_at = None
    task.status = "pending"
    task.status = derive_task_status(task)
    task.notified_at = None
    try:
        sync_task_to_remote(task, "reopen")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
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
    try:
        sync_task_schedule_fields(task)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    if task.status != "completed":
        task.status = derive_task_status(task)
        task.completed_at = None
    task.notified_at = None
    try:
        sync_task_to_remote(task, "update")
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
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

    task_list = get_user_list(g.current_user.id, target_list_id)
    if task_list is None:
        return jsonify({"message": "List not found"}), 404

    original_list_id = task.list_id
    move_task_within_list(
        g.current_user.id,
        task,
        task_list.id,
        target_sort_order,
    )
    if original_list_id != task.list_id:
        resequence_list(g.current_user.id, original_list_id)

    db.session.commit()
    return jsonify(task.to_dict())
