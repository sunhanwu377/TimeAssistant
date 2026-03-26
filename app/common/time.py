import os
import re
from datetime import datetime, timezone

from dateutil import parser, tz

from flask import current_app, has_app_context

DEFAULT_TIMEZONE = "Asia/Shanghai"
TIMEZONE_OFFSET_PATTERN = re.compile(
    r"^(?:UTC)?(?P<sign>[+-])(?P<hours>\d{1,2})(?::?(?P<minutes>\d{2}))?$",
    re.IGNORECASE,
)


def _normalize_timezone_name(value):
    return str(value or "").strip()


def parse_timezone(value):
    normalized = _normalize_timezone_name(value)
    if not normalized:
        normalized = DEFAULT_TIMEZONE

    resolved = tz.gettz(normalized)
    if resolved is not None:
        return resolved

    match = TIMEZONE_OFFSET_PATTERN.match(normalized)
    if not match:
        raise ValueError("Invalid timezone: {0}".format(normalized))

    hours = int(match.group("hours"))
    minutes = int(match.group("minutes") or "0")
    if hours > 14 or minutes > 59:
        raise ValueError("Invalid timezone: {0}".format(normalized))

    total_minutes = hours * 60 + minutes
    if match.group("sign") == "-":
        total_minutes = -total_minutes

    sign = "+" if total_minutes >= 0 else "-"
    abs_minutes = abs(total_minutes)
    offset_name = "UTC{0}{1:02d}:{2:02d}".format(
        sign,
        abs_minutes // 60,
        abs_minutes % 60,
    )
    return tz.tzoffset(offset_name, total_minutes * 60)


def get_app_timezone_name():
    if has_app_context():
        return current_app.config.get("APP_TIMEZONE", DEFAULT_TIMEZONE)
    return (
        os.getenv("APP_TIMEZONE")
        or os.getenv("TIMEZONE")
        or os.getenv("TZ")
        or DEFAULT_TIMEZONE
    )


def get_app_timezone():
    return parse_timezone(get_app_timezone_name())


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_utc_naive(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=get_app_timezone()).astimezone(
            timezone.utc
        ).replace(tzinfo=None)
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def to_local_datetime(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(get_app_timezone())


def local_now():
    return to_local_datetime(utc_now())


def local_now_naive():
    return local_now().replace(tzinfo=None)


def local_date(value):
    localized = to_local_datetime(value)
    return localized.date() if localized else None


def serialize_datetime(value):
    localized = to_local_datetime(value)
    if localized is None:
        return None
    return localized.isoformat(timespec="seconds")


def serialize_local_datetime(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=get_app_timezone())
    else:
        value = value.astimezone(get_app_timezone())
    return value.isoformat(timespec="seconds")


def parse_iso_datetime(value):
    if value is None:
        return None
    normalized = value.strip()
    try:
        parsed = parser.isoparse(normalized)
    except (AttributeError, ValueError, TypeError):
        formats = ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M")
        for fmt in formats:
            try:
                parsed = datetime.strptime(normalized, fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError("Invalid datetime format")
    return to_utc_naive(parsed)
