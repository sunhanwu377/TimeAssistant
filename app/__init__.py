import os
import time
import uuid
import psutil
import socket
from datetime import timedelta

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from app.api.auth import auth_bp
from app.api.task_lists import task_lists_bp
from app.api.notifications import notifications_bp
from app.api.subtasks import subtasks_bp
from app.api.tags import tags_bp
from app.api.tasks import tasks_bp
from app.api.llm import llm_bp
from app.api.webhooks import webhooks_bp
from app.core.logging import configure_logging
from app.core.schema import ensure_compatible_schema
from app.extensions import db
from app.services.scheduler import init_scheduler


def create_app(config_object=None):
    """Create and configure the Flask application.

    This is the single composition root for the service. It wires config,
    logging, database extensions, blueprints, schema compatibility upgrades,
    request logging hooks and the background scheduler in one place so the app
    can be booted consistently in dev, test and production.
    """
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
    app.register_blueprint(task_lists_bp, url_prefix="/api")
    app.register_blueprint(tasks_bp, url_prefix="/api")
    app.register_blueprint(subtasks_bp, url_prefix="/api")
    app.register_blueprint(llm_bp, url_prefix="/api")
    app.register_blueprint(webhooks_bp)

    @app.route("/health", methods=["GET"])
    def health():
        """Return a comprehensive health status with system metrics."""
        process = psutil.Process(os.getpid())
        
        # CPU metrics
        process_cpu_percent = process.cpu_percent(interval=0.1)
        system_cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()
        
        # Memory metrics
        process_memory_info = process.memory_info()
        system_memory = psutil.virtual_memory()
        
        # Disk metrics
        disk_usage = psutil.disk_usage("/")
        
        # System uptime
        system_boot_time = psutil.boot_time()
        uptime_seconds = time.time() - system_boot_time
        
        # Process info
        process_num_threads = process.num_threads()
        process_open_files = len(process.open_files())
        
        return jsonify({
            "status": "ok",
            "version": app.config["APP_VERSION"],
            "hostname": socket.gethostname(),
            "uptime": str(timedelta(seconds=int(uptime_seconds))),
            "uptime_seconds": int(uptime_seconds),
            "boot_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(system_boot_time)),
            "cpu": {
                "process_percent": process_cpu_percent,
                "system_percent": system_cpu_percent,
                "core_count": cpu_count,
                "frequency_mhz": round(cpu_freq.current, 2) if cpu_freq else None
            },
            "memory": {
                "process": {
                    "rss_mb": round(process_memory_info.rss / 1024 / 1024, 2),
                    "vms_mb": round(process_memory_info.vms / 1024 / 1024, 2)
                },
                "system": {
                    "total_mb": round(system_memory.total / 1024 / 1024, 2),
                    "available_mb": round(system_memory.available / 1024 / 1024, 2),
                    "used_mb": round(system_memory.used / 1024 / 1024, 2),
                    "percent_used": round(system_memory.percent, 2)
                }
            },
            "disk": {
                "total_gb": round(disk_usage.total / 1024 / 1024 / 1024, 2),
                "used_gb": round(disk_usage.used / 1024 / 1024 / 1024, 2),
                "free_gb": round(disk_usage.free / 1024 / 1024 / 1024, 2),
                "percent_used": round(disk_usage.percent, 2)
            },
            "process": {
                "pid": process.pid,
                "num_threads": process_num_threads,
                "open_files_count": process_open_files
            }
        })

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
