from datetime import timedelta

from flask import current_app
from sqlalchemy import and_, or_

from app.common.time import parse_iso_datetime, utc_now
from app.extensions import db
from app.models import Task
from app.mcp.errors import McpError
from app.mcp.schemas.tasks import TOOL_SCHEMAS
from app.services.daily_capacity import (
    build_daily_capacity_display_payload,
    parse_capacity_date,
)
from app.services.daily_rituals import build_daily_ritual_payload
from app.services.daily_rituals import complete_drift_card, save_daily_ritual
from app.services.tasks import (
    apply_task_payload,
    build_task_search_query,
    build_task_calendar_view,
    build_today_overview_payload,
    complete_task,
    derive_task_status,
    get_user_list,
    get_user_task,
    move_task_within_list,
    next_sort_order,
    refresh_user_task_statuses,
    resequence_list,
    sync_task_schedule_fields,
)
from app.services.task_sources.sync import sync_task_to_remote


TOOL_DEFINITIONS = [
    {
        "name": "tasks.list",
        "description": "List tasks for current token user",
        "inputSchema": TOOL_SCHEMAS["tasks.list"],
    },
    {
        "name": "tasks.get",
        "description": "Get one task",
        "inputSchema": TOOL_SCHEMAS["tasks.get"],
    },
    {
        "name": "tasks.create",
        "description": "Create one task",
        "inputSchema": TOOL_SCHEMAS["tasks.create"],
    },
    {
        "name": "tasks.update",
        "description": "Update one task",
        "inputSchema": TOOL_SCHEMAS["tasks.update"],
    },
    {
        "name": "tasks.complete",
        "description": "Complete one task",
        "inputSchema": TOOL_SCHEMAS["tasks.complete"],
    },
    {
        "name": "tasks.reopen",
        "description": "Reopen one completed task",
        "inputSchema": TOOL_SCHEMAS["tasks.reopen"],
    },
    {
        "name": "tasks.delete",
        "description": "Delete one task",
        "inputSchema": TOOL_SCHEMAS["tasks.delete"],
    },
    {
        "name": "tasks.reorder",
        "description": "Reorder task in list",
        "inputSchema": TOOL_SCHEMAS["tasks.reorder"],
    },
    {
        "name": "tasks.calendar",
        "description": "Get task calendar view",
        "inputSchema": TOOL_SCHEMAS["tasks.calendar"],
    },
    {
        "name": "tasks.daily_capacity",
        "description": "Get daily capacity",
        "inputSchema": TOOL_SCHEMAS["tasks.daily_capacity"],
    },
    {
        "name": "tasks.today",
        "description": "Get today overview",
        "inputSchema": TOOL_SCHEMAS["tasks.today"],
    },
    {
        "name": "tasks.daily_ritual.get",
        "description": "Get daily ritual state",
        "inputSchema": TOOL_SCHEMAS["tasks.daily_ritual.get"],
    },
    {
        "name": "tasks.daily_ritual.save",
        "description": "Save daily ritual draft",
        "inputSchema": TOOL_SCHEMAS["tasks.daily_ritual.save"],
    },
    {
        "name": "tasks.daily_ritual.complete",
        "description": "Complete daily ritual",
        "inputSchema": TOOL_SCHEMAS["tasks.daily_ritual.complete"],
    },
    {
        "name": "tasks.daily_ritual.drift_complete",
        "description": "Complete ritual drift card",
        "inputSchema": TOOL_SCHEMAS["tasks.daily_ritual.drift_complete"],
    },
    {
        "name": "tasks.postpone",
        "description": "Postpone one task",
        "inputSchema": TOOL_SCHEMAS["tasks.postpone"],
    },
]

TOOL_SCOPE_REQUIREMENTS = {
    "tasks.list": ["tasks.read"],
    "tasks.get": ["tasks.read"],
    "tasks.create": ["tasks.write"],
    "tasks.update": ["tasks.write"],
    "tasks.complete": ["tasks.manage"],
    "tasks.reopen": ["tasks.manage"],
    "tasks.delete": ["tasks.delete"],
    "tasks.reorder": ["tasks.manage"],
    "tasks.calendar": ["tasks.read"],
    "tasks.daily_capacity": ["tasks.read"],
    "tasks.today": ["tasks.read"],
    "tasks.daily_ritual.get": ["tasks.read"],
    "tasks.daily_ritual.save": ["tasks.write"],
    "tasks.daily_ritual.complete": ["tasks.manage"],
    "tasks.daily_ritual.drift_complete": ["tasks.manage"],
    "tasks.postpone": ["tasks.manage"],
}


def list_tools():
    return TOOL_DEFINITIONS


def get_required_scopes(tool_name):
    scopes = TOOL_SCOPE_REQUIREMENTS.get(tool_name)
    if scopes is None:
        raise McpError("tool_not_found", "Tool not found", 404)
    return scopes


def _get_task_or_error(user_id, task_id):
    task = get_user_task(user_id, task_id)
    if task is None:
        raise McpError("task_not_found", "Task not found", 404)
    return task


def _coerce_bool_argument(value, field_name, *, default=None):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False
    raise McpError("bad_request", f"{field_name} must be true or false", 400)


def _coerce_optional_int(value, field_name, *, minimum=None, maximum=None):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise McpError("bad_request", f"{field_name} must be an integer", 400)
    if minimum is not None and value < minimum:
        raise McpError(
            "bad_request",
            f"{field_name} must be greater than or equal to {minimum}",
            400,
        )
    if maximum is not None and value > maximum:
        raise McpError(
            "bad_request",
            f"{field_name} must be less than or equal to {maximum}",
            400,
        )
    return value


def _coerce_string_bool_argument(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("true", "false"):
            return normalized
    raise McpError("bad_request", "boolean filter arguments must be true or false", 400)


def _coerce_list_ids_argument(value):
    if value is None:
        return None
    if not isinstance(value, list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value
    ):
        raise McpError("bad_request", "list_ids must be an array of integers", 400)
    return value


def _coerce_optional_string_argument(value, error_message):
    if value is None:
        return None
    if not isinstance(value, str):
        raise McpError("bad_request", error_message, 400)
    return value


def _coerce_filter_string_argument(value, field_name):
    return _coerce_optional_string_argument(value, f"{field_name} must be a string")


def _validate_ritual_task_id_list_argument(value, field_name):
    if value is None:
        return
    if not isinstance(value, list):
        raise McpError("bad_request", f"{field_name} must be an array of integers", 400)
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise McpError("bad_request", f"{field_name} must be an array of integers", 400)


def _validate_ritual_decisions_argument(value, field_name):
    if value is None:
        return
    if not isinstance(value, list):
        raise McpError("bad_request", f"{field_name} must be an array of objects", 400)
    for item in value:
        if not isinstance(item, dict):
            raise McpError("bad_request", f"{field_name} must be an array of objects", 400)
        task_id = item.get("task_id")
        if task_id is not None and (isinstance(task_id, bool) or not isinstance(task_id, int)):
            raise McpError("bad_request", f"{field_name}.task_id must be an integer", 400)


def _validate_ritual_string_argument(value, field_name):
    if value is None:
        return
    if not isinstance(value, str):
        raise McpError("bad_request", f"{field_name} must be a string", 400)


def _validate_ritual_payload_arguments(arguments):
    _validate_ritual_string_argument(arguments.get("mode"), "mode")
    _validate_ritual_string_argument(arguments.get("status"), "status")
    _validate_ritual_string_argument(arguments.get("summary"), "summary")
    _validate_ritual_string_argument(arguments.get("reflection_note"), "reflection_note")
    _validate_ritual_string_argument(arguments.get("risk_note"), "risk_note")
    _validate_ritual_task_id_list_argument(arguments.get("top3_task_ids"), "top3_task_ids")
    _validate_ritual_task_id_list_argument(
        arguments.get("committed_task_ids"), "committed_task_ids"
    )
    _validate_ritual_task_id_list_argument(
        arguments.get("candidate_task_ids"), "candidate_task_ids"
    )
    _validate_ritual_task_id_list_argument(
        arguments.get("tomorrow_candidate_task_ids"), "tomorrow_candidate_task_ids"
    )
    _validate_ritual_task_id_list_argument(
        arguments.get("tomorrow_top3_seed_task_ids"), "tomorrow_top3_seed_task_ids"
    )
    _validate_ritual_decisions_argument(arguments.get("task_decisions"), "task_decisions")
    _validate_ritual_decisions_argument(
        arguments.get("carryover_decisions"), "carryover_decisions"
    )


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


def call_tool(tool_name, arguments, user_id):
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise McpError("bad_request", "arguments must be an object", 400)
    refresh_user_task_statuses(user_id)

    if tool_name == "tasks.list":
        paginate = _coerce_bool_argument(arguments.get("paginate"), "paginate", default=False)
        page = _coerce_optional_int(arguments.get("page"), "page", minimum=1) or 1
        page_size = _coerce_optional_int(
            arguments.get("page_size"),
            "page_size",
            minimum=1,
            maximum=500,
        )
        recent_days = _coerce_optional_int(
            arguments.get("recent_days"),
            "recent_days",
            minimum=0,
        )
        exclude_recent_days = _coerce_optional_int(
            arguments.get("exclude_recent_days"),
            "exclude_recent_days",
            minimum=0,
        )
        if recent_days is not None and exclude_recent_days is not None:
            raise McpError(
                "bad_request",
                "recent_days and exclude_recent_days cannot be used together",
                400,
            )

        try:
            query = build_task_search_query(
                user_id,
                {
                    "list_id": _coerce_optional_int(
                        arguments.get("list_id"), "list_id"
                    ),
                    "list_ids": _coerce_list_ids_argument(arguments.get("list_ids")),
                    "status": _coerce_filter_string_argument(
                        arguments.get("status"), "status"
                    ),
                    "priority": arguments.get("priority"),
                    "q": _coerce_filter_string_argument(arguments.get("q"), "q"),
                    "tag": _coerce_filter_string_argument(arguments.get("tag"), "tag"),
                    "pinned": _coerce_string_bool_argument(arguments.get("pinned")),
                    "due_before": _coerce_optional_string_argument(
                        arguments.get("due_before"), "Invalid due_before format"
                    ),
                    "due_after": _coerce_optional_string_argument(
                        arguments.get("due_after"), "Invalid due_after format"
                    ),
                    "reminder_before": _coerce_optional_string_argument(
                        arguments.get("reminder_before"), "Invalid reminder_before format"
                    ),
                    "notify_enabled": _coerce_string_bool_argument(arguments.get("notify_enabled")),
                    "notify_channel": _coerce_filter_string_argument(
                        arguments.get("notify_channel"), "notify_channel"
                    ),
                    "time_field": arguments.get("time_field"),
                    "time_from": _coerce_optional_string_argument(
                        arguments.get("time_from"), "Invalid time_from format"
                    ),
                    "time_to": _coerce_optional_string_argument(
                        arguments.get("time_to"), "Invalid time_to format"
                    ),
                },
            )
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

        if recent_days is not None:
            query = query.filter(_build_recent_activity_filter(_build_recent_cutoff(recent_days)))
        if exclude_recent_days is not None:
            query = query.filter(
                _build_not_recent_activity_filter(
                    _build_recent_cutoff(exclude_recent_days)
                )
            )

        ordered_query = query.order_by(
            Task.is_pinned.desc(),
            Task.sort_order.asc(),
            Task.due_date.is_(None),
            Task.due_date.asc(),
            Task.created_at.desc(),
        )
        if not paginate:
            tasks = ordered_query.all()
            return [task.to_dict() for task in tasks]

        page_size = page_size or 100
        total = ordered_query.count()
        items = ordered_query.offset((page - 1) * page_size).limit(page_size).all()
        return {
            "items": [task.to_dict() for task in items],
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_more": (page * page_size) < total,
            },
            "stats": _build_task_stats(user_id),
        }

    if tool_name == "tasks.get":
        task_id = arguments.get("task_id")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        task = _get_task_or_error(user_id, task_id)
        return task.to_dict(include_subtasks=True)

    if tool_name == "tasks.create":
        task = Task(user_id=user_id)
        error = apply_task_payload(user_id, task, arguments, partial=False)
        if error:
            status_code = 404 if error == "List not found" else 400
            code = "list_not_found" if status_code == 404 else "bad_request"
            raise McpError(code, error, status_code)
        db.session.add(task)
        db.session.commit()
        return task.to_dict()

    if tool_name == "tasks.update":
        task_id = arguments.get("task_id")
        patch = arguments.get("patch")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        if not isinstance(patch, dict):
            raise McpError("bad_request", "patch must be an object", 400)
        task = _get_task_or_error(user_id, task_id)
        original_list_id = task.list_id
        error = apply_task_payload(user_id, task, patch, partial=True)
        if error:
            status_code = 404 if error == "List not found" else 400
            code = "list_not_found" if status_code == 404 else "bad_request"
            raise McpError(code, error, status_code)
        if "list_id" in patch and original_list_id != task.list_id and "sort_order" not in patch:
            task.sort_order = next_sort_order(user_id, task.list_id)
            resequence_list(user_id, original_list_id)
        if "sort_order" in patch or "is_pinned" in patch:
            resequence_list(user_id, task.list_id)
        db.session.commit()
        return task.to_dict()

    if tool_name == "tasks.complete":
        task_id = arguments.get("task_id")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        task = _get_task_or_error(user_id, task_id)
        next_task = complete_task(task, completed_at=utc_now())
        db.session.commit()
        payload = {"task": task.to_dict()}
        if next_task is not None:
            payload["next_task"] = next_task.to_dict()
        return payload

    if tool_name == "tasks.reopen":
        task_id = arguments.get("task_id")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        task = _get_task_or_error(user_id, task_id)
        due_date_text = arguments.get("due_date")
        if due_date_text:
            try:
                task.due_date = parse_iso_datetime(due_date_text)
            except ValueError:
                raise McpError("bad_request", "Invalid due_date format", 400)
            if task.due_date < utc_now():
                raise McpError("bad_request", "due_date must be greater than or equal to now", 400)
            try:
                sync_task_schedule_fields(task)
            except ValueError as exc:
                raise McpError("bad_request", str(exc), 400)
        task.completed_at = None
        task.status = "pending"
        task.status = derive_task_status(task)
        task.notified_at = None
        db.session.commit()
        return task.to_dict()

    if tool_name == "tasks.delete":
        task_id = arguments.get("task_id")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        task = _get_task_or_error(user_id, task_id)
        db.session.delete(task)
        db.session.commit()
        return {"message": "Task deleted successfully"}

    if tool_name == "tasks.reorder":
        task_id = arguments.get("task_id")
        sort_order = arguments.get("sort_order")
        target_list_id = arguments.get("list_id")
        if not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        if not isinstance(sort_order, int):
            raise McpError("bad_request", "sort_order must be an integer", 400)
        if sort_order < 0:
            raise McpError("bad_request", "sort_order must be greater than or equal to 0", 400)
        task = _get_task_or_error(user_id, task_id)
        target_list_id = target_list_id or task.list_id
        task_list = get_user_list(user_id, target_list_id)
        if task_list is None:
            raise McpError("list_not_found", "List not found", 404)
        original_list_id = task.list_id
        move_task_within_list(user_id, task, task_list.id, sort_order)
        if original_list_id != task.list_id:
            resequence_list(user_id, original_list_id)
        db.session.commit()
        return task.to_dict()

    if tool_name == "tasks.calendar":
        try:
            return build_task_calendar_view(
                user_id,
                {
                    "view": _coerce_optional_string_argument(
                        arguments.get("view"), "view must be a string"
                    )
                    or "week",
                    "date": _coerce_optional_string_argument(
                        arguments.get("date"),
                        "Invalid date format, use YYYY-MM-DD or ISO 8601",
                    ),
                    "include_unscheduled": str(
                        arguments.get("include_unscheduled", "true")
                    ),
                    "list_id": _coerce_optional_int(
                        arguments.get("list_id"), "list_id"
                    ),
                    "status": _coerce_filter_string_argument(
                        arguments.get("status"), "status"
                    ),
                    "priority": arguments.get("priority"),
                    "tag": _coerce_filter_string_argument(arguments.get("tag"), "tag"),
                },
                parse_iso_datetime,
            )
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

    if tool_name == "tasks.daily_capacity":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
        except ValueError:
            raise McpError("bad_request", "Invalid date format", 400)
        return build_daily_capacity_display_payload(user_id, target_date)

    if tool_name == "tasks.today":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
        except ValueError:
            raise McpError("bad_request", "Invalid date format", 400)
        return build_today_overview_payload(user_id, target_date)

    if tool_name == "tasks.daily_ritual.get":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
            mode = arguments.get("mode") or "morning"
            return build_daily_ritual_payload(user_id, target_date, mode=mode)
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

    if tool_name == "tasks.daily_ritual.save":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
            _validate_ritual_payload_arguments(arguments)
            return save_daily_ritual(
                user_id,
                target_date,
                arguments,
                mark_completed=False,
            )
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

    if tool_name == "tasks.daily_ritual.complete":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
            _validate_ritual_payload_arguments(arguments)
            return save_daily_ritual(
                user_id,
                target_date,
                arguments,
                mark_completed=True,
            )
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

    if tool_name == "tasks.daily_ritual.drift_complete":
        try:
            target_date = parse_capacity_date(
                _coerce_optional_string_argument(
                    arguments.get("date"), "Invalid date format"
                )
            )
            return complete_drift_card(user_id, target_date)
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

    if tool_name == "tasks.postpone":
        task_id = arguments.get("task_id")
        due_date_text = _coerce_optional_string_argument(
            arguments.get("due_date"), "Invalid due_date format, use ISO 8601"
        )
        if isinstance(task_id, bool) or not isinstance(task_id, int):
            raise McpError("bad_request", "task_id must be an integer", 400)
        if not due_date_text:
            raise McpError("bad_request", "due_date is required", 400)

        task = _get_task_or_error(user_id, task_id)
        try:
            task.due_date = parse_iso_datetime(due_date_text)
        except ValueError:
            raise McpError("bad_request", "Invalid due_date format, use ISO 8601", 400)
        try:
            sync_task_schedule_fields(task)
        except ValueError as exc:
            raise McpError("bad_request", str(exc), 400)

        if task.status != "completed":
            task.status = derive_task_status(task)
            task.completed_at = None
        task.notified_at = None
        try:
            sync_task_to_remote(task, "update")
        except ValueError as exc:
            db.session.rollback()
            raise McpError("bad_request", str(exc), 400)
        db.session.commit()
        return task.to_dict()

    current_app.logger.warning("Unknown MCP tool requested: %s", tool_name)
    raise McpError("tool_not_found", "Tool not found", 404)
