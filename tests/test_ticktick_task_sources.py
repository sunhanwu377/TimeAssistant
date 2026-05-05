from datetime import datetime, timezone, timedelta
from app.services.task_sources import get_task_source_adapter


def create_ticktick_task_source(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "ticktick",
            "name": "滴答订阅",
            "list_id": default_list,
            "sync_config": {
                "feed_url": "https://dida365.com/pub/calendar/feeds/example/basic.ics",
                "sync_interval_minutes": 5,
                "lookback_days": 30,  # Increase lookback to ensure test events are included
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()


def test_create_ticktick_task_source_requires_feed_url(client, auth_headers,
                                                       default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "ticktick",
            "list_id": default_list,
            "sync_config": {},
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "滴答清单订阅地址不能为空"


def test_create_ticktick_task_source_rejects_negative_lookback_days(
    client,
    auth_headers,
    default_list,
):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "ticktick",
            "list_id": default_list,
            "sync_config": {
                "feed_url": "https://dida365.com/pub/calendar/feeds/example/basic.ics",
                "lookback_days": -1,
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "lookback_days must be greater than or equal to 0"


def test_sync_ticktick_task_source_creates_local_tasks(client, auth_headers,
                                                       default_list,
                                                       monkeypatch):
    task_source = create_ticktick_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("ticktick")

    # Generate dynamic times within lookback_days (30)
    # Use yesterday's date to ensure it's within the lookback window
    event_time = datetime.now(timezone.utc) - timedelta(days=1)
    due_time = event_time.replace(hour=9, minute=0, second=0, microsecond=0)
    last_modified = due_time - timedelta(hours=21)

    # Format as ICS datetime strings (YYYYMMDDTHHMMSSZ)
    due_str = due_time.strftime("%Y%m%dT%H%M%SZ")
    last_modified_str = last_modified.strftime("%Y%m%dT%H%M%SZ")

    ics_text = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-1
SUMMARY:滴答任务一
DESCRIPTION:来自滴答订阅
DUE:{due_str}
LAST-MODIFIED:{last_modified_str}
CATEGORIES:work,ics
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "滴答任务一"
    assert sorted(data["tasks"][0]["tags"]) == ["ics", "work"]
    assert data["tasks"][0]["source"]["provider"] == "ticktick"
    assert data["tasks"][0]["priority"] == "low"


def test_sync_ticktick_task_source_supports_parameterized_ics_fields(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_ticktick_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("ticktick")

    # Use dynamic dates within lookback_days (30) window
    from datetime import datetime, timezone, timedelta as _td
    event_date = datetime.now(timezone.utc) - _td(days=1)
    dtstart_str = event_date.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y%m%dT%H%M%S")
    due_str = event_date.replace(hour=10, minute=30, second=0, microsecond=0).strftime("%Y%m%dT%H%M%S")
    last_modified_str = (event_date - _td(hours=36)).strftime("%Y%m%dT%H%M%SZ")

    ics_text = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-2
SUMMARY:No Task
DESCRIPTION:真实任务标题
DTSTART;TZID=Asia/Shanghai:{dtstart_str}
DUE;TZID=Asia/Shanghai:{due_str}
PRIORITY:3
LAST-MODIFIED:{last_modified_str}
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "真实任务标题"
    assert data["tasks"][0]["priority"] == "high"
    assert data["tasks"][0]["start_at"] is not None
    assert data["tasks"][0]["due_date"] is not None


def test_sync_ticktick_task_source_maps_valarm_to_reminder(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_ticktick_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("ticktick")

    # Use dynamic dates within lookback_days (30) window
    from datetime import datetime, timezone, timedelta as _td
    event_date = datetime.now(timezone.utc) - _td(days=1)
    dtstart_str = event_date.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y%m%dT%H%M%SZ")
    due_str = event_date.replace(hour=10, minute=0, second=0, microsecond=0).strftime("%Y%m%dT%H%M%SZ")

    ics_text = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-3
SUMMARY:带提醒的滴答任务
DTSTART:{dtstart_str}
DUE:{due_str}
BEGIN:VALARM
TRIGGER:-PT30M
ACTION:DISPLAY
DESCRIPTION:Reminder
END:VALARM
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "带提醒的滴答任务"
    assert data["tasks"][0]["notify_enabled"] is True
    assert data["tasks"][0]["notify_offset_minutes"] == 30


def test_sync_ticktick_ignores_calendar_items_older_than_one_week(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    # Create task source with default lookback_days (7)
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "ticktick",
            "name": "滴答订阅",
            "list_id": default_list,
            "sync_config": {
                "feed_url": "https://dida365.com/pub/calendar/feeds/example/basic.ics",
                "sync_interval_minutes": 5,
                # Use default lookback_days (7) for this test
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    task_source = response.get_json()
    adapter = get_task_source_adapter("ticktick")

    ics_text = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-old
SUMMARY:过期的滴答任务
DUE:20260301T090000Z
LAST-MODIFIED:20260301T120000Z
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)
    monkeypatch.setattr("app.services.task_sources.sync.utc_now", lambda: adapter._parse_ics_datetime("20260310T000000Z"))

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["tasks"] == []


def test_sync_ticktick_honors_configured_lookback_days(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "ticktick",
            "name": "滴答订阅",
            "list_id": default_list,
            "sync_config": {
                "feed_url": "https://dida365.com/pub/calendar/feeds/example/basic.ics",
                "sync_interval_minutes": 5,
                "lookback_days": 14,
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    task_source = response.get_json()
    adapter = get_task_source_adapter("ticktick")

    ics_text = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-window-14
SUMMARY:14 天窗口内的滴答任务
DUE:20260301T090000Z
LAST-MODIFIED:20260301T120000Z
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)
    monkeypatch.setattr("app.services.task_sources.sync.utc_now", lambda: adapter._parse_ics_datetime("20260310T000000Z"))

    sync_response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert sync_response.status_code == 200
    assert len(sync_response.get_json()["tasks"]) == 1


def test_ticktick_provider_definition_is_import_only(client, auth_headers,
                                                     default_list):
    task_source = create_ticktick_task_source(client, auth_headers, default_list)

    assert task_source["provider"] == "ticktick"
    assert task_source["source_type"] == "calendar"
    assert task_source["sync_mode"] == "import_only"
    assert "pull" in task_source["capabilities"]


def test_sync_ticktick_does_not_reopen_locally_completed_task(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_ticktick_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("ticktick")

    # Use dynamic dates within lookback_days (30) window
    from datetime import datetime, timezone, timedelta as _td
    event_date = datetime.now(timezone.utc) - _td(days=1)
    due_str = event_date.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y%m%dT%H%M%SZ")
    last_modified_str = (event_date - _td(hours=33)).strftime("%Y%m%dT%H%M%SZ")

    ics_text = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTODO
UID:ticktick-keep-completed
SUMMARY:已完成的本地滴答任务
DUE:{due_str}
LAST-MODIFIED:{last_modified_str}
END:VTODO
END:VCALENDAR
"""

    monkeypatch.setattr(adapter, "_fetch_ics", lambda source: ics_text)

    first_sync = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )
    assert first_sync.status_code == 200
    task_id = first_sync.get_json()["tasks"][0]["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )
    assert complete_response.status_code == 200
    assert complete_response.get_json()["task"]["status"] == "completed"

    second_sync = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert second_sync.status_code == 200
    tasks_response = client.get("/api/tasks", headers=auth_headers)
    tasks = tasks_response.get_json()
    matching_tasks = [task for task in tasks if task["title"] == "已完成的本地滴答任务"]
    assert len(matching_tasks) == 1
    assert matching_tasks[0]["status"] == "completed"
