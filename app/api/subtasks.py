from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import SubTask
from app.services.tasks import (
    apply_subtask_payload,
    get_user_subtask,
    get_user_task,
    resequence_subtasks,
)


subtasks_bp = Blueprint("subtasks", __name__)


def get_parent_task_or_404(task_id):
    """Load a parent task scoped to the current user."""
    task = get_user_task(g.current_user.id, task_id)
    if task is None:
        return None, (jsonify({"message": "Task not found"}), 404)
    return task, None


def get_subtask_or_404(subtask_id):
    """Load a subtask scoped to the current user."""
    subtask = get_user_subtask(g.current_user.id, subtask_id)
    if subtask is None:
        return None, (jsonify({"message": "Subtask not found"}), 404)
    return subtask, None


@subtasks_bp.route("/tasks/<int:task_id>/subtasks", methods=["GET"])
@jwt_required
def list_subtasks(task_id):
    task, error = get_parent_task_or_404(task_id)
    if error:
        return error
    return jsonify([item.to_dict() for item in task.subtasks])


@subtasks_bp.route("/tasks/<int:task_id>/subtasks", methods=["POST"])
@jwt_required
def create_subtask(task_id):
    task, error = get_parent_task_or_404(task_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    payload["task_id"] = task.id
    subtask = SubTask(user_id=g.current_user.id, task_id=task.id)
    error = apply_subtask_payload(
        g.current_user.id,
        subtask,
        payload,
        partial=False,
    )
    if error:
        status_code = 404 if error == "task not found" else 400
        return jsonify({"message": error}), status_code

    db.session.add(subtask)
    db.session.commit()
    return jsonify(subtask.to_dict()), 201


@subtasks_bp.route("/subtasks/<int:subtask_id>", methods=["PATCH"])
@jwt_required
def update_subtask(subtask_id):
    subtask, error = get_subtask_or_404(subtask_id)
    if error:
        return error

    original_task_id = subtask.task_id
    payload = request.get_json(silent=True) or {}
    error = apply_subtask_payload(
        g.current_user.id,
        subtask,
        payload,
        partial=True,
    )
    if error:
        status_code = 404 if error == "task not found" else 400
        return jsonify({"message": error}), status_code

    if "task_id" in payload and original_task_id != subtask.task_id:
        resequence_subtasks(g.current_user.id, original_task_id)

    if "sort_order" in payload or "task_id" in payload:
        resequence_subtasks(g.current_user.id, subtask.task_id)

    db.session.commit()
    return jsonify(subtask.to_dict())


@subtasks_bp.route("/subtasks/<int:subtask_id>", methods=["DELETE"])
@jwt_required
def delete_subtask(subtask_id):
    subtask, error = get_subtask_or_404(subtask_id)
    if error:
        return error

    task_id = subtask.task_id
    db.session.delete(subtask)
    db.session.flush()
    resequence_subtasks(g.current_user.id, task_id)
    db.session.commit()
    return jsonify({"message": "Subtask deleted successfully"})


@subtasks_bp.route("/subtasks/<int:subtask_id>/complete", methods=["POST"])
@jwt_required
def complete_subtask(subtask_id):
    subtask, error = get_subtask_or_404(subtask_id)
    if error:
        return error

    error = apply_subtask_payload(
        g.current_user.id,
        subtask,
        {"status": "completed"},
        partial=True,
    )
    if error:
        return jsonify({"message": error}), 400

    db.session.commit()
    return jsonify(subtask.to_dict())


@subtasks_bp.route("/subtasks/<int:subtask_id>/reopen", methods=["POST"])
@jwt_required
def reopen_subtask(subtask_id):
    subtask, error = get_subtask_or_404(subtask_id)
    if error:
        return error

    error = apply_subtask_payload(
        g.current_user.id,
        subtask,
        {"status": "pending"},
        partial=True,
    )
    if error:
        return jsonify({"message": error}), 400

    db.session.commit()
    return jsonify(subtask.to_dict())
