import app.services.notifications as notifications_module


def test_upsert_and_get_notify_config(client, auth_headers):
    upsert_response = client.put(
        "/api/notify-configs/email",
        json={
            "enabled": True,
            "config": {
                "host": "smtp.example.com",
                "port": 587,
                "username": "bot@example.com",
                "password": "secret",
                "sender": "bot@example.com",
                "recipients": ["alice@example.com"],
            },
        },
        headers=auth_headers,
    )

    assert upsert_response.status_code == 200
    data = upsert_response.get_json()
    assert data["provider"] == "email"
    assert data["config"]["host"] == "smtp.example.com"

    get_response = client.get("/api/notify-configs/email",
                              headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.get_json()["config"]["recipients"] == [
        "alice@example.com"
    ]


def test_process_due_notifications_uses_selected_channels(
        client, auth_headers, default_list, monkeypatch):
    sent = []

    def fake_send_notification(provider, task, config, notify_at):
        sent.append({
            "provider": provider,
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
            "config": config,
        })

    monkeypatch.setattr(notifications_module, "send_notification",
                        fake_send_notification)

    client.put(
        "/api/notify-configs/feishu",
        json={
            "enabled": True,
            "config": {
                "webhook_url": "https://example.com/feishu"
            },
        },
        headers=auth_headers,
    )
    client.put(
        "/api/notify-configs/gotify",
        json={
            "enabled": True,
            "config": {
                "base_url": "https://gotify.example.com",
                "token": "abc"
            },
        },
        headers=auth_headers,
    )

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Notify me",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 30,
            "notify_channels": ["feishu", "gotify"],
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task_id = create_response.get_json()["id"]

    process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:35:00"},
        headers=auth_headers,
    )

    assert process_response.status_code == 200
    data = process_response.get_json()
    assert data["sent_count"] == 2
    assert len(sent) == 2
    assert sorted(item["provider"] for item in sent) == ["feishu", "gotify"]

    task_response = client.get("/api/tasks/{0}".format(task_id),
                               headers=auth_headers)
    assert task_response.status_code == 200
    assert task_response.get_json()["notified_at"].startswith(
        "2026-03-30T08:35:00")

    second_process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:40:00"},
        headers=auth_headers,
    )
    assert second_process_response.status_code == 200
    assert second_process_response.get_json()["sent_count"] == 0


def test_task_with_notify_enabled_requires_channels_and_schedule(
        client, auth_headers, default_list):
    no_channels_response = client.post(
        "/api/tasks",
        json={
            "title": "Broken notify",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "notify_enabled": True,
        },
        headers=auth_headers,
    )
    assert no_channels_response.status_code == 400

    no_schedule_response = client.post(
        "/api/tasks",
        json={
            "title": "Broken notify",
            "list_id": default_list,
            "notify_enabled": True,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )
    assert no_schedule_response.status_code == 400
