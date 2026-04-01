from urllib.parse import urlencode

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import or_

from app.common.auth import (
    check_rate_limit,
    generate_password_reset_token,
    generate_token,
    jwt_required,
    verify_password_reset_token,
)
from app.extensions import db
from app.models import NotificationConfig, User, UserPreference
from app.services.notifications import _send_email_message
from app.services.user_preferences import DEFAULT_USER_PREFERENCE

auth_bp = Blueprint("auth", __name__)


def validate_registration_payload(payload):
    required_fields = ("username", "email", "password")
    missing = [field for field in required_fields if not payload.get(field)]
    if missing:
        return "Missing required fields: " + ", ".join(missing)
    if len(payload["password"]) < 8:
        return "Password must be at least 8 characters"
    return None


def build_password_reset_url(token):
    base_url = current_app.config["APP_BASE_URL"].rstrip("/")
    query = urlencode({
        "auth_mode": "reset",
        "reset_token": token,
    })
    return "{0}/?{1}".format(base_url, query)


def get_password_reset_email_config(user):
    config = NotificationConfig.query.filter_by(
        user_id=user.id,
        provider="email",
        enabled=True,
    ).first()
    if config is not None:
        merged = dict(config.config)
        merged["recipients"] = [user.email]
        return merged

    host = current_app.config.get("AUTH_EMAIL_HOST")
    sender = current_app.config.get("AUTH_EMAIL_SENDER")
    if not host or not sender:
        return None

    return {
        "host": host,
        "port": current_app.config["AUTH_EMAIL_PORT"],
        "username": current_app.config.get("AUTH_EMAIL_USERNAME"),
        "password": current_app.config.get("AUTH_EMAIL_PASSWORD"),
        "sender": sender,
        "recipients": [user.email],
        "use_tls": current_app.config["AUTH_EMAIL_USE_TLS"],
    }


def send_password_reset_email(user, reset_url):
    config = get_password_reset_email_config(user)
    if config is None:
        raise ValueError("Password reset email is not configured")

    title = "TimeAssistant 密码重置"
    message = (
        "你收到这封邮件，是因为有人请求重置 TimeAssistant 账号密码。\n\n"
        "请在 {0} 分钟内打开下面的链接完成重置：\n"
        "{1}\n\n"
        "如果这不是你的操作，可以忽略这封邮件。"
    ).format(
        int(current_app.config["PASSWORD_RESET_TOKEN_EXPIRES_IN"] / 60),
        reset_url,
    )
    _send_email_message(config, title, message)


@auth_bp.route("/register", methods=["POST"])
def register():
    try:
        check_rate_limit()
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 429

    payload = request.get_json(silent=True) or {}
    error = validate_registration_payload(payload)
    if error:
        return jsonify({"message": error}), 400

    if User.query.filter_by(username=payload["username"]).first():
        return jsonify({"message": "Username already exists"}), 409

    if User.query.filter_by(email=payload["email"]).first():
        return jsonify({"message": "Email already exists"}), 409

    user = User(username=payload["username"], email=payload["email"])
    user.set_password(payload["password"])
    db.session.add(user)
    db.session.flush()

    preference = UserPreference(
        user_id=user.id,
        onboarding_completed=False,
    )
    preference.set_preference(DEFAULT_USER_PREFERENCE)
    db.session.add(preference)
    db.session.commit()

    return (
        jsonify({
            "message": "User registered successfully",
            "user": user.to_dict(),
            "token": generate_token(user),
        }),
        201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    try:
        check_rate_limit()
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 429

    payload = request.get_json(silent=True) or {}
    identifier = (payload.get("email") or payload.get("username") or "").strip()
    password = payload.get("password")

    if not identifier or not password:
        return jsonify({
            "message": "Username/email and password are required"
        }), 400

    user = User.query.filter(
        or_(User.email == identifier, User.username == identifier)
    ).first()
    if user is None or not user.check_password(password):
        return jsonify({"message": "Invalid username/email or password"}), 401

    return jsonify({"token": generate_token(user), "user": user.to_dict()})


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    try:
        check_rate_limit()
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 429

    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    if not email:
        return jsonify({"message": "email is required"}), 400

    user = User.query.filter_by(email=email).first()
    if user is not None:
        token = generate_password_reset_token(user)
        send_password_reset_email(user, build_password_reset_url(token))

    return jsonify({
        "message": "如果该邮箱已注册，系统会向其发送密码重置邮件"
    })


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    try:
        check_rate_limit()
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 429

    payload = request.get_json(silent=True) or {}
    token = payload.get("token")
    new_password = payload.get("new_password")

    if not token or not new_password:
        return jsonify({"message": "token and new_password are required"}), 400
    if len(new_password) < 8:
        return jsonify({"message": "Password must be at least 8 characters"}), 400

    user = verify_password_reset_token(token)
    if user is None:
        return jsonify({"message": "Invalid or expired reset token"}), 400

    user.set_password(new_password)
    db.session.commit()
    return jsonify({"message": "Password reset successfully"})


@auth_bp.route("/change-password", methods=["POST"])
@jwt_required
def change_password():
    payload = request.get_json(silent=True) or {}
    current_password = payload.get("current_password")
    new_password = payload.get("new_password")

    if not current_password or not new_password:
        return jsonify({
            "message": "current_password and new_password are required"
        }), 400

    if not g.current_user.check_password(current_password):
        return jsonify({"message": "Current password is incorrect"}), 400

    if len(new_password) < 8:
        return jsonify({
            "message": "Password must be at least 8 characters"
        }), 400

    if current_password == new_password:
        return jsonify({
            "message": "New password must be different from current password"
        }), 400

    g.current_user.set_password(new_password)
    db.session.commit()
    return jsonify({"message": "Password updated successfully"})
