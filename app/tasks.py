from datetime import datetime

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.models import Task, TaskList
from app.utils import jwt_required, parse_iso_datetime


tasks_bp = Blueprint("tasks", __name__)

VALID_STATUSES = ("pending", "completed")
VALID_PRIORITIES = ("low", "medium", "high")


def _get_list_or_404(list_id):
    task_list = TaskList.query.filter_by(id=list_id, user_id=g.current_user.id).first()
    if task_list is None:
        return None, (jsonify({"message": "List not found"}), 404)
    return task_list, None


def _get_task_or_404(task_id):
    task = Task.query.filter_by(id=task_id, user_id=g.current_user.id).first()
    if task is None:
        return None, (jsonify({"message": "Task not found"}), 404)
    return task, None


def _apply_task_payload(task, payload, partial=True):
    required_fields = ("title", "list_id")
    if not partial:
        missing = [field for field in required_fields if not payload.get(field)]
        if missing:
            return "Missing required fields: " + ", ".join(missing)

    if "title" in payload and not payload.get("title"):
        return "Title cannot be empty"

    if "status" in payload and payload["status"] not in VALID_STATUSES:
        return "Status must be one of: pending, completed"

    if "priority" in payload and payload["priority"] not in VALID_PRIORITIES:
        return "Priority must be one of: low, medium, high"

    if "list_id" in payload:
        task_list = TaskList.query.filter_by(
            id=payload["list_id"], user_id=g.current_user.id
        ).first()
        if task_list is None:
            return "List not found"
        task.list_id = task_list.id

    if "title" in payload:
        task.title = payload["title"]
    if "description" in payload:
        task.description = payload["description"]
    if "priority" in payload:
        task.priority = payload["priority"]
    if "due_date" in payload:
        if payload["due_date"] in (None, ""):
            task.due_date = None
        else:
            try:
                task.due_date = parse_iso_datetime(payload["due_date"])
            except ValueError:
                return "Invalid due_date format, use ISO 8601"
    if "status" in payload:
        task.status = payload["status"]
        task.completed_at = datetime.utcnow() if task.status == "completed" else None

    return None


@tasks_bp.route("/lists", methods=["GET"])
@jwt_required
def list_lists():
    task_lists = (
        TaskList.query.filter_by(user_id=g.current_user.id)
        .order_by(TaskList.created_at.desc())
        .all()
    )
    return jsonify([task_list.to_dict(include_counts=True) for task_list in task_lists])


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
    task_list, error = _get_list_or_404(list_id)
    if error:
        return error
    return jsonify(task_list.to_dict(include_counts=True))


@tasks_bp.route("/lists/<int:list_id>", methods=["PATCH"])
@jwt_required
def update_list(list_id):
    task_list, error = _get_list_or_404(list_id)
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
    task_list, error = _get_list_or_404(list_id)
    if error:
        return error

    db.session.delete(task_list)
    db.session.commit()
    return jsonify({"message": "List deleted successfully"})


@tasks_bp.route("/tasks", methods=["GET"])
@jwt_required
def list_tasks():
    query = Task.query.filter_by(user_id=g.current_user.id)

    list_id = request.args.get("list_id", type=int)
    status = request.args.get("status")
    keyword = request.args.get("q")
    due_before = request.args.get("due_before")
    due_after = request.args.get("due_after")

    if list_id is not None:
        query = query.filter_by(list_id=list_id)
    if status:
        query = query.filter_by(status=status)
    if keyword:
        like_pattern = "%" + keyword.strip() + "%"
        query = query.filter(
            or_(Task.title.ilike(like_pattern), Task.description.ilike(like_pattern))
        )
    if due_before:
        try:
            query = query.filter(Task.due_date <= parse_iso_datetime(due_before))
        except ValueError:
            return jsonify({"message": "Invalid due_before format"}), 400
    if due_after:
        try:
            query = query.filter(Task.due_date >= parse_iso_datetime(due_after))
        except ValueError:
            return jsonify({"message": "Invalid due_after format"}), 400

    tasks = query.order_by(
        Task.due_date.is_(None), Task.due_date.asc(), Task.created_at.desc()
    ).all()
    return jsonify([task.to_dict() for task in tasks])


@tasks_bp.route("/tasks", methods=["POST"])
@jwt_required
def create_task():
    payload = request.get_json(silent=True) or {}
    task = Task(user_id=g.current_user.id)

    error = _apply_task_payload(task, payload, partial=False)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@tasks_bp.route("/tasks/<int:task_id>", methods=["GET"])
@jwt_required
def get_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>", methods=["PATCH"])
@jwt_required
def update_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    error = _apply_task_payload(task, payload, partial=True)
    if error:
        status_code = 404 if error == "List not found" else 400
        return jsonify({"message": error}), status_code

    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
@jwt_required
def delete_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error

    db.session.delete(task)
    db.session.commit()
    return jsonify({"message": "Task deleted successfully"})


@tasks_bp.route("/tasks/<int:task_id>/complete", methods=["POST"])
@jwt_required
def complete_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error

    task.status = "completed"
    task.completed_at = datetime.utcnow()
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>/reopen", methods=["POST"])
@jwt_required
def reopen_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error

    task.status = "pending"
    task.completed_at = None
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.route("/tasks/<int:task_id>/postpone", methods=["POST"])
@jwt_required
def postpone_task(task_id):
    task, error = _get_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    due_date = payload.get("due_date")
    if not due_date:
        return jsonify({"message": "due_date is required"}), 400

    try:
        task.due_date = parse_iso_datetime(due_date)
    except ValueError:
        return jsonify({"message": "Invalid due_date format, use ISO 8601"}), 400

    db.session.commit()
    return jsonify(task.to_dict())
