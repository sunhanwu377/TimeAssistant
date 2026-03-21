from urllib.parse import urlparse


def create_memos_webhook_config(client, auth_headers, default_list):
    response = client.put(
        "/api/webhook-configs/memos",
        json={
            "list_id": default_list,
            "enabled": True,
            "config": {"default_tags": ["notes"]},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.get_json()


def test_upsert_webhook_config(client, auth_headers, default_list):
    data = create_memos_webhook_config(client, auth_headers, default_list)

    assert data["provider"] == "memos"
    assert data["list_id"] == default_list
    assert data["enabled"] is True
    assert data["endpoint_token"]
    assert data["webhook_url"].endswith(data["endpoint_token"])


def test_memos_webhook_creates_task(client, auth_headers, default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {
                "id": 123,
                "content": "今天学了 webhook",
                "visibility": "PUBLIC",
                "creator": {"id": 1, "name": "alice"},
                "createdTs": 1710000000,
                "updatedTs": 1710000000,
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert data["task"]["title"] == "今天学了 webhook"
    assert sorted(data["task"]["tags"]) == ["memos", "notes"]

    tasks_response = client.get("/api/tasks?tag=memos", headers=auth_headers)
    assert tasks_response.status_code == 200
    tasks = tasks_response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["description"] == "今天学了 webhook"


def test_memos_webhook_updates_existing_task(client, auth_headers, default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {"id": 123, "content": "旧内容"},
        },
    )
    response = client.post(
        webhook_path,
        json={
            "event": "memo.updated",
            "timestamp": 1710000001,
            "data": {"id": 123, "content": "更新后的 memo 内容"},
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "updated"
    assert data["task"]["title"] == "更新后的 memo 内容"

    tasks_response = client.get("/api/tasks", headers=auth_headers)
    tasks = tasks_response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "更新后的 memo 内容"


def test_memos_webhook_deletes_task(client, auth_headers, default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {"id": 123, "content": "待删除 memo"},
        },
    )
    response = client.post(
        webhook_path,
        json={
            "event": "memo.deleted",
            "timestamp": 1710000002,
            "data": {"id": 123, "content": "待删除 memo"},
        },
    )

    assert response.status_code == 200
    assert response.get_json()["action"] == "deleted"

    tasks_response = client.get("/api/tasks", headers=auth_headers)
    assert tasks_response.status_code == 200
    assert tasks_response.get_json() == []


def test_webhook_rejects_unsupported_event(client, auth_headers, default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "event": "memo.archived",
            "timestamp": 1710000002,
            "data": {"id": 123, "content": "ignored"},
        },
    )

    assert response.status_code == 400
