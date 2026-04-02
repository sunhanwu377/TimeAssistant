from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import UserPreference
from app.services.user_preferences import (
    DEFAULT_USER_PREFERENCE,
    VALID_WEEK_START_DAYS,
    merge_user_preference,
)
from app.services.tasks.recurrence import (
    realign_weekday_recurring_tasks_for_week_start_change,
)

user_preferences_bp = Blueprint("user_preferences", __name__)

def _is_valid_time_text(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        return False
    hour_text, minute_text = value.split(":", 1)
    if not hour_text.isdigit() or not minute_text.isdigit():
        return False
    hour = int(hour_text)
    minute = int(minute_text)
    return 0 <= hour <= 23 and 0 <= minute <= 59
def _validate_preference(payload):
    planning_horizon_days = payload.get("planning_horizon_days")
    if planning_horizon_days not in (1, 3, 5):
        raise ValueError("planning_horizon_days must be one of 1, 3, 5")
    if payload.get("week_start_day") not in VALID_WEEK_START_DAYS:
        raise ValueError("week_start_day must be one of monday, sunday")
    for key in (
        "daily_ritual_prompt_start",
        "daily_ritual_prompt_end",
        "evening_ritual_prompt_start",
        "evening_ritual_prompt_end",
        "weekday_work_morning_start",
        "weekday_work_morning_end",
        "weekday_work_afternoon_start",
        "weekday_work_afternoon_end",
        "weekday_study_start",
        "weekday_study_end",
        "weekend_leisure_start",
        "weekend_leisure_end",
        "holiday_leisure_start",
        "holiday_leisure_end",
    ):
        if not _is_valid_time_text(payload.get(key)):
            raise ValueError(key + " must be HH:MM")
    if not isinstance(payload.get("planning_notes", ""), str):
        raise ValueError("planning_notes must be a string")


def _get_or_create_user_preference():
    preference = UserPreference.query.filter_by(user_id=g.current_user.id).first()
    if preference is None:
        preference = UserPreference(user_id=g.current_user.id)
        preference.set_preference(DEFAULT_USER_PREFERENCE)
        preference.onboarding_completed = True
        db.session.add(preference)
        db.session.commit()
    return preference


@user_preferences_bp.route("/user-preferences", methods=["GET"])
@jwt_required
def get_user_preference():
    preference = _get_or_create_user_preference()
    return jsonify(preference.to_dict())


@user_preferences_bp.route("/user-preferences", methods=["PUT"])
@jwt_required
def upsert_user_preference():
    payload = request.get_json(silent=True) or {}
    preference_payload = payload.get("preference", {})
    if not isinstance(preference_payload, dict):
        return jsonify({"message": "preference must be an object"}), 400

    learning_enabled = payload.get("learning_enabled", False)
    if not isinstance(learning_enabled, bool):
        return jsonify({"message": "learning_enabled must be a boolean"}), 400

    preference = _get_or_create_user_preference()
    previous_week_start_day = merge_user_preference(preference.preference).get(
        "week_start_day"
    )
    merged = merge_user_preference(preference.preference, preference_payload)
    try:
        _validate_preference(merged)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    preference.learning_enabled = learning_enabled
    preference.set_preference(merged)
    realign_weekday_recurring_tasks_for_week_start_change(
        g.current_user.id,
        previous_week_start_day,
        merged.get("week_start_day"),
    )
    db.session.commit()
    return jsonify(preference.to_dict())


@user_preferences_bp.route("/user-preferences/onboarding-complete", methods=["POST"])
@jwt_required
def complete_onboarding():
    preference = _get_or_create_user_preference()
    preference.onboarding_completed = True
    db.session.commit()
    return jsonify(preference.to_dict())
