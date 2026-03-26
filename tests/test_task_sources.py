def test_create_task_source(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "memos",
            "name": "团队 Memos",
            "list_id": default_list,
            "sync_config": {
                "default_tags": ["capture"]
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["provider"] == "memos"
    assert data["source_type"] == "webhook"
    assert data["sync_mode"] == "import_only"
    assert data["name"] == "团队 Memos"
    assert data["capabilities"] == ["webhook", "import_tasks"]


def test_list_task_source_providers(client, auth_headers):
    response = client.get("/api/task-sources/providers", headers=auth_headers)

    assert response.status_code == 200
    providers = response.get_json()
    provider_names = {item["provider"] for item in providers}
    assert {"memos", "todoist", "ticktick", "microsoft_todo", "imap_email", "custom_api"} <= provider_names


def test_create_todoist_task_source_uses_default_sync_interval(
    client,
    auth_headers,
    default_list,
):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "todoist",
            "list_id": default_list,
            "auth_config": {
                "token": "todoist-token",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["sync_config"]["sync_interval_minutes"] == 5
