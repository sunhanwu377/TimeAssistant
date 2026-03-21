import json
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models import NotificationConfig, Task, User
from app.utils import jwt_required, parse_iso_datetime


notifications_bp = Blueprint("notifications", __name__)

SUPPORTED_NOTIFY_PROVIDERS = (
    "email",
    "feishu",
    "dingtalk",
    "qq",
    "gotify",
    "bark",
)


def _get_notification_config(provider):
    return NotificationConfig.query.filter_by(
        user_id=g.current_user.id, provider=provider
    ).first()


def _build_task_message(task, notify_at):
    return (
        "Task reminder\n"
        "Title: {title}\n"
        "List ID: {list_id}\n"
        "Status: {status}\n"
        "Start At: {start_at}\n"
        "Due Date: {due_date}\n"
        "Notify At: {notify_at}\n"
        "Description: {description}"
    ).format(
        title=task.title,
        list_id=task.list_id,
        status=task.status,
        start_at=task.start_at.isoformat() + "Z" if task.start_at else "-",
        due_date=task.due_date.isoformat() + "Z" if task.due_date else "-",
        notify_at=notify_at.isoformat() + "Z",
        description=task.description or "-",
    )


def _json_post(url, payload, headers=None):
    body = json.dumps(payload).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    req = Request(url, data=body, headers=request_headers)
    urlopen(req, timeout=10).read()


def _send_email(task, config, message):
    host = config.get("host")
    port = config.get("port", 587)
    username = config.get("username")
    password = config.get("password")
    sender = config.get("sender") or username
    recipients = config.get("recipients") or []
    use_tls = config.get("use_tls", True)

    if not host or not sender or not recipients:
        raise ValueError("Email config requires host, sender and recipients")

    msg = MIMEText(message, "plain", "utf-8")
    msg["Subject"] = "Task reminder: {0}".format(task.title)
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)

    server = smtplib.SMTP(host, int(port), timeout=10)
    try:
        if use_tls:
            server.starttls()
        if username and password:
            server.login(username, password)
        server.sendmail(sender, recipients, msg.as_string())
    finally:
        server.quit()


def _send_feishu(config, message):
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        raise ValueError("Feishu config requires webhook_url")
    _json_post(
        webhook_url,
        {"msg_type": "text", "content": {"text": message}},
    )


def _send_dingtalk(config, message):
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        raise ValueError("DingTalk config requires webhook_url")
    _json_post(webhook_url, {"msgtype": "text", "text": {"content": message}})


def _send_qq(config, message):
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        raise ValueError("QQ config requires webhook_url")
    payload = config.get("payload", {})
    payload = payload.copy() if isinstance(payload, dict) else {}
    payload.setdefault("content", message)
    _json_post(webhook_url, payload)


def _send_gotify(task, config, message):
    base_url = (config.get("base_url") or "").rstrip("/")
    token = config.get("token")
    if not base_url or not token:
        raise ValueError("Gotify config requires base_url and token")
    _json_post(
        base_url + "/message?token=" + token,
        {
            "title": "Task reminder: {0}".format(task.title),
            "message": message,
            "priority": int(config.get("priority", 5)),
        },
    )


def _send_bark(task, config, message):
    base_url = (config.get("base_url") or "https://api.day.app").rstrip("/")
    device_key = config.get("device_key")
    if not device_key:
        raise ValueError("Bark config requires device_key")
    query = urlencode({"title": "Task reminder", "body": message})
    urlopen(base_url + "/" + device_key + "/?" + query, timeout=10).read()


def send_notification(provider, task, config, notify_at):
    message = _build_task_message(task, notify_at)
    if provider == "email":
        _send_email(task, config, message)
    elif provider == "feishu":
        _send_feishu(config, message)
    elif provider == "dingtalk":
        _send_dingtalk(config, message)
    elif provider == "qq":
        _send_qq(config, message)
    elif provider == "gotify":
        _send_gotify(task, config, message)
    elif provider == "bark":
        _send_bark(task, config, message)
    else:
        raise ValueError("Unsupported provider: {0}".format(provider))


def get_task_notify_at(task):
    return task.get_notify_at()


def send_due_notifications_for_user(user, now=None):
    now = now or datetime.utcnow()

    provider_configs = {
        item.provider: item
        for item in NotificationConfig.query.filter_by(user_id=user.id, enabled=True).all()
    }

    due_tasks = (
        Task.query.filter_by(user_id=user.id, status="pending", notify_enabled=True)
        .filter(Task.notified_at.is_(None))
        .all()
    )

    processed = []
    sent_count = 0

    for task in due_tasks:
        notify_at = get_task_notify_at(task)
        if notify_at is None or notify_at > now:
            continue

        task_result = {
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
            "sent_channels": [],
            "failed_channels": [],
            "skipped_channels": [],
        }

        channels = task.notify_channels
        for channel in channels:
            config = provider_configs.get(channel)
            if config is None:
                task_result["skipped_channels"].append(channel)
                continue

            try:
                send_notification(channel, task, config.config, notify_at)
                task_result["sent_channels"].append(channel)
                sent_count += 1
            except (HTTPError, URLError, ValueError, smtplib.SMTPException) as exc:
                task_result["failed_channels"].append(
                    {"provider": channel, "error": str(exc)}
                )

        if task_result["sent_channels"]:
            task.notified_at = now

        processed.append(task_result)

    db.session.commit()
    return {"processed": processed, "sent_count": sent_count}


def send_due_notifications_for_all_users(now=None):
    now = now or datetime.utcnow()
    users = User.query.all()

    sent_count = 0
    processed = []
    for user in users:
        result = send_due_notifications_for_user(user, now=now)
        sent_count += result["sent_count"]
        processed.extend(result["processed"])

    return {"processed": processed, "sent_count": sent_count}


@notifications_bp.route("/notify-configs", methods=["GET"])
@jwt_required
def list_notify_configs():
    configs = (
        NotificationConfig.query.filter_by(user_id=g.current_user.id)
        .order_by(NotificationConfig.provider.asc())
        .all()
    )
    return jsonify([item.to_dict() for item in configs])


@notifications_bp.route("/notify-configs/<provider>", methods=["GET"])
@jwt_required
def get_notify_config(provider):
    if provider not in SUPPORTED_NOTIFY_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = _get_notification_config(provider)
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

    config = _get_notification_config(provider)
    if config is None:
        config = NotificationConfig(provider=provider, user_id=g.current_user.id)
        db.session.add(config)

    config.enabled = enabled
    config.set_config(config_payload)
    db.session.commit()
    return jsonify(config.to_dict())


@notifications_bp.route("/notify-configs/<provider>", methods=["DELETE"])
@jwt_required
def delete_notify_config(provider):
    if provider not in SUPPORTED_NOTIFY_PROVIDERS:
        return jsonify({"message": "Unsupported provider"}), 400

    config = _get_notification_config(provider)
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
            return jsonify({"message": "Invalid now format, use ISO 8601"}), 400
    result = send_due_notifications_for_user(g.current_user, now=now)
    return jsonify(result)
