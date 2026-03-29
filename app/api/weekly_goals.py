from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.common.time import local_date, utc_now
from app.extensions import db
from app.models import WeeklyGoal
from app.services.user_preferences import (
    get_user_week_start_day,
    get_week_end_date,
    get_week_start_date,
)

weekly_goals_bp = Blueprint("weekly_goals", __name__)

VALID_WEEKLY_GOAL_STATUSES = ("active", "completed", "archived")


def _resolve_week_window_for_user(user_id, anchor_date=None):
    date_value = anchor_date or local_date(utc_now())
    week_start_day = get_user_week_start_day(user_id)
    start_date = get_week_start_date(date_value, week_start_day)
    end_date = get_week_end_date(date_value, week_start_day)
    return start_date, end_date


def _parse_sort_order(value):
    try:
        normalized = int(value)
    except (TypeError, ValueError):
        raise ValueError("sort_order must be an integer")
    if normalized < 0:
        raise ValueError("sort_order must be greater than or equal to 0")
    return normalized


def _get_next_sort_order(user_id, week_start_date, week_end_date):
    latest_goal = (
        WeeklyGoal.query.filter_by(
            user_id=user_id,
            week_start_date=week_start_date,
            week_end_date=week_end_date,
        )
        .order_by(WeeklyGoal.sort_order.desc(), WeeklyGoal.id.desc())
        .first()
    )
    return 0 if latest_goal is None else int(latest_goal.sort_order or 0) + 1


def _serialize_goal(goal):
    payload = goal.to_dict(include_counts=True)
    payload["tasks"] = [
        task.to_dict()
        for task in sorted(
            goal.tasks,
            key=lambda item: (item.status == "completed", item.sort_order, item.id),
        )
    ]
    return payload


def _get_goal_or_404(goal_id):
    goal = WeeklyGoal.query.filter_by(id=goal_id, user_id=g.current_user.id).first()
    if goal is None:
        return None, (jsonify({"message": "Weekly goal not found"}), 404)
    return goal, None


def _apply_goal_payload(goal, payload, partial=True):
    if not partial and not str(payload.get("title") or "").strip():
        return "title is required"

    if "title" in payload:
        title = str(payload.get("title") or "").strip()
        if not title:
            return "title is required"
        goal.title = title

    if "description" in payload:
        description = payload.get("description")
        goal.description = str(description).strip() if description not in (None, "") else None

    if "status" in payload:
        status = str(payload.get("status") or "").strip().lower()
        if status not in VALID_WEEKLY_GOAL_STATUSES:
            return "status must be one of: active, completed, archived"
        goal.status = status

    if "sort_order" in payload:
        try:
            goal.sort_order = _parse_sort_order(payload.get("sort_order"))
        except ValueError as exc:
            return str(exc)

    return None


@weekly_goals_bp.route("/weekly-goals", methods=["GET"])
@jwt_required
def list_weekly_goals():
    current_only = request.args.get("current") in ("1", "true", "yes")
    query = WeeklyGoal.query.filter_by(user_id=g.current_user.id)
    if current_only:
        week_start_date, week_end_date = _resolve_week_window_for_user(g.current_user.id)
        query = query.filter_by(
            week_start_date=week_start_date,
            week_end_date=week_end_date,
        )
    goals = query.order_by(
        WeeklyGoal.week_start_date.desc(),
        WeeklyGoal.sort_order.asc(),
        WeeklyGoal.id.asc(),
    ).all()
    return jsonify([_serialize_goal(goal) for goal in goals])


@weekly_goals_bp.route("/weekly-goals/current", methods=["GET"])
@jwt_required
def list_current_weekly_goals():
    week_start_date, week_end_date = _resolve_week_window_for_user(g.current_user.id)
    goals = (
        WeeklyGoal.query.filter_by(
            user_id=g.current_user.id,
            week_start_date=week_start_date,
            week_end_date=week_end_date,
        )
        .order_by(WeeklyGoal.sort_order.asc(), WeeklyGoal.id.asc())
        .all()
    )
    return jsonify(
        {
            "week_start_date": week_start_date.isoformat(),
            "week_end_date": week_end_date.isoformat(),
            "items": [_serialize_goal(goal) for goal in goals],
        }
    )


@weekly_goals_bp.route("/weekly-goals", methods=["POST"])
@jwt_required
def create_weekly_goal():
    payload = request.get_json(silent=True) or {}
    week_start_date, week_end_date = _resolve_week_window_for_user(g.current_user.id)
    goal = WeeklyGoal(
        user_id=g.current_user.id,
        week_start_date=week_start_date,
        week_end_date=week_end_date,
        sort_order=_get_next_sort_order(
            g.current_user.id,
            week_start_date,
            week_end_date,
        ),
    )
    error = _apply_goal_payload(goal, payload, partial=False)
    if error:
        return jsonify({"message": error}), 400
    db.session.add(goal)
    db.session.commit()
    return jsonify(_serialize_goal(goal)), 201


@weekly_goals_bp.route("/weekly-goals/<int:goal_id>", methods=["GET"])
@jwt_required
def get_weekly_goal(goal_id):
    goal, error_response = _get_goal_or_404(goal_id)
    if error_response:
        return error_response
    return jsonify(_serialize_goal(goal))


@weekly_goals_bp.route("/weekly-goals/<int:goal_id>", methods=["PATCH"])
@jwt_required
def update_weekly_goal(goal_id):
    goal, error_response = _get_goal_or_404(goal_id)
    if error_response:
        return error_response
    payload = request.get_json(silent=True) or {}
    error = _apply_goal_payload(goal, payload, partial=True)
    if error:
        return jsonify({"message": error}), 400
    db.session.commit()
    return jsonify(_serialize_goal(goal))


@weekly_goals_bp.route("/weekly-goals/<int:goal_id>", methods=["DELETE"])
@jwt_required
def delete_weekly_goal(goal_id):
    goal, error_response = _get_goal_or_404(goal_id)
    if error_response:
        return error_response
    for task in goal.tasks:
        task.weekly_goal_id = None
    db.session.delete(goal)
    db.session.commit()
    return jsonify({"message": "Weekly goal deleted successfully"})
