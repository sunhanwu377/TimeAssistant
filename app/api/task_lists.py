from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import ListGroup, TaskList
from app.services.tasks import get_user_list, refresh_user_task_statuses


task_lists_bp = Blueprint("task_lists", __name__)


def get_list_or_404(list_id):
    """Load a list scoped to the current user."""
    task_list = get_user_list(g.current_user.id, list_id)
    if task_list is None:
        return None, (jsonify({"message": "List not found"}), 404)
    return task_list, None


@task_lists_bp.route("/lists", methods=["GET"])
@jwt_required
def list_lists():
    refresh_user_task_statuses(g.current_user.id)
    task_lists = (
        TaskList.query.filter_by(user_id=g.current_user.id)
        .order_by(TaskList.created_at.asc(), TaskList.id.asc())
        .all()
    )
    return jsonify(
        [task_list.to_dict(include_counts=True) for task_list in task_lists]
    )


@task_lists_bp.route("/lists", methods=["POST"])
@jwt_required
def create_list():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    if not name:
        return jsonify({"message": "List name is required"}), 400

    group_id = payload.get("group_id")
    if group_id is not None:
        group = ListGroup.query.filter_by(
            id=group_id, user_id=g.current_user.id
        ).first()
        if group is None:
            return jsonify({"message": "List group not found"}), 404

    task_list = TaskList(
        name=name,
        description=payload.get("description"),
        user_id=g.current_user.id,
        group_id=group_id,
    )
    db.session.add(task_list)
    db.session.commit()
    return jsonify(task_list.to_dict(include_counts=True)), 201


@task_lists_bp.route("/lists/<int:list_id>", methods=["GET"])
@jwt_required
def get_list(list_id):
    refresh_user_task_statuses(g.current_user.id)
    task_list, error = get_list_or_404(list_id)
    if error:
        return error
    return jsonify(task_list.to_dict(include_counts=True))


@task_lists_bp.route("/lists/<int:list_id>", methods=["PATCH"])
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
    if "group_id" in payload:
        if payload["group_id"] in (None, ""):
            task_list.group_id = None
        else:
            group = ListGroup.query.filter_by(
                id=payload["group_id"],
                user_id=g.current_user.id,
            ).first()
            if group is None:
                return jsonify({"message": "List group not found"}), 404
            task_list.group_id = group.id

    db.session.commit()
    return jsonify(task_list.to_dict(include_counts=True))


@task_lists_bp.route("/lists/<int:list_id>", methods=["DELETE"])
@jwt_required
def delete_list(list_id):
    task_list, error = get_list_or_404(list_id)
    if error:
        return error

    db.session.delete(task_list)
    db.session.commit()
    return jsonify({"message": "List deleted successfully"})
