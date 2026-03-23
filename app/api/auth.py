from flask import Blueprint, jsonify, request

from app.common.auth import generate_token, check_rate_limit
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
    email = payload.get("email")
    password = payload.get("password")

    if not email or not password:
        return jsonify({"message": "Email and password are required"}), 400

    user = User.query.filter_by(email=email).first()
    if user is None or not user.check_password(password):
        return jsonify({"message": "Invalid email or password"}), 401

    return jsonify({"token": generate_token(user), "user": user.to_dict()})
