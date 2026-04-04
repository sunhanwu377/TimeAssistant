# MCP Task Domain Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expand HTTP MCP coverage to include the task-domain non-AI capabilities and lock down Streamable HTTP compatibility for OpenCode/Codex-style clients.

**Architecture:** Keep the existing Flask MCP server shape and extend the current task toolkit in place. Reuse task, calendar, daily-capacity, today, and daily-ritual service functions from the application layer instead of calling HTTP routes. Add only the minimum protocol-layer adjustments needed if compatibility tests expose a real issue.

**Tech Stack:** Flask, Flask-SQLAlchemy, pytest, JSON-RPC over MCP Streamable HTTP.

---

### Task 1: Expand MCP Tool Schemas And Discovery Surface

**Files:**
- Modify: `app/mcp/schemas/tasks.py`
- Modify: `app/mcp/toolkit/tasks.py`
- Test: `tests/test_mcp_http.py`

- [ ] **Step 1: Write failing tool discovery test for the expanded task-domain tool set**

```python
def test_mcp_tools_list_returns_expanded_task_domain_tools(client, app, user):
    headers = _build_mcp_headers(app, user, ["tasks.read"])

    response = _call_mcp(client, headers=headers, method="tools/list", params={})

    assert response.status_code == 200
    tool_names = [item["name"] for item in response.get_json()["result"]["tools"]]
    assert "tasks.calendar" in tool_names
    assert "tasks.daily_capacity" in tool_names
    assert "tasks.today" in tool_names
    assert "tasks.daily_ritual.get" in tool_names
    assert "tasks.daily_ritual.save" in tool_names
    assert "tasks.daily_ritual.complete" in tool_names
    assert "tasks.daily_ritual.drift_complete" in tool_names
    assert "tasks.postpone" in tool_names
```

- [ ] **Step 2: Run the targeted test to verify RED**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_tools_list_returns_expanded_task_domain_tools -q`
Expected: FAIL because the new tools are not registered yet.

- [ ] **Step 3: Extend input schemas and register the new tool definitions**

```python
TOOL_SCHEMAS = {
    "tasks.list": {
        "type": "object",
        "properties": {
            "list_id": {"type": "integer"},
            "list_ids": {"type": "array", "items": {"type": "integer"}},
            "status": {"type": "string"},
            "priority": {"type": "string"},
            "q": {"type": "string"},
            "tag": {"type": "string"},
            "pinned": {"type": "string"},
            "due_before": {"type": "string"},
            "due_after": {"type": "string"},
            "reminder_before": {"type": "string"},
            "notify_enabled": {"type": "string"},
            "notify_channel": {"type": "string"},
            "time_field": {"type": "string"},
            "time_from": {"type": "string"},
            "time_to": {"type": "string"},
            "recent_days": {"type": "integer", "minimum": 0},
            "exclude_recent_days": {"type": "integer", "minimum": 0},
            "paginate": {"type": "boolean"},
            "page": {"type": "integer", "minimum": 1},
            "page_size": {"type": "integer", "minimum": 1, "maximum": 500},
        },
        "additionalProperties": False,
    },
    "tasks.calendar": {
        "type": "object",
        "properties": {
            "view": {"type": "string"},
            "date": {"type": "string"},
            "include_unscheduled": {"type": "string"},
            "list_id": {"type": "integer"},
            "status": {"type": "string"},
            "priority": {"type": "string"},
            "tag": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.daily_capacity": {
        "type": "object",
        "properties": {"date": {"type": "string"}},
        "additionalProperties": False,
    },
    "tasks.today": {
        "type": "object",
        "properties": {"date": {"type": "string"}},
        "additionalProperties": False,
    },
}

TOOL_DEFINITIONS += [
    {"name": "tasks.calendar", "description": "Get task calendar view", "inputSchema": TOOL_SCHEMAS["tasks.calendar"]},
    {"name": "tasks.daily_capacity", "description": "Get daily capacity view", "inputSchema": TOOL_SCHEMAS["tasks.daily_capacity"]},
    {"name": "tasks.today", "description": "Get today overview", "inputSchema": TOOL_SCHEMAS["tasks.today"]},
]
```

- [ ] **Step 4: Re-run the discovery test to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_tools_list_returns_expanded_task_domain_tools -q`
Expected: PASS.

- [ ] **Step 5: Commit schema and tool registration changes**

```bash
git add app/mcp/schemas/tasks.py app/mcp/toolkit/tasks.py tests/test_mcp_http.py
git commit -m "feat: register expanded task-domain MCP tools"
```

### Task 2: Add Read-Only MCP Task View Tools

**Files:**
- Modify: `app/mcp/toolkit/tasks.py`
- Modify: `tests/test_mcp_http.py`
- Test: `tests/test_mcp_http.py`

- [ ] **Step 1: Write failing MCP tests for enhanced task listing and read-only task views**

```python
def test_mcp_tasks_list_supports_paginated_filters(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read", "tasks.write"])
    _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.create", "arguments": {"title": "Pinned Today", "list_id": default_list, "is_pinned": True}},
    )

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.list",
            "arguments": {"list_id": default_list, "paginate": True, "page": 1, "page_size": 50},
        },
    )

    assert response.status_code == 200
    payload = response.get_json()["result"]["output"]
    assert "items" in payload
    assert "pagination" in payload
    assert payload["pagination"]["page"] == 1


def test_mcp_readonly_task_views_work_with_tasks_read_scope(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read", "tasks.write"])
    _call_mcp(client, headers=headers, method="tools/call", params={"name": "tasks.create", "arguments": {"title": "Calendar Task", "list_id": default_list}})

    read_headers = _build_mcp_headers(app, user, ["tasks.read"])

    for tool_name in ("tasks.calendar", "tasks.daily_capacity", "tasks.today", "tasks.daily_ritual.get"):
        response = _call_mcp(
            client,
            headers=read_headers,
            method="tools/call",
            params={"name": tool_name, "arguments": {}},
            request_id=tool_name,
        )
        assert response.status_code == 200
```

- [ ] **Step 2: Run the targeted read-only suite to verify RED**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_tasks_list_supports_paginated_filters tests/test_mcp_http.py::test_mcp_readonly_task_views_work_with_tasks_read_scope -q`
Expected: FAIL because the list implementation is still narrow and the new read-only tools do not execute yet.

- [ ] **Step 3: Implement read-only MCP tool handlers by reusing application services**

```python
if tool_name == "tasks.list":
    query = build_task_search_query(user_id, {
        "list_id": arguments.get("list_id"),
        "list_ids": arguments.get("list_ids"),
        "status": arguments.get("status"),
        "priority": arguments.get("priority"),
        "q": arguments.get("q"),
        "tag": arguments.get("tag"),
        "pinned": arguments.get("pinned"),
        "due_before": arguments.get("due_before"),
        "due_after": arguments.get("due_after"),
        "reminder_before": arguments.get("reminder_before"),
        "notify_enabled": arguments.get("notify_enabled"),
        "notify_channel": arguments.get("notify_channel"),
        "time_field": arguments.get("time_field"),
        "time_from": arguments.get("time_from"),
        "time_to": arguments.get("time_to"),
    })
    ordered_query = query.order_by(
        Task.is_pinned.desc(),
        Task.sort_order.asc(),
        Task.due_date.is_(None),
        Task.due_date.asc(),
        Task.created_at.desc(),
    )
    if not arguments.get("paginate"):
        return [task.to_dict() for task in ordered_query.all()]
    page = int(arguments.get("page") or 1)
    page_size = int(arguments.get("page_size") or 100)
    total = ordered_query.count()
    items = ordered_query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [task.to_dict() for task in items],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": (page * page_size) < total,
        },
        "stats": _build_task_stats(user_id),
    }

if tool_name == "tasks.calendar":
    return build_task_calendar_view(user_id, arguments, parse_iso_datetime)

if tool_name == "tasks.daily_capacity":
    target_date = parse_capacity_date(arguments.get("date"))
    return build_daily_capacity_display_payload(user_id, target_date)

if tool_name == "tasks.today":
    target_date = parse_capacity_date(arguments.get("date"))
    return build_today_overview_payload(user_id, target_date)

if tool_name == "tasks.daily_ritual.get":
    target_date = parse_capacity_date(arguments.get("date"))
    return build_daily_ritual_payload(user_id, target_date, mode=arguments.get("mode") or "morning")
```

- [ ] **Step 4: Re-run the targeted suite to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_tasks_list_supports_paginated_filters tests/test_mcp_http.py::test_mcp_readonly_task_views_work_with_tasks_read_scope -q`
Expected: PASS.

- [ ] **Step 5: Commit the read-only MCP task view tools**

```bash
git add app/mcp/toolkit/tasks.py tests/test_mcp_http.py
git commit -m "feat: add MCP task view and ritual read tools"
```

### Task 3: Add MCP Ritual And Postpone Write Tools

**Files:**
- Modify: `app/mcp/schemas/tasks.py`
- Modify: `app/mcp/toolkit/tasks.py`
- Modify: `tests/test_mcp_http.py`
- Test: `tests/test_mcp_http.py`

- [ ] **Step 1: Write failing MCP tests for ritual save/complete/drift and postpone flows**

```python
def test_mcp_manage_tools_cover_postpone_and_ritual_flows(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read", "tasks.write", "tasks.manage"])

    create_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.create", "arguments": {"title": "Ritual Candidate", "list_id": default_list}},
    )
    task_id = create_response.get_json()["result"]["output"]["id"]

    postpone_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.postpone", "arguments": {"task_id": task_id, "due_date": "2030-01-01T10:00:00"}},
    )
    assert postpone_response.status_code == 200

    ritual_save = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.save",
            "arguments": {"date": "2030-01-01", "mode": "morning", "top3_task_ids": [task_id], "committed_task_ids": [task_id]},
        },
    )
    assert ritual_save.status_code == 200

    ritual_complete = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={
            "name": "tasks.daily_ritual.complete",
            "arguments": {"date": "2030-01-01", "mode": "morning", "top3_task_ids": [task_id], "committed_task_ids": [task_id]},
        },
    )
    assert ritual_complete.status_code == 200


def test_mcp_postpone_rejects_invalid_due_date(client, app, user, default_list):
    headers = _build_mcp_headers(app, user, ["tasks.read", "tasks.write", "tasks.manage"])
    create_response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.create", "arguments": {"title": "Invalid Postpone", "list_id": default_list}},
    )
    task_id = create_response.get_json()["result"]["output"]["id"]

    response = _call_mcp(
        client,
        headers=headers,
        method="tools/call",
        params={"name": "tasks.postpone", "arguments": {"task_id": task_id, "due_date": "not-a-date"}},
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["data"]["code"] == "bad_request"
```

- [ ] **Step 2: Run the targeted manage-tool tests to verify RED**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_manage_tools_cover_postpone_and_ritual_flows tests/test_mcp_http.py::test_mcp_postpone_rejects_invalid_due_date -q`
Expected: FAIL because the new manage/write tools are not implemented yet.

- [ ] **Step 3: Implement MCP handlers and scope mappings for postpone and ritual writes**

```python
TOOL_SCOPE_REQUIREMENTS.update({
    "tasks.daily_ritual.save": ["tasks.write"],
    "tasks.daily_ritual.complete": ["tasks.manage"],
    "tasks.daily_ritual.drift_complete": ["tasks.manage"],
    "tasks.postpone": ["tasks.manage"],
})

if tool_name == "tasks.daily_ritual.save":
    target_date = parse_capacity_date(arguments.get("date"))
    ritual_payload = dict(arguments)
    ritual_payload.pop("date", None)
    return save_daily_ritual(user_id, target_date, ritual_payload, mark_completed=False)

if tool_name == "tasks.daily_ritual.complete":
    target_date = parse_capacity_date(arguments.get("date"))
    ritual_payload = dict(arguments)
    ritual_payload.pop("date", None)
    return save_daily_ritual(user_id, target_date, ritual_payload, mark_completed=True)

if tool_name == "tasks.daily_ritual.drift_complete":
    target_date = parse_capacity_date(arguments.get("date"))
    return complete_drift_card(user_id, target_date)

if tool_name == "tasks.postpone":
    task_id = arguments.get("task_id")
    due_date_text = arguments.get("due_date")
    task = _get_task_or_error(user_id, task_id)
    task.due_date = parse_iso_datetime(due_date_text)
    sync_task_schedule_fields(task)
    if task.status != "completed":
        task.status = derive_task_status(task)
        task.completed_at = None
    task.notified_at = None
    db.session.commit()
    return task.to_dict()
```

- [ ] **Step 4: Re-run the targeted manage-tool tests to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_manage_tools_cover_postpone_and_ritual_flows tests/test_mcp_http.py::test_mcp_postpone_rejects_invalid_due_date -q`
Expected: PASS.

- [ ] **Step 5: Commit MCP ritual and postpone write support**

```bash
git add app/mcp/schemas/tasks.py app/mcp/toolkit/tasks.py tests/test_mcp_http.py
git commit -m "feat: add MCP ritual workflow and postpone tools"
```

### Task 4: Verify And Fix HTTP MCP Client Compatibility

**Files:**
- Modify: `tests/test_mcp_http.py`
- Modify: `app/mcp/server.py` (only if tests expose a real compatibility issue)

- [ ] **Step 1: Write failing compatibility-focused MCP HTTP tests**

```python
def test_mcp_initialize_returns_standard_server_info(client):
    response = client.post(
        "/mcp/http",
        json={"jsonrpc": "2.0", "id": "init", "method": "initialize", "params": {}},
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["result"]["protocolVersion"] == "2024-11-05"
    assert payload["result"]["serverInfo"]["name"] == "TimeAssistant"


def test_mcp_initialize_prefers_sse_when_client_accepts_streamable_http(client):
    response = client.post(
        "/mcp/http",
        json={"jsonrpc": "2.0", "id": "init-sse", "method": "initialize", "params": {}},
        headers={"Accept": "application/json, text/event-stream"},
    )

    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"
    assert "event: message" in response.get_data(as_text=True)
```

- [ ] **Step 2: Run the targeted compatibility tests to verify RED or establish the current baseline**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_mcp_initialize_returns_standard_server_info tests/test_mcp_http.py::test_mcp_initialize_prefers_sse_when_client_accepts_streamable_http -q`
Expected: PASS if the current protocol layer is already compatible, otherwise FAIL and reveal the minimal fix needed.

- [ ] **Step 3: Apply only the minimum protocol-layer change required by the failing test**

```python
if method == "notifications/initialized":
    return _empty_response()

if method == "initialize":
    return _make_response(build_jsonrpc_result(request_id, SERVER_INFO))

def _make_response(data, session_id=None):
    accept = request.headers.get("Accept", "")
    if "text/event-stream" in accept:
        return _sse_response(data, session_id)
    return _json_response(data, session_id)
```

If the tests already pass, keep `app/mcp/server.py` unchanged and treat this step as a no-op.

- [ ] **Step 4: Run the full MCP HTTP suite to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py -q`
Expected: PASS.

- [ ] **Step 5: Commit compatibility tests and any minimal protocol fix**

```bash
git add tests/test_mcp_http.py app/mcp/server.py
git commit -m "test: lock MCP HTTP compatibility for Streamable clients"
```

### Task 5: Update MCP HTTP Documentation And Run Final Verification

**Files:**
- Modify: `docs/mcp-usage-http.md`

- [ ] **Step 1: Update the MCP HTTP documentation to reflect the expanded task-domain tool surface**

```markdown
Scope 约定：

- `tasks.read`：`tasks.list`、`tasks.get`、`tasks.calendar`、`tasks.daily_capacity`、`tasks.today`、`tasks.daily_ritual.get`
- `tasks.write`：`tasks.create`、`tasks.update`、`tasks.daily_ritual.save`
- `tasks.manage`：`tasks.complete`、`tasks.reopen`、`tasks.reorder`、`tasks.postpone`、`tasks.daily_ritual.complete`、`tasks.daily_ritual.drift_complete`
- `tasks.delete`：`tasks.delete`
```

- [ ] **Step 2: Add at least one tool call example for a new read-only tool and one new manage tool**

```json
{
  "jsonrpc": "2.0",
  "id": "calendar-1",
  "method": "tools/call",
  "params": {
    "name": "tasks.calendar",
    "arguments": {
      "view": "week",
      "date": "2030-01-01"
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "postpone-1",
  "method": "tools/call",
  "params": {
    "name": "tasks.postpone",
    "arguments": {
      "task_id": 123,
      "due_date": "2030-01-01T10:00:00"
    }
  }
}
```

- [ ] **Step 3: Run focused final verification across MCP task-domain behavior**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py -q`
Expected: PASS.

- [ ] **Step 4: Run a representative non-MCP regression check for the task API**

Run: `PYTHONPATH=. pytest tests/test_tasks.py::test_create_task tests/test_tasks.py::test_move_task_to_another_list -q`
Expected: PASS.

- [ ] **Step 5: Commit documentation updates**

```bash
git add docs/mcp-usage-http.md
git commit -m "docs: document expanded MCP task-domain tools"
```
