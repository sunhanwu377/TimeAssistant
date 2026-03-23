from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.common.auth import generate_token, check_rate_limit, jwt_required
from app.extensions import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


def validate_registration_payload(payload):
    required_fields = ("username", "email", "password")
    missing = [field for field in required_fields if not payload.get(field)]
    if missing:
        return "Missing required fields: " + ", ".join(missing)
    if len(payload["password"]) < 8:
        return "Password must be at least 8 characters"
    return None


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
