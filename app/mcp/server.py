import json
import time
import uuid

from typing import Dict

from flask import Blueprint, Response, request, stream_with_context

from app.core.version import VERSION as APP_VERSION
from app.extensions import db
from app.mcp.auth.token import authenticate_machine_token
from app.mcp.errors import McpError, build_jsonrpc_error, build_jsonrpc_result
from app.mcp.toolkit.tasks import call_tool, get_required_scopes, list_tools

mcp_bp = Blueprint("mcp", __name__)

SESSIONS: Dict[str, dict] = {}

SERVER_INFO = {
    "protocolVersion": "2024-11-05",
    "capabilities": {
        "tools": {
            "listChanged": False,
        },
    },
    "serverInfo": {
        "name": "TimeAssistant",
        "version": APP_VERSION,
    },
}


def _sse_response(data, session_id=None):
    """Wrap JSON-RPC payload in SSE format for MCP Streamable HTTP."""
    body = json.dumps(data, separators=(",", ":"))
    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    return Response(
        f"event: message\ndata: {body}\n\n",
        mimetype="text/event-stream",
        headers=headers,
    )


def _json_response(data, session_id=None):
    """Return standard JSON response."""
    headers = {}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    return Response(
        json.dumps(data),
        mimetype="application/json",
        headers=headers if headers else None,
    )


def _empty_response(status=202, session_id=None):
    headers = {}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    return Response("", status=status, headers=headers if headers else None)


def _make_response(data, session_id=None):
    """Choose SSE or JSON based on client Accept header.

    Prefers JSON when both are acceptable to avoid breaking clients
    that send 'Accept: application/json, text/event-stream'.
    """
    accept = request.headers.get("Accept", "")
    if "text/event-stream" in accept and "application/json" not in accept:
        return _sse_response(data, session_id)
    return _json_response(data, session_id)


@mcp_bp.route("/mcp/http", methods=["GET"])
def mcp_sse_endpoint():
    """SSE event stream for server-to-client messages (MCP Streamable HTTP)."""
    session_id = request.args.get("sessionId") or request.headers.get("Mcp-Session-Id", str(uuid.uuid4()))

    def event_stream():
        yield f": SSE connection established session={session_id}\n\n"
        try:
            while True:
                yield ": keepalive\n\n"
                time.sleep(30)
        except GeneratorExit:
            pass

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@mcp_bp.route("/mcp/http", methods=["DELETE"])
def mcp_session_delete():
    """Terminate MCP session (MCP Streamable HTTP)."""
    return Response("", status=200)


@mcp_bp.route("/mcp/http", methods=["POST"])
def mcp_http_endpoint():
    payload = request.get_json(silent=True) or {}
    request_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}

    if method == "initialize":
        return _make_response(build_jsonrpc_result(request_id, SERVER_INFO))

    if method == "initialized":
        return _make_response(build_jsonrpc_result(request_id, {}))

    if method == "notifications/initialized":
        return _empty_response()

    if method not in ("tools/list", "tools/call"):
        error = McpError("method_not_found", "Unsupported MCP method", 404)
        return _make_response(build_jsonrpc_error(request_id, error)), error.http_status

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
            arguments = params.get("arguments")
            output = call_tool(tool_name, arguments, token.user_id)
            result = {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(output, ensure_ascii=False, default=str),
                    }
                ],
            }

        db.session.commit()
        return _make_response(build_jsonrpc_result(request_id, result))
    except McpError as exc:
        db.session.rollback()
        return _make_response(build_jsonrpc_error(request_id, exc)), exc.http_status
