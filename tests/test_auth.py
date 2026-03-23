from urllib.parse import urlparse, parse_qs

from app.common.auth import generate_password_reset_token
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


def test_forgot_password_sends_reset_email(client, user, monkeypatch):
    captured = {}

    def fake_send_password_reset_email(target_user, reset_url):
        captured["user_id"] = target_user.id
        captured["reset_url"] = reset_url

    monkeypatch.setattr(
        "app.api.auth.send_password_reset_email",
        fake_send_password_reset_email,
    )

    response = client.post(
        "/api/auth/forgot-password",
        json={"email": "alice@example.com"},
    )

    assert response.status_code == 200
    assert captured["user_id"] == user
    parsed = urlparse(captured["reset_url"])
    query = parse_qs(parsed.query)
    assert query["auth_mode"] == ["reset"]
    assert query["reset_token"]


def test_forgot_password_returns_generic_message_for_unknown_email(client,
                                                                   monkeypatch):
    captured = {"called": False}

    def fake_send_password_reset_email(target_user, reset_url):
        captured["called"] = True

    monkeypatch.setattr(
        "app.api.auth.send_password_reset_email",
        fake_send_password_reset_email,
    )

    response = client.post(
        "/api/auth/forgot-password",
        json={"email": "missing@example.com"},
    )

    assert response.status_code == 200
    assert captured["called"] is False


def test_reset_password_with_token(client, user):
    with client.application.app_context():
        from app.models import User
        target_user = User.query.filter_by(email="alice@example.com").first()
        token = generate_password_reset_token(target_user)

    response = client.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "new_password": "resetpass456",
        },
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Password reset successfully"

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "resetpass456",
        },
    )
    assert login_response.status_code == 200


def test_reset_password_rejects_invalid_token(client):
    response = client.post(
        "/api/auth/reset-password",
        json={
            "token": "invalid-token",
            "new_password": "resetpass456",
        },
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "Invalid or expired reset token"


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
