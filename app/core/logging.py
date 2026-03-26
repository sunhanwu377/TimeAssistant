import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler

from app.common.time import parse_timezone


class RequestContextFilter(logging.Filter):
    def filter(self, record):
        if not hasattr(record, "request_id"):
            record.request_id = "-"
        return True


class AppTimezoneFormatter(logging.Formatter):
    def __init__(self, fmt=None, datefmt=None, timezone_name=None):
        super().__init__(fmt=fmt, datefmt=datefmt)
        self.timezone_name = timezone_name
        self.timezone = parse_timezone(timezone_name)

    def formatTime(self, record, datefmt=None):
        dt = datetime.fromtimestamp(record.created, tz=self.timezone)
        if datefmt:
            return dt.strftime(datefmt)
        return dt.isoformat(timespec="milliseconds")


def configure_logging(app):
    log_level_name = app.config.get("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)
    log_dir = app.config["LOG_DIR"]
    os.makedirs(log_dir, exist_ok=True)

    formatter = AppTimezoneFormatter(
        "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s",
        timezone_name=app.config.get("APP_TIMEZONE"),
    )
    context_filter = RequestContextFilter()

    app.logger.handlers = []
    app.logger.setLevel(log_level)
    app.logger.propagate = False

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(context_filter)
    app.logger.addHandler(stream_handler)

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, app.config["LOG_FILE_NAME"]),
        maxBytes=app.config["LOG_MAX_BYTES"],
        backupCount=app.config["LOG_BACKUP_COUNT"],
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(context_filter)
    app.logger.addHandler(file_handler)

    root_logger = logging.getLogger()
    root_logger.handlers = []
    root_logger.setLevel(log_level)
    root_logger.addHandler(stream_handler)
    root_logger.addHandler(file_handler)

    werkzeug_logger = logging.getLogger("werkzeug")
    werkzeug_logger.handlers = []
    werkzeug_logger.setLevel(log_level)
    werkzeug_logger.propagate = False
    werkzeug_logger.addHandler(stream_handler)
    werkzeug_logger.addHandler(file_handler)
