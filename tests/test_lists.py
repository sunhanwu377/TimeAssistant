def test_create_list(client, auth_headers, default_group):
    response = client.post(
        "/api/lists",
        json={
            "name": "Work",
            "description": "Work tasks",
            "group_id": default_group,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "Work"
    assert data["group_id"] == default_group
    assert data["task_count"] == 0


def test_list_lists_returns_owned_lists(client, auth_headers, default_list):
    response = client.get("/api/lists", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.get_json()) == 1


def test_update_list(client, auth_headers, default_list, default_group):
    response = client.patch(
        "/api/lists/{0}".format(default_list),
        json={"name": "Renamed", "group_id": default_group},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["name"] == "Renamed"
    assert data["group_id"] == default_group


def test_delete_list(client, auth_headers, default_list):
    response = client.delete("/api/lists/{0}".format(default_list),
                             headers=auth_headers)

    assert response.status_code == 200
