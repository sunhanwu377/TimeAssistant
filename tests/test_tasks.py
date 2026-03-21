def test_create_task(client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Finish report",
            "description": "Before Monday",
            "list_id": default_list,
            "priority": "high",
            "due_date": "2026-03-30T09:00:00",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["title"] == "Finish report"
    assert data["status"] == "pending"


def test_list_tasks_supports_keyword_search(client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Write API doc",
            "description": "swagger later",
            "list_id": default_list,
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "Buy groceries",
            "description": "milk and bread",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    response = client.get("/api/tasks?q=API", headers=auth_headers)

    assert response.status_code == 200
    tasks = response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Write API doc"


def test_complete_reopen_and_postpone_task(client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={"title": "Prepare slides", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id), headers=auth_headers
    )
    assert complete_response.status_code == 200
    assert complete_response.get_json()["status"] == "completed"

    reopen_response = client.post(
        "/api/tasks/{0}/reopen".format(task_id), headers=auth_headers
    )
    assert reopen_response.status_code == 200
    assert reopen_response.get_json()["status"] == "pending"

    postpone_response = client.post(
        "/api/tasks/{0}/postpone".format(task_id),
        json={"due_date": "2026-04-01T18:00:00"},
        headers=auth_headers,
    )
    assert postpone_response.status_code == 200
    assert postpone_response.get_json()["due_date"].startswith("2026-04-01T18:00:00")


def test_delete_task(client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={"title": "Trash", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    response = client.delete("/api/tasks/{0}".format(task_id), headers=auth_headers)

    assert response.status_code == 200


def test_requires_authentication(client):
    response = client.get("/api/tasks")

    assert response.status_code == 401
