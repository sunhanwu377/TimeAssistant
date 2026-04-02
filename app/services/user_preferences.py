from datetime import timedelta

from app.models import UserPreference


DEFAULT_USER_PREFERENCE = {
    "planning_horizon_days": 3,
    "week_start_day": "monday",
    "daily_ritual_prompt_start": "08:00",
    "daily_ritual_prompt_end": "12:00",
    "evening_ritual_prompt_start": "19:00",
    "evening_ritual_prompt_end": "22:00",
    "weekday_work_morning_start": "09:00",
    "weekday_work_morning_end": "12:00",
    "weekday_work_afternoon_start": "14:00",
    "weekday_work_afternoon_end": "18:00",
    "weekday_study_start": "19:00",
    "weekday_study_end": "21:00",
    "weekend_leisure_start": "14:00",
    "weekend_leisure_end": "22:00",
    "holiday_leisure_start": "10:00",
    "holiday_leisure_end": "22:00",
    "planning_notes": "",
}

VALID_WEEK_START_DAYS = ("monday", "sunday")


def normalize_week_start_day(value):
    normalized = str(value or "").strip().lower()
    if normalized in VALID_WEEK_START_DAYS:
        return normalized
    return DEFAULT_USER_PREFERENCE["week_start_day"]


def merge_user_preference(existing=None, payload=None):
    merged = dict(DEFAULT_USER_PREFERENCE)
    merged.update(existing or {})
    if "weekday_work_start" in merged and "weekday_work_morning_start" not in merged:
        merged["weekday_work_morning_start"] = merged.get("weekday_work_start")
    if "weekday_work_end" in merged and "weekday_work_morning_end" not in merged:
        merged["weekday_work_morning_end"] = merged.get("weekday_work_end")
    for key, value in (payload or {}).items():
        if value in (None, ""):
            if key == "planning_notes":
                merged[key] = ""
            continue
        merged[key] = value
    merged["week_start_day"] = normalize_week_start_day(merged.get("week_start_day"))
    return merged


def get_user_preference_payload(user_id):
    preference = UserPreference.query.filter_by(user_id=user_id).first()
    return merge_user_preference(preference.preference if preference else {})


def get_user_week_start_day(user_id):
    return get_user_preference_payload(user_id)["week_start_day"]


def get_weekend_weekdays(week_start_day="monday"):
    normalized = normalize_week_start_day(week_start_day)
    if normalized == "sunday":
        return (4, 5)
    return (5, 6)


def get_workday_weekdays(week_start_day="monday"):
    weekend_days = set(get_weekend_weekdays(week_start_day))
    return tuple(day for day in range(7) if day not in weekend_days)


def is_weekend_for_week_start(anchor_date, week_start_day="monday"):
    return anchor_date.weekday() in get_weekend_weekdays(week_start_day)


def is_weekend_for_user(user_id, anchor_date):
    return is_weekend_for_week_start(anchor_date, get_user_week_start_day(user_id))


def get_week_start_date(anchor_date, week_start_day="monday"):
    normalized = normalize_week_start_day(week_start_day)
    weekday = anchor_date.weekday()
    offset = weekday if normalized == "monday" else (weekday + 1) % 7
    return anchor_date - timedelta(days=offset)


def get_week_end_date(anchor_date, week_start_day="monday"):
    return get_week_start_date(anchor_date, week_start_day) + timedelta(days=6)
