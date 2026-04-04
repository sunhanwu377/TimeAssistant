from flask import Blueprint, jsonify, request

from app.extensions import db
from app.mcp.auth.token import authenticate_machine_token
from app.mcp.errors import McpError, build_jsonrpc_error, build_jsonrpc_result
from app.mcp.toolkit.tasks import call_tool, get_required_scopes, list_tools

mcp_bp = Blueprint("mcp", __name__)


@mcp_bp.route("/mcp/http", methods=["POST"])
def mcp_http_endpoint():
    payload = request.get_json(silent=True) or {}
    request_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}

    if method not in ("tools/list", "tools/call"):
        error = McpError("method_not_found", "Unsupported MCP method", 404)
        return jsonify(build_jsonrpc_error(request_id, error)), error.http_status

    try:
        required_scopes = []
        if method == "tools/call":
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or not tool_name:
                raise McpError("bad_request", "params.name is required", 400)
            required_scopes = get_required_scopes(tool_name)

        token = authenticate_machine_token(required_scopes=required_scopes)

        if method == "tools/list":
            result = {"tools": list_tools()}
        else:
            tool_name = params.get("name")
            arguments = params.get("arguments") or {}
            output = call_tool(tool_name, arguments, token.user_id)
            result = {
                "tool_name": tool_name,
                "output": output,
            }

        db.session.commit()
        return jsonify(build_jsonrpc_result(request_id, result))
    except McpError as exc:
        db.session.rollback()
        return jsonify(build_jsonrpc_error(request_id, exc)), exc.http_status
