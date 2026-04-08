import os
import time
import uuid
import socket
import psutil
from datetime import timedelta

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from app.api.auth import auth_bp
from app.api.list_groups import list_groups_bp
from app.api.task_lists import task_lists_bp
from app.api.notifications import notifications_bp
from app.api.subtasks import subtasks_bp
from app.api.tags import tags_bp
from app.api.tasks import tasks_bp
from app.api.task_sources import task_sources_bp
from app.api.user_preferences import user_preferences_bp
from app.api.llm import llm_bp
from app.api.mcp_tokens import mcp_tokens_bp
from app.api.webhooks import webhooks_bp
from app.api.weekly_goals import weekly_goals_bp
from app.core.logging import configure_logging
from app.core.schema import ensure_compatible_schema
from app.extensions import db
from app.mcp import mcp_bp
from app.services.scheduler import init_scheduler


def create_app(config_object=None):
    """Create and configure the Flask application.

    This is the single composition root for the service. It wires config,
    logging, database extensions, blueprints, schema compatibility upgrades,
    request logging hooks and the background scheduler in one place so the app
    can be booted consistently in dev, test and production.
    """
    static_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "frontend_dist",
    )
    # Keep Flask's built-in static route away from Vite's `/assets/*` URLs.
    # Frontend files are served by `serve_frontend`, which supports nested paths.
    app = Flask(__name__, static_folder=static_dir, static_url_path="/static")

    if config_object is None:
        app.config.from_object("app.core.config.Config")
    else:
        app.config.from_object(config_object)

    # Enforce a non-default secret key for JWT integrity.
    if app.config.get("TESTING"):
        # Rely on config object (e.g., TestConfig) to provide secret; fall back if missing.
        if not app.config.get("SECRET_KEY"):
            app.config["SECRET_KEY"] = "test-secret"
    else:
        env_secret = os.getenv("SECRET_KEY")
        if env_secret:
            app.config["SECRET_KEY"] = env_secret
        if not app.config.get("SECRET_KEY"):
            raise RuntimeError(
                "SECRET_KEY is required and must be set via environment for security"
            )

    os.makedirs(app.instance_path, exist_ok=True)
    configure_logging(app)
    cors_origins = [
        item.strip() for item in
        (app.config.get("CORS_ALLOWED_ORIGINS") or "").split(",")
        if item.strip()
    ]
    CORS(app,
         resources={r"/api/*": {
             "origins": cors_origins or "*"
         }},
         supports_credentials=False)

    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(notifications_bp, url_prefix="/api")
    app.register_blueprint(tags_bp, url_prefix="/api")
    app.register_blueprint(list_groups_bp, url_prefix="/api")
    app.register_blueprint(task_lists_bp, url_prefix="/api")
    app.register_blueprint(tasks_bp, url_prefix="/api")
    app.register_blueprint(task_sources_bp, url_prefix="/api")
    app.register_blueprint(user_preferences_bp, url_prefix="/api")
    app.register_blueprint(subtasks_bp, url_prefix="/api")
    app.register_blueprint(llm_bp, url_prefix="/api")
    app.register_blueprint(mcp_tokens_bp, url_prefix="/api")
    app.register_blueprint(weekly_goals_bp, url_prefix="/api")
    app.register_blueprint(webhooks_bp)
    app.register_blueprint(mcp_bp)

    @app.route(
        "/api/<path:path>",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )
    def handle_unknown_api(path):
        return jsonify({"message": "Not found"}), 404

    @app.route("/health", methods=["GET"])
    def health():
        """Return health status. Detailed metrics can be disabled via config."""
        if not app.config.get("HEALTH_EXPOSE_DETAIL", True):
            return jsonify({
                "status": "ok",
                "version": app.config["APP_VERSION"],
            })

        try:
            process = psutil.Process(os.getpid())
            process_memory_info = process.memory_info()
            boot_time = psutil.boot_time()
            uptime_seconds = int(time.time() - boot_time)

            return jsonify({
                "status": "ok",
                "version": app.config["APP_VERSION"],
                "hostname": socket.gethostname(),
                "uptime": str(timedelta(seconds=uptime_seconds)),
                "uptime_seconds": uptime_seconds,
                "cpu_percent": process.cpu_percent(interval=0.1),
                "memory": {
                    "rss_mb": round(process_memory_info.rss / 1024 / 1024, 2),
                    "vms_mb": round(process_memory_info.vms / 1024 / 1024, 2)
                },
            })
        except (psutil.Error, PermissionError):
            # Fall back to placeholders if host metrics are not accessible.
            return jsonify({
                "status": "ok",
                "version": app.config["APP_VERSION"],
                "hostname": socket.gethostname(),
                "uptime": "-",
                "uptime_seconds": 0,
                "cpu_percent": 0,
                "memory": {"rss_mb": 0, "vms_mb": 0},
            })

    @app.route("/", defaults={"path": ""}, methods=["GET"])
    @app.route("/<path:path>", methods=["GET"])
    def serve_frontend(path):
        if path.startswith("api/") or path == "health":
            return jsonify({"message": "Not found"}), 404
        if not app.static_folder or not os.path.isdir(app.static_folder):
            return jsonify({"message": "Frontend assets not found"}), 404

        asset_path = os.path.join(app.static_folder, path)
        if path and os.path.exists(asset_path) and os.path.isfile(asset_path):
            return send_from_directory(app.static_folder, path)
        return send_from_directory(app.static_folder, "index.html")

    @app.before_request
    def log_request_started():
        """Attach request metadata to the Flask context."""
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        g.request_started_at = time.perf_counter()

    @app.after_request
    def log_request_finished(response):
        """Emit a structured access log and propagate the request id."""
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
        """Convert unexpected exceptions into a stable JSON 500 response."""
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
        app.logger.info("Database schema initialized",
                        extra={"request_id": "-"})

    init_scheduler(app)
    app.logger.info(
        "Application started version=%s scheduler_enabled=%s",
        app.config["APP_VERSION"],
        app.config["ENABLE_SCHEDULER"],
        extra={"request_id": "-"},
    )

    return app
