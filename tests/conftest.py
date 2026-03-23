import pytest

from app import create_app
from app.extensions import db
from app.models import ListGroup, TaskList, User


@pytest.fixture
def app():
    app = create_app("app.core.config.TestConfig")

    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    with app.app_context():
        user = User(username="alice", email="alice@example.com")
        user.set_password("secret123")
        db.session.add(user)
        db.session.commit()
        return user.id


@pytest.fixture
def auth_headers(client, user):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "secret123"
        },
    )
    token = response.get_json()["token"]
    return {"Authorization": "Bearer " + token}


@pytest.fixture
def default_list(app, user):
    with app.app_context():
        task_list = TaskList(name="Inbox",
                             description="Default list",
                             user_id=user)
        db.session.add(task_list)
        db.session.commit()
        return task_list.id


@pytest.fixture
def default_group(app, user):
    with app.app_context():
        group = ListGroup(name="工作区", description="Default group", user_id=user)
        db.session.add(group)
        db.session.commit()
        return group.id
