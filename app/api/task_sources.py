import secrets

from flask import Blueprint, g, jsonify, request, url_for

from app.common.auth import jwt_required
from app.extensions import db
from app.models import TaskList, TaskSource
from app.services.task_sources import (
    get_task_source_adapter,
    get_task_source_definition,
    list_task_source_definitions,
)
from app.services.task_sources.sync import sync_task_source as run_task_source_sync

task_sources_bp = Blueprint("task_sources", __name__)


def get_task_source_or_404(source_id, user_id):
    return TaskSource.query.filter_by(id=source_id, user_id=user_id).first()


def build_webhook_url(task_source):
    if not task_source.endpoint_token:
        return None
    return url_for(
        "webhooks.receive_webhook",
        provider=task_source.provider,
        endpoint_token=task_source.endpoint_token,
        _external=True,
    )


def serialize_task_source(task_source):
    return task_source.to_dict(webhook_url=build_webhook_url(task_source))


@task_sources_bp.route("/task-sources/providers", methods=["GET"])
@jwt_required
def list_task_source_providers():
    return jsonify(list_task_source_definitions())


@task_sources_bp.route("/task-sources", methods=["GET"])
@jwt_required
def list_task_sources():
    task_sources = (
        TaskSource.query.filter_by(user_id=g.current_user.id)
        .order_by(TaskSource.source_type.asc(), TaskSource.provider.asc(), TaskSource.name.asc())
        .all()
    )
    return jsonify([serialize_task_source(item) for item in task_sources])


@task_sources_bp.route("/task-sources/<int:source_id>", methods=["GET"])
@jwt_required
def get_task_source(source_id):
    task_source = get_task_source_or_404(source_id, g.current_user.id)
    if task_source is None:
        return jsonify({"message": "Task source not found"}), 404
    return jsonify(serialize_task_source(task_source))


@task_sources_bp.route("/task-sources", methods=["POST"])
@jwt_required
def create_task_source():
    payload = request.get_json(silent=True) or {}
    provider = payload.get("provider")
    definition = get_task_source_definition(provider)
    if definition is None:
        return jsonify({"message": "Unsupported provider"}), 400

    list_id = payload.get("list_id")
    if not isinstance(list_id, int):
        return jsonify({"message": "list_id is required"}), 400

    task_list = TaskList.query.filter_by(id=list_id, user_id=g.current_user.id).first()
    if task_list is None:
        return jsonify({"message": "List not found"}), 404

    auth_config = payload.get("auth_config") or {}
    sync_config = {
        **(definition.get("default_sync_config") or {}),
        **(payload.get("sync_config") or {}),
    }
    if not isinstance(auth_config, dict):
        return jsonify({"message": "auth_config must be an object"}), 400
    if not isinstance(sync_config, dict):
        return jsonify({"message": "sync_config must be an object"}), 400

    adapter = get_task_source_adapter(provider)
    if adapter is not None:
        try:
            adapter.validate_config(auth_config, sync_config)
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400

    task_source = TaskSource(
        name=(payload.get("name") or definition["name"]).strip(),
        provider=provider,
        source_type=payload.get("source_type") or definition["source_type"],
        sync_mode=payload.get("sync_mode") or definition["sync_mode"],
        enabled=payload.get("enabled", True),
        user_id=g.current_user.id,
        list_id=list_id,
    )
    if task_source.source_type == "webhook":
        task_source.endpoint_token = secrets.token_urlsafe(24)
    task_source.set_auth_config(auth_config)
    task_source.set_sync_config(sync_config)
    task_source.set_capabilities(payload.get("capabilities") or definition["capabilities"])
    db.session.add(task_source)
    db.session.commit()
    return jsonify(serialize_task_source(task_source)), 201


@task_sources_bp.route("/task-sources/<int:source_id>", methods=["PATCH"])
@jwt_required
def update_task_source(source_id):
    task_source = get_task_source_or_404(source_id, g.current_user.id)
    if task_source is None:
        return jsonify({"message": "Task source not found"}), 404

    payload = request.get_json(silent=True) or {}
    definition = get_task_source_definition(task_source.provider) or {}
    next_auth_config = dict(task_source.auth_config)
    next_sync_config = {
        **(definition.get("default_sync_config") or {}),
        **dict(task_source.sync_config),
    }

    if "list_id" in payload:
        task_list = TaskList.query.filter_by(
            id=payload["list_id"],
            user_id=g.current_user.id,
        ).first()
        if task_list is None:
            return jsonify({"message": "List not found"}), 404
        task_source.list_id = task_list.id
    if "name" in payload and str(payload["name"]).strip():
        task_source.name = str(payload["name"]).strip()
    if "enabled" in payload:
        if not isinstance(payload["enabled"], bool):
            return jsonify({"message": "enabled must be a boolean"}), 400
        task_source.enabled = payload["enabled"]
    if "auth_config" in payload:
        if not isinstance(payload["auth_config"], dict):
            return jsonify({"message": "auth_config must be an object"}), 400
        for key, value in payload["auth_config"].items():
            if value in (None, ""):
                continue
            next_auth_config[key] = value
    if "sync_config" in payload:
        if not isinstance(payload["sync_config"], dict):
            return jsonify({"message": "sync_config must be an object"}), 400
        for key, value in payload["sync_config"].items():
            next_sync_config[key] = value
    if "capabilities" in payload:
        task_source.set_capabilities(payload["capabilities"] or [])
    if "last_error" in payload:
        task_source.last_error = payload["last_error"]

    adapter = get_task_source_adapter(task_source.provider)
    if adapter is not None:
        try:
            adapter.validate_config(
                next_auth_config,
                next_sync_config,
                existing_source=task_source,
            )
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400

    task_source.set_auth_config(next_auth_config)
    task_source.set_sync_config(next_sync_config)
    db.session.commit()
    return jsonify(serialize_task_source(task_source))


@task_sources_bp.route("/task-sources/<int:source_id>", methods=["DELETE"])
@jwt_required
def delete_task_source(source_id):
    task_source = get_task_source_or_404(source_id, g.current_user.id)
    if task_source is None:
        return jsonify({"message": "Task source not found"}), 404
    db.session.delete(task_source)
    db.session.commit()
    return jsonify({"message": "Task source deleted successfully"})


@task_sources_bp.route("/task-sources/<int:source_id>/sync", methods=["POST"])
@jwt_required
def sync_task_source(source_id):
    task_source = get_task_source_or_404(source_id, g.current_user.id)
    if task_source is None:
        return jsonify({"message": "Task source not found"}), 404
    try:
        tasks = run_task_source_sync(task_source)
    except ValueError as exc:
        db.session.rollback()
        task_source.last_error = str(exc)
        db.session.commit()
        return jsonify({"message": str(exc)}), 400

    return jsonify({
        "message": "Task source synced successfully",
        "task_source": serialize_task_source(task_source),
        "tasks": [item.to_dict() for item in tasks],
    }), 200
