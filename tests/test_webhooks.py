from urllib.parse import urlparse


def create_memos_webhook_config(client, auth_headers, default_list):
    response = client.put(
        "/api/webhook-configs/memos",
        json={
            "list_id": default_list,
            "enabled": True,
            "config": {
                "default_tags": ["notes"]
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.get_json()


def test_upsert_webhook_config(client, auth_headers, default_list):
    data = create_memos_webhook_config(client, auth_headers, default_list)

    assert data["provider"] == "memos"
    assert data["source_type"] == "webhook"
    assert data["sync_mode"] == "import_only"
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
                "content": "今天学了 webhook\n+ [ ] 完成 webhook 接入\n+ [x] 编写测试",
                "visibility": "PUBLIC",
                "creator": {
                    "id": 1,
                    "name": "alice"
                },
                "createdTs": 1710000000,
                "updatedTs": 1710000000,
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 2
    assert data["tasks"][0]["title"] == "完成 webhook 接入"
    assert sorted(data["tasks"][0]["tags"]) == ["memos", "notes"]
    assert data["tasks"][1]["status"] == "completed"

    tasks_response = client.get("/api/tasks?tag=memos", headers=auth_headers)
    assert tasks_response.status_code == 200
    tasks = tasks_response.get_json()
    assert len(tasks) == 2
    assert tasks[0]["title"] in ("完成 webhook 接入", "编写测试")
    assert {task["status"] for task in tasks} == {"pending", "completed"}
    assert {task["source"]["provider"] for task in tasks} == {"memos"}
    assert {task["created_via"] for task in tasks} == {"task_source"}


def test_memos_webhook_get_probe_returns_ready(client, auth_headers,
                                               default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.get(webhook_path)

    assert response.status_code == 200
    assert response.get_json() == {
        "provider": "memos",
        "status": "ok",
        "message": "Webhook endpoint is ready",
    }


def test_memos_webhook_updates_existing_task(client, auth_headers,
                                             default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {
                "id": 123,
                "content": "+ [ ] 旧任务\n+ [ ] 第二项"
            },
        },
    )
    response = client.post(
        webhook_path,
        json={
            "event": "memo.updated",
            "timestamp": 1710000001,
            "data": {
                "id": 123,
                "content": "+ [x] 旧任务\n+ [ ] 第二项"
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "updated"
    assert len(data["tasks"]) == 2
    assert {task["status"]
            for task in data["tasks"]} == {"completed", "pending"}

    tasks_response = client.get("/api/tasks", headers=auth_headers)
    tasks = tasks_response.get_json()
    assert len(tasks) == 2
    status_by_title = {task["title"]: task["status"] for task in tasks}
    assert status_by_title["旧任务"] == "completed"
    assert status_by_title["第二项"] == "pending"


def test_memos_webhook_deletes_task(client, auth_headers, default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {
                "id": 123,
                "content": "+ [ ] 待删除一\n+ [ ] 待删除二"
            },
        },
    )
    response = client.post(
        webhook_path,
        json={
            "event": "memo.deleted",
            "timestamp": 1710000002,
            "data": {
                "id": 123,
                "content": "+ [ ] 待删除一\n+ [ ] 待删除二"
            },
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
            "data": {
                "id": 123,
                "content": "ignored"
            },
        },
    )

    assert response.status_code == 400


def test_memos_webhook_creates_task_from_non_todo_content(client, auth_headers,
                                                          default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "event": "memo.created",
            "timestamp": 1710000000,
            "data": {
                "id": 123,
                "content": "今天学了 webhook"
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "今天学了 webhook"
    assert sorted(data["tasks"][0]["tags"]) == ["memos", "notes"]

    tasks_response = client.get("/api/tasks", headers=auth_headers)
    assert tasks_response.status_code == 200
    tasks = tasks_response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "今天学了 webhook"


def test_memos_webhook_creates_task_from_plain_memo_without_tags(client,
                                                                 auth_headers,
                                                                 default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "activityType": "memos.memo.created",
            "memo": {
                "name": "memos/plain-123",
                "content": "测试普通 memo 同步",
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "测试普通 memo 同步"
    assert sorted(data["tasks"][0]["tags"]) == ["memos", "notes"]


def test_memos_webhook_maps_incoming_tags_to_task_tags(client,
                                                       auth_headers,
                                                       default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "activityType": "memos.memo.created",
            "memo": {
                "name": "memos/tagged-123",
                "content": "#todo\n测试标签同步",
                "tags": ["todo"],
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "测试标签同步"
    assert sorted(data["tasks"][0]["tags"]) == ["memos", "notes", "todo"]


def test_memos_webhook_accepts_activity_type_payload(client, auth_headers,
                                                     default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "activityType": "memo.created",
            "creatorId": 1,
            "createdTs": 1711360800,
            "memo": {
                "name": "memos/123",
                "uid": "abc123",
                "content": "+ [ ] finish webhook handler\n+ [x] review payload",
                "visibility": "PRIVATE",
                "createTime": "2026-03-25T10:00:00Z",
                "updateTime": "2026-03-25T10:00:00Z",
                "pinned": False,
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 2
    assert {item["title"] for item in data["tasks"]} == {
        "finish webhook handler",
        "review payload",
    }


def test_memos_webhook_accepts_dash_checklist_items(client, auth_headers,
                                                    default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "activityType": "memo.created",
            "memo": {
                "uid": "dash-123",
                "content": "- [ ] finish webhook handler\n- [x] review payload",
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert len(data["tasks"]) == 2
    assert {item["status"] for item in data["tasks"]} == {"pending", "completed"}


def test_memos_webhook_accepts_prefixed_activity_type_payload(client,
                                                              auth_headers,
                                                              default_list):
    config = create_memos_webhook_config(client, auth_headers, default_list)
    webhook_path = urlparse(config["webhook_url"]).path

    response = client.post(
        webhook_path,
        json={
            "url": "https://timeassistant.sunhanwu.top" + webhook_path,
            "activityType": "memos.memo.created",
            "creator": "users/1",
            "memo": {
                "name": "memos/E7XmBzRd7no7R8L9q9NLcR",
                "state": 1,
                "creator": "users/1",
                "create_time": {"seconds": 1774375139},
                "update_time": {"seconds": 1774375139},
                "display_time": {"seconds": 1774375139},
                "content": "- [ ] memos todo 测试",
                "visibility": 1,
                "property": {
                    "has_task_list": True,
                    "has_incomplete_tasks": True,
                },
                "snippet": "memos todo 测试",
            },
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["action"] == "created"
    assert data["event"] == "memo.created"
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "memos todo 测试"
