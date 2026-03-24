import logging
import secrets

from flask import Blueprint, current_app, g, jsonify, request, url_for

from app.common.auth import jwt_required
from app.extensions import db
from app.models import TaskList, TaskSource
from app.services.task_sources import get_task_source_definition
from app.services.webhooks import (
    SUPPORTED_WEBHOOK_PROVIDERS,
    get_webhook_handler,
)

webhooks_bp = Blueprint("webhooks", __name__)


def get_webhook_config(provider, user_id):
    """Load one provider config for the current user."""
    return TaskSource.query.filter_by(
        user_id=user_id,
        provider=provider,
        source_type="webhook",
    ).first()


def build_webhook_url(config):
    """Build the public callback URL for one integration."""
    return url_for(
        "webhooks.receive_webhook",
        provider=config.provider,
        endpoint_token=config.endpoint_token,
        _external=True,
    )


@webhooks_bp.route("/api/webhook-configs", methods=["GET"])
@jwt_required
def list_webhook_configs():
    """List webhook integrations configured by the current user."""
    from flask import g

    configs = (
        TaskSource.query.filter_by(
            user_id=g.current_user.id,
            source_type="webhook",
        )
        .order_by(TaskSource.provider.asc(), TaskSource.name.asc())
        .all()
    )
    return jsonify([
        item.to_dict(webhook_url=build_webhook_url(item)) for item in configs
    ])


@webhooks_bp.route("/api/webhook-configs/<provider>", methods=["GET"])
@jwt_required
def get_webhook_config_detail(provider):
    """Return one webhook integration definition."""
    from flask import g

    if provider not in SUPPORTED_WEBHOOK_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = get_webhook_config(provider, g.current_user.id)
    if config is None:
        return jsonify({"message": "Webhook config not found"}), 404
    return jsonify(config.to_dict(webhook_url=build_webhook_url(config)))


@webhooks_bp.route("/api/webhook-configs/<provider>", methods=["PUT"])
@jwt_required
def upsert_webhook_config(provider):
    """Create or update a user-scoped webhook integration."""
    from flask import g

    if provider not in SUPPORTED_WEBHOOK_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    payload = request.get_json(silent=True) or {}
    list_id = payload.get("list_id")
    if not isinstance(list_id, int):
        return jsonify({"message": "list_id is required"}), 400

    task_list = TaskList.query.filter_by(id=list_id,
                                         user_id=g.current_user.id).first()
    if task_list is None:
        return jsonify({"message": "List not found"}), 404

    config_payload = payload.get("config", {})
    if not isinstance(config_payload, dict):
        return jsonify({"message": "config must be an object"}), 400

    enabled = payload.get("enabled", True)
    if not isinstance(enabled, bool):
        return jsonify({"message": "enabled must be a boolean"}), 400

    definition = get_task_source_definition(provider) or {}
    config = get_webhook_config(provider, g.current_user.id)
    if config is None:
        config = TaskSource(
            name=definition.get("name") or provider,
            provider=provider,
            source_type="webhook",
            sync_mode=definition.get("sync_mode", "import_only"),
            user_id=g.current_user.id,
            endpoint_token=secrets.token_urlsafe(24),
            list_id=list_id,
        )
        config.set_capabilities(definition.get("capabilities") or ["webhook"])
        db.session.add(config)
        auth_config = {}
        sync_config = {}
    else:
        auth_config = dict(config.auth_config)
        sync_config = dict(config.sync_config)

    config.enabled = enabled
    config.list_id = list_id
    for key, value in config_payload.items():
        if value in (None, ""):
            continue
        if key in {"secret", "token", "api_key"}:
            auth_config[key] = value
        else:
            sync_config[key] = value
    config.set_auth_config(auth_config)
    config.set_sync_config(sync_config)
    db.session.commit()
    return jsonify(config.to_dict(webhook_url=build_webhook_url(config)))


@webhooks_bp.route("/api/webhook-configs/<provider>", methods=["DELETE"])
@jwt_required
def delete_webhook_config(provider):
    """Delete one webhook integration."""
    from flask import g

    if provider not in SUPPORTED_WEBHOOK_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = get_webhook_config(provider, g.current_user.id)
    if config is None:
        return jsonify({"message": "Webhook config not found"}), 404

    db.session.delete(config)
    db.session.commit()
    return jsonify({"message": "Webhook config deleted successfully"})


@webhooks_bp.route("/webhooks/<provider>/<endpoint_token>", methods=["GET", "POST"])
def receive_webhook(provider, endpoint_token):
    """Receive an unauthenticated provider callback and dispatch it by token.

    External systems cannot send JWTs, so the endpoint relies on the opaque
    endpoint token stored in `TaskSource` to resolve the target integration.
    """
    if provider not in SUPPORTED_WEBHOOK_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = TaskSource.query.filter_by(
        provider=provider,
        source_type="webhook",
        endpoint_token=endpoint_token,
        enabled=True,
    ).first()
    if config is None:
        return jsonify({"message": "Webhook config not found"}), 404

    if request.method == "GET":
        return jsonify({
            "provider": provider,
            "status": "ok",
            "message": "Webhook endpoint is ready",
        }), 200

    if current_app.logger.isEnabledFor(logging.DEBUG):
        raw_payload = request.get_data(cache=True, as_text=True)
        current_app.logger.debug(
            "Webhook payload provider=%s path=%s body=%s",
            provider,
            request.path,
            raw_payload[:4000],
            extra={"request_id": g.get("request_id", "-")},
        )

    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"message": "Invalid JSON payload"}), 400

    handler = get_webhook_handler(provider)
    try:
        result = handler.handle(config, payload)
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    except Exception:
        db.session.rollback()
        raise

    return jsonify(result), 200
