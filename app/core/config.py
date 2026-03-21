import os

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from app.core.version import VERSION


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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
    ENABLE_SCHEDULER = os.getenv("ENABLE_SCHEDULER", "true").lower() == "true"
    SCHEDULER_API_ENABLED = False
    SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "UTC")
    SCHEDULER_NOTIFICATION_JOB_ID = "notification_scan"
    SCHEDULER_NOTIFICATION_INTERVAL_SECONDS = int(
        os.getenv("SCHEDULER_NOTIFICATION_INTERVAL_SECONDS", "60")
    )
    SCHEDULER_MISFIRE_GRACE_TIME = int(
        os.getenv("SCHEDULER_MISFIRE_GRACE_TIME", "300")
    )
    SCHEDULER_JOBSTORES = {
        "default": SQLAlchemyJobStore(
            url=SQLALCHEMY_DATABASE_URI, tablename="scheduler_jobs"
        )
    }
    SCHEDULER_JOB_DEFAULTS = {
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": SCHEDULER_MISFIRE_GRACE_TIME,
    }


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ENABLE_SCHEDULER = False
    SCHEDULER_JOBSTORES = {
        "default": SQLAlchemyJobStore(
            url=SQLALCHEMY_DATABASE_URI, tablename="scheduler_jobs"
        )
    }
