from datetime import timedelta

from app.common.time import utc_now
from app.extensions import db
from app.models import MachineToken, Task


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


def test_mcp_tools_list_returns_expanded_task_domain_tools(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    response = _call_mcp(client, headers=headers, method="tools/list", params={})

    assert response.status_code == 200
    tools = response.get_json()["result"]["tools"]
    tool_names = [item["name"] for item in tools]
    assert "tasks.calendar" in tool_names
    assert "tasks.daily_capacity" in tool_names
    assert "tasks.today" in tool_names
    assert "tasks.daily_ritual.get" in tool_names
    assert "tasks.daily_ritual.save" in tool_names
    assert "tasks.daily_ritual.complete" in tool_names
    assert "tasks.daily_ritual.drift_complete" in tool_names
    assert "tasks.postpone" in tool_names

    calendar_tool = next(item for item in tools if item["name"] == "tasks.calendar")
    assert (
        calendar_tool["inputSchema"]["properties"]["include_unscheduled"]["type"] == "string"
    )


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


def test_mcp_tasks_list_supports_paginated_filters(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read"])
    base_time = utc_now().replace(hour=9, minute=0, second=0, microsecond=0)

    with app.app_context():
        db.session.add_all(
            [
                Task(
                    user_id=user,
                    list_id=default_list,
                    title="Pinned MCP task",
                    status="pending",
                    is_pinned=True,
                    sort_order=0,
                    due_date=base_time + timedelta(hours=1),
                ),
                Task(
                    user_id=user,
                    list_id=default_list,
                    title="Pinned MCP follow-up",
                    status="pending",
                    is_pinned=True,
                    sort_order=1,
                    due_date=base_time + timedelta(hours=2),
                ),
                Task(
                    user_id=user,
                    list_id=default_list,
                    title="Unpinned MCP task",
                    status="pending",
                    is_pinned=False,
                    sort_order=2,
                    due_date=base_time + timedelta(hours=3),
                ),
            ]
        )
        db.session.commit()

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.list",
            "arguments": {
                "q": "MCP",
                "pinned": "true",
                "paginate": True,
                "page": 1,
                "page_size": 1,
            },
        },
    )

    assert response.status_code == 200
    output = response.get_json()["result"]["output"]
    assert [item["title"] for item in output["items"]] == ["Pinned MCP task"]
    assert output["pagination"] == {
        "page": 1,
        "page_size": 1,
        "total": 2,
        "has_more": True,
    }
    assert output["stats"]["pending_count"] == 3
    assert output["stats"]["active_count"] == 3
    assert output["stats"]["completed_count"] == 0


def test_mcp_readonly_task_views_work_with_tasks_read_scope(
    client, app, user, default_list
):
    headers = _build_mcp_headers(app, user, ["tasks.read"])
    target_date = utc_now().date().isoformat()

    with app.app_context():
        db.session.add(
            Task(
                user_id=user,
                list_id=default_list,
                title="MCP scheduled focus",
                start_at=utc_now().replace(hour=9, minute=0, second=0, microsecond=0),
                due_date=utc_now().replace(hour=10, minute=0, second=0, microsecond=0),
                estimated_duration_minutes=60,
            )
        )
        db.session.commit()

    calendar_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.calendar",
            "arguments": {
                "view": "week",
                "date": target_date,
                "include_unscheduled": "false",
            },
        },
    )
    assert calendar_response.status_code == 200
    calendar_output = calendar_response.get_json()["result"]["output"]
    assert calendar_output["view"] == "week"
    assert calendar_output["summary"]["scheduled_task_count"] == 1
    assert any(
        task["title"] == "MCP scheduled focus"
        for day in calendar_output["days"]
        for task in day["tasks"]
    )

    capacity_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_capacity",
            "arguments": {"date": target_date},
        },
    )
    assert capacity_response.status_code == 200
    capacity_output = capacity_response.get_json()["result"]["output"]
    assert capacity_output["date"] == target_date
    assert capacity_output["scheduled_task_count"] == 1

    today_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.today",
            "arguments": {"date": target_date},
        },
    )
    assert today_response.status_code == 200
    today_output = today_response.get_json()["result"]["output"]
    assert today_output["date"] == target_date
    assert [item["title"] for item in today_output["pending_tasks"]] == [
        "MCP scheduled focus"
    ]

    ritual_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.get",
            "arguments": {"date": target_date, "mode": "morning"},
        },
    )
    assert ritual_response.status_code == 200
    ritual_output = ritual_response.get_json()["result"]["output"]
    assert ritual_output["plan_date"] == target_date
    assert ritual_output["mode"] == "morning"
    assert any(
        item["title"] == "MCP scheduled focus"
        for item in ritual_output["candidate_tasks"]
    )


def test_mcp_task_readonly_tools_reject_non_string_date_inputs(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    cases = [
        ("tasks.list", {"due_before": {"date": "2026-01-01"}}),
        ("tasks.calendar", {"view": "week", "date": {"date": "2026-01-01"}}),
        ("tasks.daily_capacity", {"date": {"date": "2026-01-01"}}),
        ("tasks.today", {"date": {"date": "2026-01-01"}}),
        (
            "tasks.daily_ritual.get",
            {"date": {"date": "2026-01-01"}, "mode": "morning"},
        ),
    ]

    for index, (tool_name, arguments) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
            request_id=f"bad-date-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_tasks_list_rejects_boolean_integer_like_arguments(
    client, app, user, default_list
):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    cases = [
        {"page": True},
        {"page_size": False, "paginate": True},
        {"recent_days": True},
        {"exclude_recent_days": False},
        {"list_ids": [default_list, True]},
    ]

    for index, arguments in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": "tasks.list", "arguments": arguments},
            request_id=f"bad-int-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_task_readonly_tools_reject_malformed_list_id_arguments(
    client, app, user
):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    cases = [
        ("tasks.list", {"list_id": True}),
        ("tasks.list", {"list_id": 1.5}),
        ("tasks.calendar", {"view": "week", "list_id": False}),
        ("tasks.calendar", {"view": "week", "list_id": 2.5}),
    ]

    for index, (tool_name, arguments) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
            request_id=f"bad-list-id-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_tasks_calendar_rejects_non_string_view_argument(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.calendar",
            "arguments": {"view": {"value": "week"}},
        },
        request_id="bad-view",
    )

    assert response.status_code == 400
    payload = response.get_json()
    assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_task_readonly_tools_reject_non_string_filter_inputs(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    cases = [
        ("tasks.list", {"status": {"value": "pending"}}),
        ("tasks.list", {"q": {"value": "focus"}}),
        ("tasks.list", {"tag": {"value": "deep-work"}}),
        ("tasks.list", {"notify_channel": {"value": "email"}}),
        ("tasks.calendar", {"view": "week", "status": {"value": "pending"}}),
        ("tasks.calendar", {"view": "week", "tag": {"value": "deep-work"}}),
    ]

    for index, (tool_name, arguments) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
            request_id=f"bad-filter-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_task_manage_tools_support_ritual_and_postpone_flows(
    client, app, user, default_list
):
    headers = _build_mcp_headers(app, user, ["tasks.read", "tasks.write", "tasks.manage"])
    postpone_due_date = (
        utc_now() + timedelta(days=1)
    ).replace(hour=18, minute=0, second=0, microsecond=0)

    with app.app_context():
        carryover_task = Task(
            user_id=user,
            list_id=default_list,
            title="Carryover MCP task",
            status="pending",
            priority="high",
            due_date=utc_now().replace(year=2026, month=3, day=26, hour=17, minute=0, second=0, microsecond=0),
        )
        today_task = Task(
            user_id=user,
            list_id=default_list,
            title="Today MCP task",
            status="pending",
            priority="high",
            due_date=utc_now().replace(year=2026, month=3, day=27, hour=15, minute=0, second=0, microsecond=0),
        )
        inbox_task = Task(
            user_id=user,
            list_id=default_list,
            title="Inbox MCP task",
            status="pending",
            priority="medium",
        )
        postpone_task = Task(
            user_id=user,
            list_id=default_list,
            title="Postpone via MCP",
            status="pending",
        )
        db.session.add_all([carryover_task, today_task, inbox_task, postpone_task])
        db.session.commit()

        carryover_task_id = carryover_task.id
        today_task_id = today_task.id
        inbox_task_id = inbox_task.id
        postpone_task_id = postpone_task.id

    save_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.save",
            "arguments": {
                "date": "2026-03-27",
                "top3_task_ids": [today_task_id],
                "committed_task_ids": [today_task_id],
                "candidate_task_ids": [today_task_id, carryover_task_id, inbox_task_id],
            },
        },
    )

    assert save_response.status_code == 200
    save_output = save_response.get_json()["result"]["output"]
    assert save_output["status"] == "draft"
    assert save_output["run"]["status"] == "draft"
    assert [item["id"] for item in save_output["top3_tasks"]] == [today_task_id]

    complete_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.complete",
            "arguments": {
                "date": "2026-03-27",
                "top3_task_ids": [today_task_id, carryover_task_id],
                "committed_task_ids": [today_task_id, carryover_task_id],
                "candidate_task_ids": [today_task_id, carryover_task_id, inbox_task_id],
                "carryover_decisions": [
                    {
                        "task_id": carryover_task_id,
                        "decision_type": "defer",
                        "target_date": "2026-03-28",
                    }
                ],
            },
        },
        request_id="ritual-complete",
    )

    assert complete_response.status_code == 200
    complete_output = complete_response.get_json()["result"]["output"]
    assert complete_output["status"] == "completed"
    assert complete_output["run"]["status"] == "completed"
    assert [item["id"] for item in complete_output["top3_tasks"]] == [
        today_task_id,
        carryover_task_id,
    ]

    drift_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.drift_complete",
            "arguments": {"date": "2026-03-27"},
        },
        request_id="ritual-drift",
    )

    assert drift_response.status_code == 200
    drift_output = drift_response.get_json()["result"]["output"]
    assert drift_output["run"]["drift_card_completed_at"] is not None

    postpone_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.postpone",
            "arguments": {
                "task_id": postpone_task_id,
                "due_date": postpone_due_date.isoformat(),
            },
        },
        request_id="task-postpone",
    )

    assert postpone_response.status_code == 200
    postpone_output = postpone_response.get_json()["result"]["output"]
    assert postpone_output["due_date"].startswith(postpone_due_date.date().isoformat())
    assert postpone_output["status"] == "not_started"


def test_mcp_postpone_syncs_source_backed_tasks_before_commit(
    client, app, user, default_list, monkeypatch
):
    headers = _build_mcp_headers(app, user, ["tasks.manage"])
    due_date = utc_now().replace(hour=18, minute=0, second=0, microsecond=0) + timedelta(days=2)

    with app.app_context():
        task = Task(
            user_id=user,
            list_id=default_list,
            title="Source-backed postpone",
            status="pending",
            sort_order=0,
            source_sync_mode="bidirectional",
            source_task_source_id=123,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    sync_calls = []

    def fake_sync_task_to_remote(task, operation):
        sync_calls.append((task.id, operation, task.due_date))
        return {"ok": True}

    monkeypatch.setattr(
        "app.mcp.toolkit.tasks.sync_task_to_remote",
        fake_sync_task_to_remote,
    )

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.postpone",
            "arguments": {"task_id": task_id, "due_date": due_date.isoformat()},
        },
        request_id="task-postpone-sync",
    )

    assert response.status_code == 200
    assert len(sync_calls) == 1
    assert sync_calls[0][0] == task_id
    assert sync_calls[0][1] == "update"
    assert sync_calls[0][2].date().isoformat() == due_date.date().isoformat()


def test_mcp_task_manage_tools_reject_malformed_ritual_and_postpone_inputs(
    client, app, user
):
    headers = _build_mcp_headers(app, user, ["tasks.write", "tasks.manage"])

    cases = [
        ("tasks.daily_ritual.save", {"date": {"date": "2026-03-27"}}),
        ("tasks.daily_ritual.complete", {"date": {"date": "2026-03-27"}}),
        ("tasks.daily_ritual.drift_complete", {"date": {"date": "2026-03-27"}}),
        ("tasks.postpone", {"task_id": True, "due_date": "2026-03-28T18:00:00"}),
        ("tasks.postpone", {"task_id": 1, "due_date": {"date": "2026-03-28T18:00:00"}}),
    ]

    for index, (tool_name, arguments) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
            request_id=f"bad-manage-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_daily_ritual_tools_reject_malformed_payload_fields(
    client, app, user, default_list
):
    headers = _build_mcp_headers(app, user, ["tasks.write", "tasks.manage"])

    with app.app_context():
        task = Task(
            user_id=user,
            list_id=default_list,
            title="Ritual validation task",
            status="pending",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    cases = [
        ("tasks.daily_ritual.save", {"top3_task_ids": True}),
        ("tasks.daily_ritual.save", {"committed_task_ids": [True]}),
        ("tasks.daily_ritual.save", {"candidate_task_ids": True}),
        ("tasks.daily_ritual.save", {"task_decisions": True}),
        (
            "tasks.daily_ritual.save",
            {"task_decisions": [{"task_id": True, "decision_type": "defer"}]},
        ),
        ("tasks.daily_ritual.complete", {"carryover_decisions": True}),
        (
            "tasks.daily_ritual.complete",
            {"carryover_decisions": [{"task_id": True, "decision_type": "defer"}]},
        ),
        ("tasks.daily_ritual.complete", {"candidate_task_ids": [task_id, True]}),
        ("tasks.daily_ritual.complete", {"top3_task_ids": [task_id], "committed_task_ids": True}),
        ("tasks.daily_ritual.complete", {"mode": "evening", "tomorrow_candidate_task_ids": True}),
        (
            "tasks.daily_ritual.complete",
            {"mode": "evening", "tomorrow_top3_seed_task_ids": [task_id, True]},
        ),
    ]

    for index, (tool_name, bad_fields) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={
                "name": tool_name,
                "arguments": {
                    "date": "2026-03-27",
                    **bad_fields,
                },
            },
            request_id=f"bad-ritual-field-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"


def test_mcp_drift_complete_rejects_non_object_arguments(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.manage"])

    for index, arguments in enumerate((False, [], "2026-03-27"), start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={"name": "tasks.daily_ritual.drift_complete", "arguments": arguments},
            request_id=f"bad-drift-arguments-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"
        assert payload["error"]["message"] == "arguments must be an object"


def test_mcp_daily_ritual_tools_reject_malformed_string_fields(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.write", "tasks.manage"])

    cases = [
        ("tasks.daily_ritual.save", {"mode": True}, "mode must be a string"),
        ("tasks.daily_ritual.save", {"status": {"value": "draft"}}, "status must be a string"),
        ("tasks.daily_ritual.save", {"summary": ["note"]}, "summary must be a string"),
        (
            "tasks.daily_ritual.complete",
            {"reflection_note": ["note"]},
            "reflection_note must be a string",
        ),
        (
            "tasks.daily_ritual.complete",
            {"risk_note": {"value": "watch blockers"}},
            "risk_note must be a string",
        ),
    ]

    for index, (tool_name, bad_fields, expected_message) in enumerate(cases, start=1):
        response = _call_mcp(
            client,
            headers=headers,
            method="tools/call",
            params={
                "name": tool_name,
                "arguments": {
                    "date": "2026-03-27",
                    **bad_fields,
                },
            },
            request_id=f"bad-ritual-string-{index}",
        )

        assert response.status_code == 400
        payload = response.get_json()
        assert payload["error"]["data"]["code"] == "bad_request"
        assert payload["error"]["message"] == expected_message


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
