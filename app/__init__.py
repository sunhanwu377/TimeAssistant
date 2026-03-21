import os

from flask import Flask, jsonify

from app.auth import auth_bp
from app.extensions import db
from app.tasks import tasks_bp


def create_app(config_object=None):
    app = Flask(__name__)

    if config_object is None:
        app.config.from_object("app.config.Config")
    else:
        app.config.from_object(config_object)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(tasks_bp, url_prefix="/api")

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "version": app.config["APP_VERSION"]})

    with app.app_context():
        db.create_all()

    return app
