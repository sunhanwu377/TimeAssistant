import os

from app.version import VERSION


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config(object):
    APP_VERSION = os.getenv("APP_VERSION", VERSION)
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
    JWT_EXPIRES_IN = int(os.getenv("JWT_EXPIRES_IN", "86400"))
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "time_assistant.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False
    TESTING = False


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
