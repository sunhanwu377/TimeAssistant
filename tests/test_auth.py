from app.core.version import VERSION


def test_register_success(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "bob",
            "email": "bob@example.com",
            "password": "secret123",
        },
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["user"]["username"] == "bob"
    assert data["token"]


def test_register_rejects_duplicate_email(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "bob",
            "email": "bob@example.com",
            "password": "secret123",
        },
    )

    response = client.post(
        "/api/auth/register",
        json={
            "username": "bobby",
            "email": "bob@example.com",
            "password": "secret123",
        },
    )

    assert response.status_code == 409


def test_login_success(client, user):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "secret123"
        },
    )

    assert response.status_code == 200
    assert "token" in response.get_json()


def test_login_supports_username(client, user):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "alice",
            "password": "secret123"
        },
    )

    assert response.status_code == 200
    assert "token" in response.get_json()


def test_login_rejects_invalid_password(client, user):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "wrong-password"
        },
    )

    assert response.status_code == 401


def test_change_password_success(client, auth_headers, user):
    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers,
        json={
            "current_password": "secret123",
            "new_password": "newsecret456",
        },
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Password updated successfully"

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "newsecret456",
        },
    )

    assert login_response.status_code == 200


def test_change_password_rejects_wrong_current_password(
        client, auth_headers, user):
    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers,
        json={
            "current_password": "wrong-password",
            "new_password": "newsecret456",
        },
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "Current password is incorrect"


def test_health_returns_version(client):
    response = client.get("/health")

    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["version"] == VERSION
    assert response.headers["X-Request-ID"]
    assert "hostname" in data
    assert "uptime" in data
    assert "uptime_seconds" in data
    assert "cpu_percent" in data
    assert "memory" in data
    assert "rss_mb" in data["memory"]
    assert "vms_mb" in data["memory"]
