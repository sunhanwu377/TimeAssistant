from datetime import timedelta

from app.common.time import utc_now
from app.extensions import db
from app.models import MachineToken, User


def _auth_headers_for(client, email, password):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    token = response.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_list_mcp_tokens_returns_only_current_user_tokens(client, app, auth_headers, user):
    with app.app_context():
        first_text, first_token = MachineToken.issue(
            user_id=user,
            name="owner-token",
            scopes=["tasks.read"],
            expires_at=utc_now() + timedelta(days=1),
        )
        second_user = User(username="bob", email="bob@example.com")
        second_user.set_password("secret123")
        db.session.add(second_user)
        db.session.flush()
        _, second_token = MachineToken.issue(
            user_id=second_user.id,
            name="other-token",
            scopes=["tasks.read"],
            expires_at=utc_now() + timedelta(days=1),
        )
        db.session.add(first_token)
        db.session.add(second_token)
        db.session.commit()

    response = client.get("/api/mcp/tokens", headers=auth_headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert len(payload["items"]) == 1
    assert payload["items"][0]["name"] == "owner-token"
    assert payload["items"][0]["token_masked"]
    assert "token" not in payload["items"][0]
    assert payload["items"][0]["token_masked"] != first_text


def test_create_mcp_token_returns_plaintext_once(client, auth_headers):
    create_response = client.post(
        "/api/mcp/tokens",
        json={
            "name": "agent-token",
            "scopes": ["tasks.read", "tasks.write"],
            "never_expires": True,
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    create_payload = create_response.get_json()
    assert create_payload["token"]
    assert create_payload["token_record"]["name"] == "agent-token"
    assert create_payload["token_record"]["expires_at"] is None

    list_response = client.get("/api/mcp/tokens", headers=auth_headers)
    assert list_response.status_code == 200
    list_payload = list_response.get_json()
    assert len(list_payload["items"]) == 1
    assert "token" not in list_payload["items"][0]
    assert list_payload["items"][0]["token_masked"]


def test_revoke_mcp_token_requires_ownership(client, app, auth_headers):
    with app.app_context():
        other_user = User(username="charlie", email="charlie@example.com")
        other_user.set_password("secret123")
        db.session.add(other_user)
        db.session.flush()
        _, token = MachineToken.issue(
            user_id=other_user.id,
            name="charlie-token",
            scopes=["tasks.read"],
            expires_at=utc_now() + timedelta(days=1),
        )
        db.session.add(token)
        db.session.commit()
        token_id = token.id

    response = client.post(f"/api/mcp/tokens/{token_id}/revoke", headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["message"] == "Forbidden"
