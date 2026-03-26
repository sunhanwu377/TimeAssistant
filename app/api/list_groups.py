from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import ListGroup, TaskList
from app.services.tasks import refresh_user_task_statuses


list_groups_bp = Blueprint("list_groups", __name__)


def get_group_or_404(group_id):
    group = ListGroup.query.filter_by(id=group_id, user_id=g.current_user.id).first()
    if group is None:
        return None, (jsonify({"message": "List group not found"}), 404)
    return group, None


@list_groups_bp.route("/list-groups", methods=["GET"])
@jwt_required
def list_groups():
    refresh_user_task_statuses(g.current_user.id)
    groups = (
        ListGroup.query.filter_by(user_id=g.current_user.id)
        .order_by(ListGroup.is_pinned.desc(), ListGroup.created_at.asc(), ListGroup.id.asc())
        .all()
    )
    return jsonify([group.to_dict(include_counts=True) for group in groups])


@list_groups_bp.route("/list-groups", methods=["POST"])
@jwt_required
def create_group():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    if not name:
        return jsonify({"message": "Group name is required"}), 400

    group = ListGroup(
        name=name,
        description=payload.get("description"),
        is_pinned=bool(payload.get("is_pinned", False)),
        user_id=g.current_user.id,
    )

    list_ids = payload.get("list_ids")
    if list_ids is not None:
        if not isinstance(list_ids, list):
            return jsonify({"message": "list_ids must be an array"}), 400
        owned_lists = TaskList.query.filter(
            TaskList.user_id == g.current_user.id,
            TaskList.id.in_(list_ids),
        ).all() if list_ids else []
        if len(owned_lists) != len(set(list_ids)):
            return jsonify({"message": "One or more lists were not found"}), 404
    db.session.add(group)
    db.session.flush()
    if list_ids is not None:
        for task_list in owned_lists:
            task_list.group_id = group.id

    db.session.commit()
    return jsonify(group.to_dict(include_counts=True)), 201


@list_groups_bp.route("/list-groups/<int:group_id>", methods=["GET"])
@jwt_required
def get_group(group_id):
    refresh_user_task_statuses(g.current_user.id)
    group, error = get_group_or_404(group_id)
    if error:
        return error
    return jsonify(group.to_dict(include_counts=True))


@list_groups_bp.route("/list-groups/<int:group_id>", methods=["PATCH"])
@jwt_required
def update_group(group_id):
    group, error = get_group_or_404(group_id)
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    if "name" in payload and not payload.get("name"):
        return jsonify({"message": "Group name cannot be empty"}), 400

    if "name" in payload:
        group.name = payload["name"]
    if "description" in payload:
        group.description = payload["description"]
    if "is_pinned" in payload:
        if not isinstance(payload["is_pinned"], bool):
            return jsonify({"message": "is_pinned must be a boolean"}), 400
        group.is_pinned = payload["is_pinned"]
    if "list_ids" in payload:
        list_ids = payload["list_ids"]
        if not isinstance(list_ids, list):
            return jsonify({"message": "list_ids must be an array"}), 400
        owned_lists = TaskList.query.filter_by(user_id=g.current_user.id).all()
        owned_list_map = {item.id: item for item in owned_lists}
        if len(set(list_ids)) != len(list_ids):
            return jsonify({"message": "list_ids contains duplicates"}), 400
        if any(list_id not in owned_list_map for list_id in list_ids):
            return jsonify({"message": "One or more lists were not found"}), 404
        for task_list in owned_lists:
            if task_list.group_id == group.id:
                task_list.group_id = None
        for list_id in list_ids:
            owned_list_map[list_id].group_id = group.id

    db.session.commit()
    return jsonify(group.to_dict(include_counts=True))


@list_groups_bp.route("/list-groups/<int:group_id>", methods=["DELETE"])
@jwt_required
def delete_group(group_id):
    group, error = get_group_or_404(group_id)
    if error:
        return error

    for task_list in group.lists:
        task_list.group_id = None
    db.session.delete(group)
    db.session.commit()
    return jsonify({"message": "List group deleted successfully"})
