from app.common.time import parse_iso_datetime
from app.extensions import db
from app.models import Task, TaskScheduleSuggestion


def create_llm_config(client, auth_headers):
    response = client.put(
        "/api/llm-config",
        json={
            "provider": "openai_compatible",
            "model_name": "gpt-test",
            "api_base": "https://example.com/v1",
            "api_key": "secret-key",
            "enabled": True,
            "config": {"temperature": 0.1},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.get_json()


def test_upsert_llm_config(client, auth_headers):
    data = create_llm_config(client, auth_headers)

    assert data["provider"] == "openai_compatible"
    assert data["model_name"] == "gpt-test"
    assert data["has_api_key"] is True

    get_response = client.get("/api/llm-config", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.get_json()["api_base"] == "https://example.com/v1"


def test_generate_weekly_summary(
    client, auth_headers, default_list, monkeypatch
):
    create_llm_config(client, auth_headers)

    client.post(
        "/api/tasks",
        json={
            "title": "Ship feature",
            "list_id": default_list,
            "status": "completed",
        },
        headers=auth_headers,
    )

    monkeypatch.setattr(
        "app.api.llm.generate_weekly_summary",
        lambda user, start_at=None, end_at=None, push_notify=False: {
            "summary": "本周完成了核心功能开发。",
            "task_count": 1,
            "model_name": "gpt-test",
            "start_at": "2026-03-01T00:00:00Z",
            "end_at": "2026-03-07T23:59:59Z",
            "notification": {
                "sent_count": 0,
                "sent_channels": [],
                "failed_channels": [],
            },
        },
    )

    response = client.post(
        "/api/llm/weekly-summary",
        json={"push_notify": False},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert "本周完成了核心功能开发" in response.get_json()["summary"]


def test_generate_and_accept_schedule_suggestion(
    client, auth_headers, default_list, app, monkeypatch
):
    create_llm_config(client, auth_headers)

    create_task_response = client.post(
        "/api/tasks",
        json={"title": "Write docs", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = create_task_response.get_json()["id"]
    user_id = 1

    def fake_generate_three_day_schedule(user, push_notify=False):
        with app.app_context():
            suggestion = TaskScheduleSuggestion(
                user_id=user_id,
                task_id=task_id,
                suggestion_type="three_day_plan",
                status="pending",
                proposed_start_at=parse_iso_datetime(
                    "2026-03-25T09:00:00+08:00"
                ),
                proposed_due_date=parse_iso_datetime(
                    "2026-03-25T11:00:00+08:00"
                ),
                reasoning="上午专注时间适合文档编写",
                model_name="gpt-test",
            )
            suggestion.set_raw_response(
                {
                    "task_id": task_id,
                    "proposed_start_at": "2026-03-25T09:00:00+08:00",
                    "proposed_due_date": "2026-03-25T11:00:00+08:00",
                    "reasoning": "上午专注时间适合文档编写",
                }
            )
            db.session.add(suggestion)
            db.session.commit()
            return {
                "suggestions": [suggestion.to_dict()],
                "model_name": "gpt-test",
                "notification": {
                    "sent_count": 0,
                    "sent_channels": [],
                    "failed_channels": [],
                },
            }

    monkeypatch.setattr(
        "app.api.llm.generate_three_day_schedule",
        fake_generate_three_day_schedule,
    )

    generate_response = client.post(
        "/api/llm/schedule-suggestions/generate",
        json={"push_notify": False},
        headers=auth_headers,
    )

    assert generate_response.status_code == 200
    suggestions = generate_response.get_json()["suggestions"]
    assert len(suggestions) == 1
    suggestion_id = suggestions[0]["id"]

    accept_response = client.post(
        "/api/llm/schedule-suggestions/{0}/accept".format(suggestion_id),
        headers=auth_headers,
    )
    assert accept_response.status_code == 200
    assert accept_response.get_json()["status"] == "accepted"

    task_response = client.get(
        "/api/tasks/{0}".format(task_id),
        headers=auth_headers,
    )
    assert task_response.status_code == 200
    task_data = task_response.get_json()
    assert task_data["start_at"].startswith("2026-03-25T09:00:00")
    assert task_data["due_date"].startswith("2026-03-25T11:00:00")


def test_reject_schedule_suggestion(client, auth_headers, default_list, app):
    create_llm_config(client, auth_headers)

    create_task_response = client.post(
        "/api/tasks",
        json={"title": "Refactor code", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = create_task_response.get_json()["id"]

    from datetime import datetime
    user_id = 1

    with app.app_context():
        suggestion = TaskScheduleSuggestion(
            user_id=user_id,
            task_id=task_id,
            suggestion_type="three_day_plan",
            status="pending",
            proposed_start_at=datetime(2026, 3, 26, 14, 0, 0),
            proposed_due_date=datetime(2026, 3, 26, 16, 0, 0),
            reasoning="下午安排重构更连续",
            model_name="gpt-test",
        )
        suggestion.set_raw_response({})
        db.session.add(suggestion)
        db.session.commit()
        suggestion_id = suggestion.id

    response = client.post(
        "/api/llm/schedule-suggestions/{0}/reject".format(suggestion_id),
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "rejected"
