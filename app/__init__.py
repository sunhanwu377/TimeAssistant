import os

from flask import Flask, jsonify

from app.api.auth import auth_bp
from app.api.notifications import notifications_bp
from app.api.tags import tags_bp
from app.api.tasks import tasks_bp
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

    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(notifications_bp, url_prefix="/api")
    app.register_blueprint(tags_bp, url_prefix="/api")
    app.register_blueprint(tasks_bp, url_prefix="/api")

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "version": app.config["APP_VERSION"]})

    with app.app_context():
        db.create_all()
        ensure_compatible_schema()

    init_scheduler(app)

    return app
