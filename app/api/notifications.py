from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.common.time import parse_iso_datetime
from app.extensions import db
from app.models import NotificationConfig
from app.services.notifications import (
    SUPPORTED_NOTIFY_PROVIDERS,
    send_due_notifications_for_user,
)

notifications_bp = Blueprint("notifications", __name__)


def get_notification_config(provider):
    return NotificationConfig.query.filter_by(user_id=g.current_user.id,
                                              provider=provider).first()


@notifications_bp.route("/notify-configs", methods=["GET"])
@jwt_required
def list_notify_configs():
    configs = (NotificationConfig.query.filter_by(
        user_id=g.current_user.id).order_by(
            NotificationConfig.provider.asc()).all())
    return jsonify([item.to_dict() for item in configs])


@notifications_bp.route("/notify-configs/<provider>", methods=["GET"])
@jwt_required
def get_notify_config(provider):
    if provider not in SUPPORTED_NOTIFY_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = get_notification_config(provider)
    if config is None:
        return jsonify({"message": "Notification config not found"}), 404
    return jsonify(config.to_dict())


@notifications_bp.route("/notify-configs/<provider>", methods=["PUT"])
@jwt_required
def upsert_notify_config(provider):
    if provider not in SUPPORTED_NOTIFY_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    payload = request.get_json(silent=True) or {}
    config_payload = payload.get("config")
    if config_payload is None or not isinstance(config_payload, dict):
        return jsonify({"message": "config must be an object"}), 400

    enabled = payload.get("enabled", True)
    if not isinstance(enabled, bool):
        return jsonify({"message": "enabled must be a boolean"}), 400

    config = get_notification_config(provider)
    if config is None:
        config = NotificationConfig(provider=provider,
                                    user_id=g.current_user.id)
        db.session.add(config)
        merged_config = {}
    else:
        merged_config = dict(config.config)

    config.enabled = enabled
    for key, value in config_payload.items():
        if value in (None, ""):
            continue
        merged_config[key] = value
    config.set_config(merged_config)
    db.session.commit()
    return jsonify(config.to_dict())


@notifications_bp.route("/notify-configs/<provider>", methods=["DELETE"])
@jwt_required
def delete_notify_config(provider):
    if provider not in SUPPORTED_NOTIFY_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = get_notification_config(provider)
    if config is None:
        return jsonify({"message": "Notification config not found"}), 404

    db.session.delete(config)
    db.session.commit()
    return jsonify({"message": "Notification config deleted successfully"})


@notifications_bp.route("/notifications/process-due", methods=["POST"])
@jwt_required
def process_due_notifications():
    payload = request.get_json(silent=True) or {}
    now = payload.get("now")
    if now:
        try:
            now = parse_iso_datetime(now)
        except ValueError:
            return jsonify({"message":
                            "Invalid now format, use ISO 8601"}), 400
    result = send_due_notifications_for_user(g.current_user, now=now)
    return jsonify(result)
