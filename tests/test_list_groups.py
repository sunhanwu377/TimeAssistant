def test_create_list_group(client, auth_headers):
    response = client.post(
        "/api/list-groups",
        json={"name": "工作", "description": "工作相关清单"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "工作"
    assert data["list_count"] == 0
    assert data["is_pinned"] is False


def test_list_groups_returns_owned_groups(client, auth_headers, default_group):
    response = client.get("/api/list-groups", headers=auth_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert len(data) == 1
    assert data[0]["id"] == default_group


def test_update_list_group_members(client, auth_headers, default_group, default_list):
    response = client.patch(
        f"/api/list-groups/{default_group}",
        json={"list_ids": [default_list]},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["list_count"] == 1

    list_response = client.get(f"/api/lists/{default_list}", headers=auth_headers)
    assert list_response.status_code == 200
    assert list_response.get_json()["group_id"] == default_group


def test_pin_list_group(client, auth_headers, default_group):
    response = client.patch(
        f"/api/list-groups/{default_group}",
        json={"is_pinned": True},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["is_pinned"] is True


def test_delete_list_group_keeps_lists(client, auth_headers, default_group, default_list):
    assign_response = client.patch(
        f"/api/lists/{default_list}",
        json={"group_id": default_group},
        headers=auth_headers,
    )
    assert assign_response.status_code == 200

    response = client.delete(
        f"/api/list-groups/{default_group}",
        headers=auth_headers,
    )

    assert response.status_code == 200

    list_response = client.get(f"/api/lists/{default_list}", headers=auth_headers)
    assert list_response.status_code == 200
    assert list_response.get_json()["group_id"] is None
