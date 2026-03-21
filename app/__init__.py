import os
import time
import uuid

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from app.api.auth import auth_bp
from app.api.notifications import notifications_bp
from app.api.tags import tags_bp
from app.api.tasks import tasks_bp
from app.api.webhooks import webhooks_bp
from app.core.logging import configure_logging
from app.core.schema import ensure_compatible_schema
from app.extensions import db
from app.services.scheduler import init_scheduler


def create_app(config_object=None):
    app = Flask(__name__)

    if config_object is None:
        app.config.from_object("app.core.config.Config")
    else:
        app.config.from_object(config_object)

    os.makedirs(app.instance_path, exist_ok=True)
    configure_logging(app)

    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(notifications_bp, url_prefix="/api")
    app.register_blueprint(tags_bp, url_prefix="/api")
    app.register_blueprint(tasks_bp, url_prefix="/api")
    app.register_blueprint(webhooks_bp)

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "version": app.config["APP_VERSION"]})

    @app.before_request
    def log_request_started():
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        g.request_started_at = time.perf_counter()

    @app.after_request
    def log_request_finished(response):
        response.headers["X-Request-ID"] = g.get("request_id", "-")
        started_at = g.get("request_started_at")
        duration_ms = 0.0
        if started_at is not None:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        app.logger.info(
            "%s %s %s %sms",
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            extra={"request_id": g.get("request_id", "-")},
        )
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc):
        if isinstance(exc, HTTPException):
            return exc
        app.logger.exception(
            "Unhandled exception during %s %s",
            request.method,
            request.path,
            extra={"request_id": g.get("request_id", "-")},
        )
        return jsonify({"message": "Internal server error"}), 500

    with app.app_context():
        db.create_all()
        ensure_compatible_schema()
        app.logger.info("Database schema initialized", extra={"request_id": "-"})

    init_scheduler(app)
    app.logger.info(
        "Application started version=%s scheduler_enabled=%s",
        app.config["APP_VERSION"],
        app.config["ENABLE_SCHEDULER"],
        extra={"request_id": "-"},
    )

    return app
