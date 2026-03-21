import os

from flask import Flask, jsonify
from sqlalchemy import inspect, text

from app.auth import auth_bp
from app.extensions import db
from app.notifications import notifications_bp
from app.scheduler import init_scheduler
from app.tasks import tasks_bp


def _ensure_compatible_schema():
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    if "tasks" not in tables:
        return

    columns = {column["name"] for column in inspector.get_columns("tasks")}
    ddl_statements = []

    if "reminder_at" not in columns:
        ddl_statements.append("ALTER TABLE tasks ADD COLUMN reminder_at DATETIME")
    if "start_at" not in columns:
        ddl_statements.append("ALTER TABLE tasks ADD COLUMN start_at DATETIME")
    if "is_pinned" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN is_pinned BOOLEAN NOT NULL DEFAULT 0"
        )
    if "sort_order" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0"
        )
    if "tags_raw" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN tags_raw TEXT NOT NULL DEFAULT '[]'"
        )
    if "notify_enabled" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN notify_enabled BOOLEAN NOT NULL DEFAULT 0"
        )
    if "notify_offset_minutes" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN notify_offset_minutes INTEGER NOT NULL DEFAULT 30"
        )
    if "notify_channels_raw" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN notify_channels_raw TEXT NOT NULL DEFAULT '[]'"
        )
    if "notified_at" not in columns:
        ddl_statements.append("ALTER TABLE tasks ADD COLUMN notified_at DATETIME")

    for statement in ddl_statements:
        db.session.execute(text(statement))

    if ddl_statements:
        db.session.commit()


def create_app(config_object=None):
    app = Flask(__name__)

    if config_object is None:
        app.config.from_object("app.config.Config")
    else:
        app.config.from_object(config_object)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(notifications_bp, url_prefix="/api")
    app.register_blueprint(tasks_bp, url_prefix="/api")

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "version": app.config["APP_VERSION"]})

    with app.app_context():
        db.create_all()
        _ensure_compatible_schema()

    init_scheduler(app)

    return app
