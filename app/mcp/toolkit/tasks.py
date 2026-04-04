from flask import current_app

from app.common.time import parse_iso_datetime, utc_now
from app.extensions import db
from app.models import Task
from app.mcp.errors import McpError
from app.mcp.schemas.tasks import TOOL_SCHEMAS
from app.services.tasks import (
    apply_task_payload,
    build_task_search_query,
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


def call_tool(tool_name, arguments, user_id):
    arguments = arguments or {}
    refresh_user_task_statuses(user_id)

    if tool_name == "tasks.list":
        query = build_task_search_query(
            user_id,
            {
                "list_id": arguments.get("list_id"),
                "status": arguments.get("status"),
                "priority": arguments.get("priority"),
                "q": arguments.get("q"),
                "tag": arguments.get("tag"),
            },
        )
        tasks = query.order_by(
            Task.is_pinned.desc(),
            Task.sort_order.asc(),
            Task.due_date.is_(None),
            Task.due_date.asc(),
            Task.created_at.desc(),
        ).all()
        return [task.to_dict() for task in tasks]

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

    current_app.logger.warning("Unknown MCP tool requested: %s", tool_name)
    raise McpError("tool_not_found", "Tool not found", 404)
