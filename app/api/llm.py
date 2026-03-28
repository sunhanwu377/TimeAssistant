from datetime import timedelta

from flask import Blueprint, Response, g, jsonify, request

from app.common.auth import jwt_required
from app.common.time import parse_iso_datetime, utc_now
from app.extensions import db
from app.models import LLMConfig, PlanProposal, TaskScheduleSuggestion, WeeklySummaryReport
from app.services.llm import (
    SUPPORTED_LLM_PROVIDERS,
    _get_planning_horizon_days_for_user,
    _serialize_weekly_summary_report,
    accept_schedule_suggestion,
    create_three_day_plan_proposal,
    generate_three_day_schedule,
    generate_weekly_summary,
    get_existing_weekly_summary,
    get_llm_config_for_user,
    get_plan_proposal_generation_state,
    reject_schedule_suggestion,
    render_plan_proposal_response_html,
    respond_to_plan_proposal_by_id,
    respond_to_plan_proposal,
    _validate_api_base,
)


llm_bp = Blueprint("llm", __name__)


def get_suggestion_or_404(suggestion_id):
    suggestion = TaskScheduleSuggestion.query.filter_by(
        id=suggestion_id, user_id=g.current_user.id
    ).first()
    if suggestion is None:
        return None, (jsonify({"message": "Suggestion not found"}), 404)
    return suggestion, None


def get_plan_proposal_or_404(proposal_id):
    proposal = PlanProposal.query.filter_by(
        id=proposal_id,
        user_id=g.current_user.id,
    ).first()
    if proposal is None:
        return None, (jsonify({"message": "Plan proposal not found"}), 404)
    return proposal, None


@llm_bp.route("/llm-config", methods=["GET"])
@jwt_required
def get_llm_config():
    config = get_llm_config_for_user(g.current_user.id)
    if config is None:
        return jsonify({"message": "LLM config not found"}), 404
    return jsonify(config.to_dict())


@llm_bp.route("/llm-config", methods=["PUT"])
@jwt_required
def upsert_llm_config():
    payload = request.get_json(silent=True) or {}
    provider = payload.get("provider", "openai_compatible")
    if provider not in SUPPORTED_LLM_PROVIDERS:
        return jsonify({"message": "Unsupported LLM provider"}), 400

    for field in ("model_name", "api_base"):
        if not payload.get(field):
            return jsonify({"message": field + " is required"}), 400

    enabled = payload.get("enabled", True)
    if not isinstance(enabled, bool):
        return jsonify({"message": "enabled must be a boolean"}), 400

    config_payload = payload.get("config", {})
    if not isinstance(config_payload, dict):
        return jsonify({"message": "config must be an object"}), 400

    config = get_llm_config_for_user(g.current_user.id)
    if config is None:
        config = LLMConfig(user_id=g.current_user.id)
        db.session.add(config)
        api_key = payload.get("api_key")
        merged_config = {}
    else:
        api_key = payload.get("api_key") or config.api_key
        merged_config = dict(config.config)

    if not api_key:
        return jsonify({"message": "api_key is required"}), 400

    try:
        _validate_api_base(payload["api_base"])
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    config.provider = provider
    config.model_name = payload["model_name"]
    config.api_base = payload["api_base"]
    config.api_key = api_key
    config.enabled = enabled
    for key, value in config_payload.items():
        if value in (None, ""):
            continue
        merged_config[key] = value
    config.set_config(merged_config)
    db.session.commit()
    return jsonify(config.to_dict())


@llm_bp.route("/llm-config", methods=["DELETE"])
@jwt_required
def delete_llm_config():
    config = get_llm_config_for_user(g.current_user.id)
    if config is None:
        return jsonify({"message": "LLM config not found"}), 404
    db.session.delete(config)
    db.session.commit()
    return jsonify({"message": "LLM config deleted successfully"})


@llm_bp.route("/llm/weekly-summary", methods=["POST"])
@jwt_required
def create_weekly_summary():
    payload = request.get_json(silent=True) or {}
    start_at = payload.get("start_at")
    end_at = payload.get("end_at")

    try:
        parsed_start_at = parse_iso_datetime(start_at) if start_at else None
        parsed_end_at = parse_iso_datetime(end_at) if end_at else None
    except ValueError:
        return jsonify({"message": "Invalid start_at or end_at format"}), 400

    try:
        result = generate_weekly_summary(
            g.current_user,
            start_at=parsed_start_at,
            end_at=parsed_end_at,
            push_notify=payload.get("push_notify", False),
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    return jsonify(result)


@llm_bp.route("/llm/weekly-summary", methods=["GET"])
@jwt_required
def get_weekly_summary():
    start_at = request.args.get("start_at")
    end_at = request.args.get("end_at")
    try:
        parsed_start_at = parse_iso_datetime(start_at) if start_at else None
        parsed_end_at = parse_iso_datetime(end_at) if end_at else None
    except ValueError:
        return jsonify({"message": "Invalid start_at or end_at format"}), 400

    result = get_existing_weekly_summary(
        g.current_user,
        start_at=parsed_start_at,
        end_at=parsed_end_at,
    )
    if result is None:
        return jsonify({"message": "Weekly summary not found"}), 404
    return jsonify(result)


@llm_bp.route("/llm/weekly-summaries", methods=["GET"])
@jwt_required
def list_weekly_summaries():
    reports = (
        WeeklySummaryReport.query.filter_by(user_id=g.current_user.id)
        .order_by(WeeklySummaryReport.start_at.desc(), WeeklySummaryReport.id.desc())
        .all()
    )
    return jsonify([_serialize_weekly_summary_report(item) for item in reports])


@llm_bp.route("/llm/schedule-suggestions/generate", methods=["POST"])
@jwt_required
def create_schedule_suggestions():
    payload = request.get_json(silent=True) or {}
    try:
        result = generate_three_day_schedule(
            g.current_user,
            push_notify=payload.get("push_notify", False),
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    return jsonify(result)


@llm_bp.route("/llm/schedule-suggestions", methods=["GET"])
@jwt_required
def list_schedule_suggestions():
    status = request.args.get("status")
    query = TaskScheduleSuggestion.query.filter_by(user_id=g.current_user.id)
    if status:
        query = query.filter_by(status=status)
    suggestions = query.order_by(
        TaskScheduleSuggestion.created_at.desc()
    ).all()
    return jsonify([item.to_dict() for item in suggestions])


@llm_bp.route("/llm/plan-proposals", methods=["GET"])
@jwt_required
def list_plan_proposals():
    status = request.args.get("status")
    query = PlanProposal.query.filter_by(user_id=g.current_user.id).filter(
        PlanProposal.status != "failed"
    )
    if status:
        query = query.filter_by(status=status)
    proposals = query.order_by(PlanProposal.created_at.desc()).all()
    return jsonify([item.to_dict(include_suggestions=True) for item in proposals])


@llm_bp.route("/llm/plan-proposals/state", methods=["GET"])
@jwt_required
def get_plan_proposals_state():
    return jsonify(get_plan_proposal_generation_state(g.current_user))


@llm_bp.route("/llm/plan-proposals/generate", methods=["POST"])
@jwt_required
def create_plan_proposal():
    payload = request.get_json(silent=True) or {}
    start_at = payload.get("start_at")
    end_at = payload.get("end_at")

    try:
        parsed_start_at = parse_iso_datetime(start_at) if start_at else utc_now()
        parsed_end_at = (
            parse_iso_datetime(end_at)
            if end_at
            else parsed_start_at + timedelta(days=max(0, _get_planning_horizon_days_for_user(g.current_user.id) - 1))
        )
    except ValueError:
        return jsonify({"message": "Invalid start_at or end_at format"}), 400

    if parsed_end_at < parsed_start_at:
        return jsonify({"message": "end_at must be after start_at"}), 400

    try:
        result = create_three_day_plan_proposal(
            g.current_user,
            window_start_at=parsed_start_at,
            window_end_at=parsed_end_at,
            delivery_kind="manual",
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    return jsonify(result)


@llm_bp.route("/llm/plan-proposals/<int:proposal_id>/accept", methods=["POST"])
@jwt_required
def accept_plan_proposal(proposal_id):
    proposal, error = get_plan_proposal_or_404(proposal_id)
    if error:
        return error
    try:
        respond_to_plan_proposal_by_id(proposal, "accept")
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(proposal.to_dict(include_suggestions=True))


@llm_bp.route("/llm/plan-proposals/<int:proposal_id>/reject", methods=["POST"])
@jwt_required
def reject_plan_proposal(proposal_id):
    proposal, error = get_plan_proposal_or_404(proposal_id)
    if error:
        return error
    payload = request.get_json(silent=True) or {}
    try:
        respond_to_plan_proposal_by_id(
            proposal,
            "reject",
            feedback=payload.get("feedback"),
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(proposal.to_dict(include_suggestions=True))


@llm_bp.route(
    "/llm/schedule-suggestions/<int:suggestion_id>/accept",
    methods=["POST"],
)
@jwt_required
def accept_suggestion(suggestion_id):
    suggestion, error = get_suggestion_or_404(suggestion_id)
    if error:
        return error
    try:
        accept_schedule_suggestion(suggestion)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(suggestion.to_dict())


@llm_bp.route(
    "/llm/schedule-suggestions/<int:suggestion_id>/reject",
    methods=["POST"],
)
@jwt_required
def reject_suggestion(suggestion_id):
    suggestion, error = get_suggestion_or_404(suggestion_id)
    if error:
        return error
    try:
        reject_schedule_suggestion(suggestion)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return jsonify(suggestion.to_dict())


@llm_bp.route("/llm/plan-proposals/respond", methods=["GET"])
def respond_plan_proposal():
    token = request.args.get("token", "").strip()
    action = request.args.get("action", "").strip().lower()
    if action not in {"accept", "reject"} or not token:
        return jsonify({"message": "token and valid action are required"}), 400

    try:
        proposal = respond_to_plan_proposal(token, action)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    return Response(
        render_plan_proposal_response_html(proposal),
        mimetype="text/html",
    )
