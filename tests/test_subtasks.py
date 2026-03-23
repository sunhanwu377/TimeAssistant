def test_create_and_list_subtasks(client, auth_headers, default_list):
    task_response = client.post(
        "/api/tasks",
        json={"title": "Release prep", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]

    create_response = client.post(
        "/api/tasks/{0}/subtasks".format(task_id),
        json={"title": "Write changelog"},
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    created = create_response.get_json()
    assert created["title"] == "Write changelog"
    assert created["status"] == "pending"

    list_response = client.get(
        "/api/tasks/{0}/subtasks".format(task_id),
        headers=auth_headers,
    )

    assert list_response.status_code == 200
    subtasks = list_response.get_json()
    assert len(subtasks) == 1
    assert subtasks[0]["title"] == "Write changelog"


def test_task_detail_includes_subtasks_and_counts(
        client, auth_headers, default_list):
    task_response = client.post(
        "/api/tasks",
        json={"title": "Sprint close", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]

    first_subtask = client.post(
        "/api/tasks/{0}/subtasks".format(task_id),
        json={"title": "Merge PRs"},
        headers=auth_headers,
    )
    second_subtask = client.post(
        "/api/tasks/{0}/subtasks".format(task_id),
        json={"title": "Write summary"},
        headers=auth_headers,
    )
    second_subtask_id = second_subtask.get_json()["id"]

    client.post(
        "/api/subtasks/{0}/complete".format(second_subtask_id),
        headers=auth_headers,
    )

    detail_response = client.get(
        "/api/tasks/{0}".format(task_id),
        headers=auth_headers,
    )

    assert first_subtask.status_code == 201
    assert detail_response.status_code == 200
    task = detail_response.get_json()
    assert task["subtask_count"] == 2
    assert task["completed_subtask_count"] == 1
    assert len(task["subtasks"]) == 2


def test_update_complete_reopen_and_delete_subtask(
        client, auth_headers, default_list):
    task_response = client.post(
        "/api/tasks",
        json={"title": "Publish release", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]

    create_response = client.post(
        "/api/tasks/{0}/subtasks".format(task_id),
        json={"title": "Draft notes"},
        headers=auth_headers,
    )
    subtask_id = create_response.get_json()["id"]

    update_response = client.patch(
        "/api/subtasks/{0}".format(subtask_id),
        json={"title": "Draft release notes", "sort_order": 0},
        headers=auth_headers,
    )
    assert update_response.status_code == 200
    assert update_response.get_json()["title"] == "Draft release notes"

    complete_response = client.post(
        "/api/subtasks/{0}/complete".format(subtask_id),
        headers=auth_headers,
    )
    assert complete_response.status_code == 200
    assert complete_response.get_json()["status"] == "completed"

    reopen_response = client.post(
        "/api/subtasks/{0}/reopen".format(subtask_id),
        headers=auth_headers,
    )
    assert reopen_response.status_code == 200
    assert reopen_response.get_json()["status"] == "pending"

    delete_response = client.delete(
        "/api/subtasks/{0}".format(subtask_id),
        headers=auth_headers,
    )
    assert delete_response.status_code == 200

    list_response = client.get(
        "/api/tasks/{0}/subtasks".format(task_id),
        headers=auth_headers,
    )
    assert list_response.status_code == 200
    assert list_response.get_json() == []
