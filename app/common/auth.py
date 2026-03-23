from datetime import timedelta
import time
from collections import defaultdict
from functools import wraps

import jwt
from itsdangerous import BadSignature, BadTimeSignature, URLSafeTimedSerializer
from flask import current_app, g, jsonify, request

from app.common.time import utc_now
from app.extensions import db
from app.models import User


def generate_token(user):
    payload = {
        "sub":
        user.id,
        "username":
        user.username,
        "exp":
        utc_now() + timedelta(seconds=current_app.config["JWT_EXPIRES_IN"]),
    }
    return jwt.encode(payload,
                      current_app.config["SECRET_KEY"],
                      algorithm="HS256")


def _get_password_reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def generate_password_reset_token(user):
    serializer = _get_password_reset_serializer()
    return serializer.dumps(
        {
            "user_id": user.id,
            "password_hash": user.password_hash,
        },
        salt="password-reset",
    )


def verify_password_reset_token(token):
    serializer = _get_password_reset_serializer()
    max_age = current_app.config["PASSWORD_RESET_TOKEN_EXPIRES_IN"]
    try:
        payload = serializer.loads(
            token,
            salt="password-reset",
            max_age=max_age,
        )
    except (BadSignature, BadTimeSignature):
        return None

    user = db.session.get(User, payload.get("user_id"))
    if user is None:
        return None
    if payload.get("password_hash") != user.password_hash:
        return None
    return user


# Simple in-memory rate limiter (per-process) to slow brute force attempts.
_RATE_LIMIT_WINDOW_SECONDS = 300  # 5 minutes
_RATE_LIMIT_MAX_ATTEMPTS = 20
_rate_limit_buckets = defaultdict(list)


def check_rate_limit():
    """Raise ValueError if caller exceeded attempts from same IP."""
    if current_app and current_app.config.get("TESTING"):
        return
    ip = request.remote_addr or "unknown"
    now = time.time()
    bucket = _rate_limit_buckets[ip]

    # Drop stale entries
    cutoff = now - _RATE_LIMIT_WINDOW_SECONDS
    while bucket and bucket[0] < cutoff:
        bucket.pop(0)

    bucket.append(now)
    if len(bucket) > _RATE_LIMIT_MAX_ATTEMPTS:
        raise ValueError("Too many requests, slow down")


def jwt_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify(
                {"message": "Missing or invalid authorization header"}), 401

        token = auth_header.split(" ", 1)[1].strip()
        try:
            payload = jwt.decode(token,
                                 current_app.config["SECRET_KEY"],
                                 algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return jsonify({"message": "Token has expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"message": "Invalid token"}), 401

        user = db.session.get(User, payload["sub"])
        if user is None:
            return jsonify({"message": "User not found"}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper
