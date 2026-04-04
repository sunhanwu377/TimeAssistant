from flask import request

from app.common.time import utc_now
from app.models import MachineToken
from app.mcp.errors import McpError


def authenticate_machine_token(required_scopes=None):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise McpError("unauthorized", "Missing or invalid authorization header", 401)

    token_text = auth_header.split(" ", 1)[1].strip()
    token_hash = MachineToken.hash_token(token_text)
    token = MachineToken.query.filter_by(token_hash=token_hash).first()
    if token is None or token.status != "active":
        raise McpError("unauthorized", "Invalid machine token", 401)

    now = utc_now()
    if token.expires_at is not None and token.expires_at < now:
        raise McpError("token_expired", "Machine token has expired", 401)

    required_scopes = required_scopes or []
    token_scopes = set(token.scopes)
    missing_scopes = [scope for scope in required_scopes if scope not in token_scopes]
    if missing_scopes:
        raise McpError("forbidden", "Missing required scopes", 403)

    token.last_used_at = now
    return token
