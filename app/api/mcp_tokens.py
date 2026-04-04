from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import MachineToken

mcp_tokens_bp = Blueprint("mcp_tokens", __name__)

VALID_MCP_SCOPES = (
    "tasks.read",
    "tasks.write",
    "tasks.delete",
    "tasks.manage",
)


def _mask_token(token_text):
    if not token_text:
        return ""
    suffix = token_text[-4:] if len(token_text) >= 4 else token_text
    return f"ta_****{suffix}"


def _serialize_machine_token(token):
    return {
        "id": token.id,
        "name": token.name,
        "scopes": token.scopes,
        "status": token.status,
        "expires_at": token.expires_at.isoformat() if token.expires_at is not None else None,
        "last_used_at": token.last_used_at.isoformat() if token.last_used_at is not None else None,
        "created_at": token.created_at.isoformat() if token.created_at is not None else None,
        "token_masked": _mask_token(token.token_hash),
    }


def _validate_scopes(scopes):
    if not isinstance(scopes, list):
        return None, "scopes must be an array"

    cleaned = []
    seen = set()
    for item in scopes:
        if not isinstance(item, str):
            return None, "scopes must be an array of strings"
        value = item.strip()
        if not value:
            continue
        if value not in VALID_MCP_SCOPES:
            return None, "scopes contains unsupported value"
        if value not in seen:
            cleaned.append(value)
            seen.add(value)

    if not cleaned:
        return None, "at least one scope is required"
    return cleaned, None


@mcp_tokens_bp.route("/mcp/tokens", methods=["GET"])
@jwt_required
def list_mcp_tokens():
    tokens = (
        MachineToken.query.filter_by(user_id=g.current_user.id)
        .order_by(MachineToken.created_at.desc(), MachineToken.id.desc())
        .all()
    )
    return jsonify({"items": [_serialize_machine_token(item) for item in tokens]})


@mcp_tokens_bp.route("/mcp/tokens", methods=["POST"])
@jwt_required
def create_mcp_token():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name") or "").strip()
    scopes, scope_error = _validate_scopes(payload.get("scopes"))
    never_expires = payload.get("never_expires", True)

    if not name:
        return jsonify({"message": "name is required"}), 400
    if scope_error:
        return jsonify({"message": scope_error}), 400
    if never_expires is not True:
        return jsonify({"message": "only never_expires=true is supported"}), 400

    token_text, token = MachineToken.issue(
        user_id=g.current_user.id,
        name=name,
        scopes=scopes,
        expires_at=None,
    )
    db.session.add(token)
    db.session.commit()

    return jsonify({
        "token": token_text,
        "token_record": _serialize_machine_token(token),
    }), 201


@mcp_tokens_bp.route("/mcp/tokens/<int:token_id>/revoke", methods=["POST"])
@jwt_required
def revoke_mcp_token(token_id):
    token = db.session.get(MachineToken, token_id)
    if token is None:
        return jsonify({"message": "Token not found"}), 404
    if token.user_id != g.current_user.id:
        return jsonify({"message": "Forbidden"}), 403

    token.status = "revoked"
    db.session.commit()
    return jsonify({"token_record": _serialize_machine_token(token)})
