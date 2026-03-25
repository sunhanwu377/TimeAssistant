from app.common.time import utc_now
from app.extensions import db
from app.models import TaskSource, User
from app.services.task_sources.sync import (
    should_auto_sync_task_source,
    sync_due_task_sources,
)


def create_todoist_source(app, default_list):
    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").first()
        task_source = TaskSource(
            name="Todoist",
            provider="todoist",
            source_type="todo",
            sync_mode="bidirectional",
            enabled=True,
            list_id=default_list,
            user_id=user.id,
        )
        task_source.set_auth_config({"token": "todoist-token"})
        task_source.set_sync_config({"sync_interval_minutes": 5})
        db.session.add(task_source)
        db.session.commit()
        return task_source.id


def create_ticktick_source(app, default_list):
    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").first()
        task_source = TaskSource(
            name="滴答订阅",
            provider="ticktick",
            source_type="calendar",
            sync_mode="import_only",
            enabled=True,
            list_id=default_list,
            user_id=user.id,
        )
        task_source.set_sync_config({
            "feed_url": "https://dida365.com/pub/calendar/feeds/example/basic.ics",
            "sync_interval_minutes": 5,
        })
        db.session.add(task_source)
        db.session.commit()
        return task_source.id


def test_should_auto_sync_task_source_defaults_to_five_minutes(app, default_list):
    source_id = create_todoist_source(app, default_list)

    with app.app_context():
        task_source = TaskSource.query.get(source_id)
        assert should_auto_sync_task_source(task_source, now=utc_now()) is True


def test_sync_due_task_sources_only_runs_due_sources(app, default_list, monkeypatch):
    source_id = create_todoist_source(app, default_list)

    with app.app_context():
        task_source = TaskSource.query.get(source_id)
        task_source.last_synced_at = utc_now()
        db.session.commit()

    called = []

    def fake_sync(task_source):
        called.append(task_source.id)
        task_source.last_synced_at = utc_now()
        db.session.commit()
        return []

    monkeypatch.setattr("app.services.task_sources.sync.sync_task_source", fake_sync)

    with app.app_context():
        synced = sync_due_task_sources(now=utc_now())

    assert synced == []
    assert called == []


def test_should_auto_sync_pull_only_ticktick_source(app, default_list):
    source_id = create_ticktick_source(app, default_list)

    with app.app_context():
        task_source = TaskSource.query.get(source_id)
        assert should_auto_sync_task_source(task_source, now=utc_now()) is True
