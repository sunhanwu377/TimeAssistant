from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import UserPreference

user_preferences_bp = Blueprint("user_preferences", __name__)

DEFAULT_PREFERENCE = {
    "planning_horizon_days": 3,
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


def _is_valid_time_text(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        return False
    hour_text, minute_text = value.split(":", 1)
    if not hour_text.isdigit() or not minute_text.isdigit():
        return False
    hour = int(hour_text)
    minute = int(minute_text)
    return 0 <= hour <= 23 and 0 <= minute <= 59


def _merge_preference(existing, payload):
    merged = dict(DEFAULT_PREFERENCE)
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
    return merged


def _validate_preference(payload):
    planning_horizon_days = payload.get("planning_horizon_days")
    if planning_horizon_days not in (1, 3, 5):
        raise ValueError("planning_horizon_days must be one of 1, 3, 5")
    for key in (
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
        preference.set_preference(DEFAULT_PREFERENCE)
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
    merged = _merge_preference(preference.preference, preference_payload)
    try:
        _validate_preference(merged)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    preference.learning_enabled = learning_enabled
    preference.set_preference(merged)
    db.session.commit()
    return jsonify(preference.to_dict())
