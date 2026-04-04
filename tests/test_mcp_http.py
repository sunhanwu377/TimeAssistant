from datetime import timedelta

from app.common.time import utc_now
from app.extensions import db
from app.models import MachineToken


def _build_mcp_headers(app, user_id, scopes):
    with app.app_context():
        token_text, token = MachineToken.issue(
            user_id=user_id,
            name="test-agent",
            scopes=scopes,
            expires_at=utc_now() + timedelta(hours=1),
        )
        db.session.add(token)
        db.session.commit()
    return {"Authorization": f"Bearer {token_text}"}


def _call_mcp(client, headers, method, params, request_id="1"):
    return client.post(
        "/mcp/http",
        json={
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params,
        },
        headers=headers,
    )


def test_mcp_tools_list_requires_valid_machine_token(client):
    response = _call_mcp(client, headers={}, method="tools/list", params={})

    assert response.status_code == 401
    payload = response.get_json()
    assert payload["error"]["data"]["code"] == "unauthorized"


def test_mcp_tools_list_returns_registered_task_tools(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    response = _call_mcp(client, headers=headers, method="tools/list", params={})

    assert response.status_code == 200
    payload = response.get_json()
    tool_names = [item["name"] for item in payload["result"]["tools"]]
    assert "tasks.list" in tool_names
    assert "tasks.create" in tool_names


def test_mcp_tools_call_rejects_missing_scope(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.create",
            "arguments": {
                "title": "Write from MCP",
                "list_id": default_list,
            },
        },
    )

    assert response.status_code == 403
    payload = response.get_json()
    assert payload["error"]["data"]["code"] == "forbidden"


def test_mcp_task_lifecycle_tools(client, app, user, default_list):
    headers = _build_mcp_headers(
        app,
        user,
        ["tasks.read", "tasks.write", "tasks.delete", "tasks.manage"],
    )

    create_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.create",
            "arguments": {
                "title": "From MCP",
                "list_id": default_list,
            },
        },
    )
    assert create_response.status_code == 200
    created = create_response.get_json()["result"]["output"]
    task_id = created["id"]

    get_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.get", "arguments": {"task_id": task_id}},
    )
    assert get_response.status_code == 200
    assert get_response.get_json()["result"]["output"]["id"] == task_id

    update_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.update",
            "arguments": {
                "task_id": task_id,
                "patch": {"title": "From MCP Updated"},
            },
        },
    )
    assert update_response.status_code == 200
    assert update_response.get_json()["result"]["output"]["title"] == "From MCP Updated"

    complete_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.complete", "arguments": {"task_id": task_id}},
    )
    assert complete_response.status_code == 200
    assert complete_response.get_json()["result"]["output"]["task"]["status"] == "completed"

    reopen_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.reopen", "arguments": {"task_id": task_id}},
    )
    assert reopen_response.status_code == 200
    assert reopen_response.get_json()["result"]["output"]["status"] in {
        "pending",
        "not_started",
        "in_progress",
    }

    delete_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.delete", "arguments": {"task_id": task_id}},
    )
    assert delete_response.status_code == 200
    assert delete_response.get_json()["result"]["output"]["message"] == "Task deleted successfully"

    get_missing_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.get", "arguments": {"task_id": task_id}},
        request_id="2",
    )
    assert get_missing_response.status_code == 404
    assert get_missing_response.get_json()["error"]["data"]["code"] == "task_not_found"


def test_revoked_machine_token_cannot_access_mcp_tools(client, app, user, auth_headers):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    first_response = _call_mcp(client, headers=headers, method="tools/list", params={})
    assert first_response.status_code == 200

    list_response = client.get("/api/mcp/tokens", headers=auth_headers)
    assert list_response.status_code == 200
    token_id = list_response.get_json()["items"][0]["id"]

    revoke_response = client.post(f"/api/mcp/tokens/{token_id}/revoke", headers=auth_headers)
    assert revoke_response.status_code == 200

    second_response = _call_mcp(client, headers=headers, method="tools/list", params={}, request_id="revoked")
    assert second_response.status_code == 401
    assert second_response.get_json()["error"]["data"]["code"] == "unauthorized"


def test_mcp_accepts_standard_initialized_notification(client):
    response = client.post(
        "/mcp/http",
        json={
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {},
        },
    )

    assert response.status_code == 202
    assert response.get_data(as_text=True) == ""
