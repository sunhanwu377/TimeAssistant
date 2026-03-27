import json

from app.extensions import db
from app.models import LLMConfig, Task, User
from app.services.llm import generate_three_day_schedule


def test_get_and_update_user_preferences(client, auth_headers):
    get_response = client.get("/api/user-preferences", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.get_json()["preference"]["weekday_work_morning_start"] == "09:00"
    assert get_response.get_json()["preference"]["week_start_day"] == "monday"

    update_response = client.put(
        "/api/user-preferences",
        json={
                "learning_enabled": True,
                "preference": {
                "week_start_day": "sunday",
                "weekday_work_morning_start": "08:30",
                "weekday_work_morning_end": "11:30",
                "weekday_work_afternoon_start": "14:00",
                "weekday_work_afternoon_end": "17:30",
                "weekday_study_start": "20:00",
                "weekday_study_end": "22:00",
                "weekend_leisure_start": "15:00",
                "weekend_leisure_end": "23:00",
                "holiday_leisure_start": "11:00",
                "holiday_leisure_end": "23:30",
                "planning_notes": "周三晚上适合学习，午休尽量保留。",
            },
        },
        headers=auth_headers,
    )
    assert update_response.status_code == 200
    data = update_response.get_json()
    assert data["learning_enabled"] is True
    assert data["preference"]["planning_horizon_days"] == 3
    assert data["preference"]["week_start_day"] == "sunday"
    assert data["preference"]["weekday_work_morning_start"] == "08:30"
    assert data["preference"]["planning_notes"] == "周三晚上适合学习，午休尽量保留。"


def test_generate_three_day_schedule_includes_user_preferences(
    app,
    user,
    default_list,
    client,
    auth_headers,
    monkeypatch,
):
    app.config["APP_TIMEZONE"] = "+1"
    client.put(
        "/api/user-preferences",
        json={
                "learning_enabled": True,
                "preference": {
                "weekday_work_morning_start": "08:30",
                "weekday_work_morning_end": "11:30",
                "weekday_work_afternoon_start": "14:00",
                "weekday_work_afternoon_end": "17:30",
                "weekday_study_start": "20:00",
                "weekday_study_end": "22:00",
                "weekend_leisure_start": "15:00",
                "weekend_leisure_end": "23:00",
                "holiday_leisure_start": "11:00",
                "holiday_leisure_end": "23:30",
                "planning_horizon_days": 5,
                "planning_notes": "午休尽量不排会。",
            },
        },
        headers=auth_headers,
    )

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({})
        db.session.add(llm_config)

        task = Task(
            title="Study linear algebra",
            list_id=default_list,
            user_id=user,
            start_at=None,
            due_date=None,
        )
        db.session.add(task)
        db.session.commit()

        captured = {}

        def fake_call_llm(config, messages, expect_json=False):
            captured["messages"] = messages
            return {
                "content": (
                    '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-26T20:00:00+01:00","proposed_due_date":"2026-03-26T21:30:00+01:00","reasoning":"根据学习时段安排"}]}'
                    % task.id
                ),
                "usage": {"prompt_tokens": 6, "completion_tokens": 8, "total_tokens": 14},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)
        generate_three_day_schedule(db.session.get(User, user))

        user_payload = json.loads(captured["messages"][1]["content"])
        assert user_payload["user_preference"]["preference"]["weekday_work_morning_start"] == "08:30"
        assert user_payload["user_preference"]["preference"]["planning_horizon_days"] == 5
        assert user_payload["user_preference"]["preference"]["planning_notes"] == "午休尽量不排会。"
        assert user_payload["current_system_timezone"] == "+1"
        assert user_payload["current_system_time"].endswith("+01:00")
        assert "learning_context" in user_payload
        assert "recent_tasks" in user_payload["learning_context"]
