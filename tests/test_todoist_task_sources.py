from app.models import TaskSource, TaskSourceLink
from app.services.task_sources import get_task_source_adapter


def create_todoist_task_source(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "todoist",
            "name": "Work Todoist",
            "list_id": default_list,
            "auth_config": {
                "token": "todoist-token",
            },
            "sync_config": {
                "project_id": 1001,
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()


def test_create_todoist_task_source_requires_token(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "todoist",
            "list_id": default_list,
            "auth_config": {},
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "Todoist token is required"


def test_sync_todoist_task_source_creates_local_tasks(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_todoist_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("todoist")

    def fake_pull_changes(source):
        assert source.id == task_source["id"]
        return [
            {
                "external_id": "remote-1",
                "title": "Todoist Task",
                "description": "from todoist",
                "status": "pending",
                "completed": False,
                "due_date": None,
                "priority": "medium",
                "tags": ["work"],
                "raw": {"id": "remote-1"},
                "external_updated_at": None,
            }
        ]

    monkeypatch.setattr(adapter, "pull_changes", fake_pull_changes)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "Todoist Task"
    assert data["tasks"][0]["source"]["provider"] == "todoist"
    assert data["tasks"][0]["created_via"] == "task_source"


def test_create_task_with_todoist_source_pushes_remote_task(
    app,
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_todoist_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("todoist")

    def fake_create_remote_task(source, task):
        assert source.id == task_source["id"]
        assert task.title == "Local to Todoist"
        return {
            "external_id": "remote-created",
            "title": task.title,
            "raw": {"id": "remote-created"},
        }

    monkeypatch.setattr(adapter, "create_remote_task", fake_create_remote_task)

    response = client.post(
        "/api/tasks",
        json={
            "title": "Local to Todoist",
            "list_id": default_list,
            "source": {
                "task_source_id": task_source["id"],
                "provider": "todoist",
                "label": "Work Todoist",
                "kind": "todo",
                "sync_mode": "bidirectional",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["source"]["provider"] == "todoist"
    assert data["source"]["external_id"] == "remote-created"

    with app.app_context():
        link = TaskSourceLink.query.filter_by(task_id=data["id"]).first()
        assert link is not None
        assert link.external_id == "remote-created"


def test_complete_task_with_todoist_source_pushes_close(
    app,
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_todoist_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("todoist")

    monkeypatch.setattr(adapter, "create_remote_task", lambda source, task: {
        "external_id": "remote-close",
        "title": task.title,
        "raw": {"id": "remote-close"},
    })

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Close on Todoist",
            "list_id": default_list,
            "source": {
                "task_source_id": task_source["id"],
                "provider": "todoist",
                "label": "Work Todoist",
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
        assert link.external_id == "remote-close"
        return {"id": "remote-close", "is_completed": True}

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
