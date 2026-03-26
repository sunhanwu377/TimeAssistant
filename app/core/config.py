import os

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from app.common.time import parse_timezone
from app.core.version import VERSION

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Config(object):
    APP_VERSION = os.getenv("APP_VERSION", VERSION)
    # 默认不从环境填充，生产环境在 create_app 中统一读取。
    SECRET_KEY = None
    JWT_EXPIRES_IN = int(os.getenv("JWT_EXPIRES_IN", "86400"))
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "time_assistant.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False
    TESTING = False
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    APP_TIMEZONE = os.getenv("APP_TIMEZONE",
                             os.getenv("TIMEZONE", "+8"))
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5001")
    LOG_DIR = os.getenv("LOG_DIR", os.path.join(BASE_DIR, "instance", "logs"))
    LOG_FILE_NAME = os.getenv("LOG_FILE_NAME", "time_assistant.log")
    LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", str(5 * 1024 * 1024)))
    LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", "5"))
    PASSWORD_RESET_TOKEN_EXPIRES_IN = int(
        os.getenv("PASSWORD_RESET_TOKEN_EXPIRES_IN", "1800")
    )
    PLAN_PROPOSAL_TOKEN_EXPIRES_IN = int(
        os.getenv("PLAN_PROPOSAL_TOKEN_EXPIRES_IN", str(7 * 24 * 3600))
    )
    LLM_REQUEST_TIMEOUT_SECONDS = int(
        os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "180")
    )
    AUTH_EMAIL_HOST = os.getenv("AUTH_EMAIL_HOST", "")
    AUTH_EMAIL_PORT = int(os.getenv("AUTH_EMAIL_PORT", "587"))
    AUTH_EMAIL_USERNAME = os.getenv("AUTH_EMAIL_USERNAME", "")
    AUTH_EMAIL_PASSWORD = os.getenv("AUTH_EMAIL_PASSWORD", "")
    AUTH_EMAIL_SENDER = os.getenv("AUTH_EMAIL_SENDER", "")
    AUTH_EMAIL_USE_TLS = os.getenv("AUTH_EMAIL_USE_TLS", "true").lower() == "true"
    ENABLE_SCHEDULER = os.getenv("ENABLE_SCHEDULER", "true").lower() == "true"
    CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS",
                                     "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080")
    SCHEDULER_API_ENABLED = False
    SCHEDULER_TIMEZONE = parse_timezone(
        os.getenv("SCHEDULER_TIMEZONE", APP_TIMEZONE)
    )
    SCHEDULER_NOTIFICATION_JOB_ID = "notification_scan"
    SCHEDULER_NOTIFICATION_INTERVAL_SECONDS = int(
        os.getenv("SCHEDULER_NOTIFICATION_INTERVAL_SECONDS", "60"))
    SCHEDULER_TASK_STATUS_JOB_ID = "task_status_refresh"
    SCHEDULER_TASK_STATUS_INTERVAL_SECONDS = int(
        os.getenv("SCHEDULER_TASK_STATUS_INTERVAL_SECONDS", "60"))
    SCHEDULER_TASK_SOURCE_SYNC_JOB_ID = "task_source_auto_sync"
    SCHEDULER_TASK_SOURCE_SYNC_INTERVAL_SECONDS = int(
        os.getenv("SCHEDULER_TASK_SOURCE_SYNC_INTERVAL_SECONDS", "60"))
    SCHEDULER_PLAN_JOB_ID = "plan_delivery"
    SCHEDULER_WEEKLY_SUMMARY_JOB_ID = "weekly_summary_sunday_delivery"
    SCHEDULER_PLAN_DELIVERY_HOUR = int(
        os.getenv("SCHEDULER_PLAN_DELIVERY_HOUR", "21")
    )
    SCHEDULER_PLAN_DELIVERY_MINUTE = int(
        os.getenv("SCHEDULER_PLAN_DELIVERY_MINUTE", "0")
    )
    SCHEDULER_WEEKLY_SUMMARY_DELIVERY_HOUR = int(
        os.getenv("SCHEDULER_WEEKLY_SUMMARY_DELIVERY_HOUR", "20")
    )
    SCHEDULER_WEEKLY_SUMMARY_DELIVERY_MINUTE = int(
        os.getenv("SCHEDULER_WEEKLY_SUMMARY_DELIVERY_MINUTE", "55")
    )
    SCHEDULER_MISFIRE_GRACE_TIME = int(
        os.getenv("SCHEDULER_MISFIRE_GRACE_TIME", "300"))
    SCHEDULER_JOBSTORES = {
        "default":
        SQLAlchemyJobStore(url=SQLALCHEMY_DATABASE_URI,
                           tablename="scheduler_jobs")
    }
    SCHEDULER_JOB_DEFAULTS = {
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": SCHEDULER_MISFIRE_GRACE_TIME,
    }
    HEALTH_EXPOSE_DETAIL = os.getenv("HEALTH_EXPOSE_DETAIL",
                                     "true").lower() == "true"


class TestConfig(Config):
    TESTING = True
    LOG_LEVEL = "DEBUG"
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ENABLE_SCHEDULER = False
    LOG_DIR = os.path.join(BASE_DIR, "instance", "test_logs")
    SCHEDULER_JOBSTORES = {
        "default":
        SQLAlchemyJobStore(url=SQLALCHEMY_DATABASE_URI,
                           tablename="scheduler_jobs")
    }


class ProductionConfig(Config):
    """Production settings loaded via environment variables."""
    TESTING = False
