from app.models import TaskSource, TaskSourceLink
from app.services.task_sources import get_task_source_adapter


def create_microsoft_todo_task_source(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "microsoft_todo",
            "name": "Microsoft To Do",
            "list_id": default_list,
            "auth_config": {
                "access_token": "graph-token",
            },
            "sync_config": {
                "todo_list_id": "AQMkAGUAA...",
                "sync_interval_minutes": 5,
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()


def test_create_microsoft_todo_task_source_requires_access_token(client,
                                                                 auth_headers,
                                                                 default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "microsoft_todo",
            "list_id": default_list,
            "auth_config": {},
            "sync_config": {
                "todo_list_id": "list-1",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "Microsoft To Do access token is required"


def test_sync_microsoft_todo_task_source_creates_local_tasks(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_microsoft_todo_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("microsoft_todo")

    def fake_pull_changes(source):
        assert source.id == task_source["id"]
        return [{
            "external_id": "ms-task-1",
            "title": "Microsoft Task",
            "description": "from graph",
            "status": "pending",
            "completed": False,
            "start_at": None,
            "due_date": None,
            "priority": "high",
            "notify_enabled": True,
            "notify_offset_minutes": 15,
            "tags": ["work"],
            "raw": {"id": "ms-task-1"},
            "external_updated_at": None,
        }]

    monkeypatch.setattr(adapter, "pull_changes", fake_pull_changes)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "Microsoft Task"
    assert data["tasks"][0]["source"]["provider"] == "microsoft_todo"
    assert data["tasks"][0]["notify_enabled"] is True


def test_create_task_with_microsoft_todo_source_pushes_remote_task(
    app,
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_microsoft_todo_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("microsoft_todo")

    def fake_create_remote_task(source, task):
        assert source.id == task_source["id"]
        assert task.title == "Local to Microsoft"
        return {
            "external_id": "ms-created",
            "title": task.title,
            "description": task.description,
            "status": "pending",
            "completed": False,
            "start_at": task.start_at,
            "due_date": task.due_date,
            "priority": task.priority,
            "notify_enabled": False,
            "notify_offset_minutes": None,
            "tags": task.tags,
            "raw": {"id": "ms-created"},
            "external_updated_at": None,
        }

    monkeypatch.setattr(adapter, "create_remote_task", fake_create_remote_task)

    response = client.post(
        "/api/tasks",
        json={
            "title": "Local to Microsoft",
            "list_id": default_list,
            "source": {
                "task_source_id": task_source["id"],
                "provider": "microsoft_todo",
                "label": "Microsoft To Do",
                "kind": "todo",
                "sync_mode": "bidirectional",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["source"]["provider"] == "microsoft_todo"
    assert data["source"]["external_id"] == "ms-created"

    with app.app_context():
        link = TaskSourceLink.query.filter_by(task_id=data["id"]).first()
        assert link is not None
        assert link.external_id == "ms-created"


def test_complete_task_with_microsoft_todo_source_pushes_status(
    app,
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_microsoft_todo_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("microsoft_todo")

    monkeypatch.setattr(adapter, "create_remote_task", lambda source, task: {
        "external_id": "ms-close",
        "title": task.title,
        "description": task.description,
        "status": "pending",
        "completed": False,
        "start_at": task.start_at,
        "due_date": task.due_date,
        "priority": task.priority,
        "notify_enabled": False,
        "notify_offset_minutes": None,
        "tags": task.tags,
        "raw": {"id": "ms-close"},
        "external_updated_at": None,
    })

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Close on Microsoft",
            "list_id": default_list,
            "source": {
                "task_source_id": task_source["id"],
                "provider": "microsoft_todo",
                "label": "Microsoft To Do",
                "kind": "todo",
                "sync_mode": "bidirectional",
            },
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task = create_response.get_json()

    def fake_complete_remote_task(source, item, link):
        assert source.id == task_source["id"]
        assert item.id == task["id"]
        assert link.external_id == "ms-close"
        return {
            "external_id": "ms-close",
            "title": item.title,
            "description": item.description,
            "status": "completed",
            "completed": True,
            "start_at": item.start_at,
            "due_date": item.due_date,
            "priority": item.priority,
            "notify_enabled": item.notify_enabled,
            "notify_offset_minutes": item.notify_offset_minutes,
            "tags": item.tags,
            "raw": {"id": "ms-close"},
            "external_updated_at": None,
        }

    monkeypatch.setattr(adapter, "complete_remote_task", fake_complete_remote_task)

    response = client.post(
        "/api/tasks/{0}/complete".format(task["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["task"]["status"] == "completed"

    with app.app_context():
        source_record = TaskSource.query.get(task_source["id"])
        assert source_record.last_error is None
