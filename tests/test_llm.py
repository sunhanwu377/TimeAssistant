import json
from datetime import timedelta

from app.common.time import parse_iso_datetime
from app.extensions import db
from app.models import (
    PlanProposal,
    Task,
    TaskScheduleSuggestion,
    UserPreference,
    WeeklySummaryReport,
)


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


def test_upsert_deepseek_llm_config(client, auth_headers):
    response = client.put(
        "/api/llm-config",
        json={
            "provider": "deepseek",
            "model_name": "deepseek-chat",
            "api_base": "https://api.deepseek.com/v1",
            "api_key": "secret-key",
            "enabled": True,
            "config": {"temperature": 0.3},
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["provider"] == "deepseek"


def test_parse_natural_language_task_with_llm_preserves_wall_clock_time(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, User
    from app.services.llm import parse_natural_language_task_with_llm

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)
        db.session.commit()

        parsed_payload = {
            "title": "和产品过需求",
            "target_list_name": "Inbox",
            "priority": "medium",
            "tags": ["meeting"],
            "estimated_duration_minutes": 45,
            "start_at": "2026-03-30T19:00:00+01:00",
            "due_date": "2026-03-30T19:45:00+01:00",
            "reminder_at": None,
        }

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda config, messages, expect_json=False: {
                "content": json.dumps(parsed_payload, ensure_ascii=True),
                "usage": {"prompt_tokens": 4, "completion_tokens": 6, "total_tokens": 10},
            },
        )

        current_user = db.session.get(User, user)
        result = parse_natural_language_task_with_llm(
            current_user,
            "今晚19点和产品过需求，45 分钟，放到工作清单 #meeting",
            fallback_list_id=default_list,
        )

        assert result["task_payload"]["start_at"].startswith("2026-03-30T19:00:00")
        assert result["task_payload"]["due_date"].startswith("2026-03-30T19:45:00")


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


def test_generate_weekly_summary_does_not_regenerate_existing_report(
    app, user, default_list, monkeypatch
):
    from app.models import LLMConfig, User
    from app.services.llm import generate_weekly_summary

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        db.session.add(llm_config)
        db.session.add(Task(title="Weekly task", list_id=default_list, user_id=user))
        db.session.commit()

        call_count = {"count": 0}

        def fake_call_llm(*args, **kwargs):
            call_count["count"] += 1
            return {
                "content": (
                    "# 本周总结\n\n"
                    "| 指标 | 数值 |\n"
                    "| --- | --- |\n"
                    "| 完成任务 | 1 |\n"
                    "| 待处理任务 | 0 |\n\n"
                    "**执行评价**\n"
                ),
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)

        current_user = db.session.get(User, user)
        start_at = parse_iso_datetime("2026-03-23T00:00:00+08:00")
        end_at = parse_iso_datetime("2026-03-29T23:59:59+08:00")

        first_result = generate_weekly_summary(current_user, start_at=start_at, end_at=end_at)
        second_result = generate_weekly_summary(current_user, start_at=start_at, end_at=end_at)

        assert first_result["already_exists"] is False
        assert second_result["already_exists"] is True
        assert "本周总结" in second_result["summary"]
        assert first_result["html_summary"]
        assert "<table>" in first_result["html_summary"]
        assert first_result["total_tokens"] == 30
        assert call_count["count"] == 1
        assert WeeklySummaryReport.query.count() == 1


def test_resolve_next_plan_window_does_not_regenerate_rejected_scheduled_plan_within_horizon(
    app, user, monkeypatch
):
    from app.models import PlanProposal, User
    from app.services.llm import _resolve_next_plan_window

    with app.app_context():
        preference = UserPreference(user_id=user)
        preference.set_preference({"planning_horizon_days": 3})
        db.session.add(preference)
        db.session.add(
            PlanProposal(
                user_id=user,
                proposal_type="plan_window_batch",
                status="rejected",
                delivery_kind="scheduled",
                window_start_at=parse_iso_datetime("2026-03-29T00:00:00+08:00"),
                window_end_at=parse_iso_datetime("2026-03-31T23:59:59+08:00"),
                title="三日工作规划",
                model_name="gpt-test",
            )
        )
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-03-29T12:00:00+08:00"),
        )

        window_start_at, window_end_at = _resolve_next_plan_window(
            db.session.get(User, user)
        )

        assert window_start_at is None
        assert window_end_at is None


def test_resolve_next_plan_window_generates_after_scheduled_horizon_expires(
    app, user, monkeypatch
):
    from app.models import PlanProposal, User
    from app.services.llm import _resolve_next_plan_window

    with app.app_context():
        preference = UserPreference(user_id=user)
        preference.set_preference({"planning_horizon_days": 3})
        db.session.add(preference)
        db.session.add(
            PlanProposal(
                user_id=user,
                proposal_type="plan_window_batch",
                status="accepted",
                delivery_kind="scheduled",
                window_start_at=parse_iso_datetime("2026-03-29T00:00:00+08:00"),
                window_end_at=parse_iso_datetime("2026-03-31T23:59:59+08:00"),
                title="三日工作规划",
                model_name="gpt-test",
            )
        )
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-04-01T12:00:00+08:00"),
        )

        window_start_at, window_end_at = _resolve_next_plan_window(
            db.session.get(User, user)
        )

        assert window_start_at == parse_iso_datetime("2026-04-02T00:00:00+08:00")
        assert window_end_at == parse_iso_datetime("2026-04-04T23:59:59.999999+08:00")


def test_send_scheduled_plan_proposals_skips_active_rejected_window(
    app, user, default_list, monkeypatch
):
    from app.models import LLMConfig
    from app.services.llm import send_scheduled_plan_proposals

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)
        preference = UserPreference(user_id=user)
        preference.set_preference({"planning_horizon_days": 3})
        db.session.add(preference)
        db.session.add(Task(title="Prepare roadmap", list_id=default_list, user_id=user))
        db.session.add(
            PlanProposal(
                user_id=user,
                proposal_type="plan_window_batch",
                status="rejected",
                delivery_kind="scheduled",
                window_start_at=parse_iso_datetime("2026-03-29T00:00:00+08:00"),
                window_end_at=parse_iso_datetime("2026-03-31T23:59:59+08:00"),
                title="三日工作规划",
                model_name="gpt-test",
            )
        )
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-03-29T12:00:00+08:00"),
        )
        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("LLM should not be called")),
        )

        result = send_scheduled_plan_proposals()

        assert result["processed"] == []
        assert PlanProposal.query.count() == 1


def test_weekly_summary_stats_distinguish_on_time_and_late_completion(
    app, user, default_list
):
    from app.services.llm import _build_task_snapshot, _build_weekly_summary_stats

    with app.app_context():
        on_time_task = Task(
            title="On time task",
            list_id=default_list,
            user_id=user,
            status="completed",
            due_date=parse_iso_datetime("2099-03-27T18:00:00+08:00"),
            completed_at=parse_iso_datetime("2099-03-27T17:00:00+08:00"),
        )
        late_task = Task(
            title="Late task",
            list_id=default_list,
            user_id=user,
            status="completed",
            due_date=parse_iso_datetime("2026-03-23T18:00:00+08:00"),
            completed_at=parse_iso_datetime("2026-03-24T10:00:00+08:00"),
            reschedule_count=2,
        )
        db.session.add(on_time_task)
        db.session.add(late_task)
        db.session.commit()

        task_snapshots = [
            _build_task_snapshot(on_time_task),
            _build_task_snapshot(late_task),
        ]
        stats = _build_weekly_summary_stats(
            task_snapshots,
            parse_iso_datetime("2026-03-29T23:59:59+08:00"),
        )

        assert stats["completed_task_count"] == 2
        assert stats["completed_on_time_count"] == 1
        assert stats["completed_late_count"] == 1
        assert stats["reschedule_count"] == 2
        assert stats["quality_metrics"]["late_completion_rate"] == 0.5
        assert stats["quality_metrics"]["plan_hit_rate"] == 0.5


def test_send_scheduled_weekly_summaries_respects_user_week_start_day(
    app, user, monkeypatch
):
    from app.models import LLMConfig
    from app.services.llm import send_scheduled_weekly_summaries

    with app.app_context():
        config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        db.session.add(config)
        preference = UserPreference(user_id=user, learning_enabled=False)
        preference.set_preference({"week_start_day": "sunday"})
        db.session.add(preference)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-03-28T10:00:00+08:00"),
        )

        captured = {}

        def fake_generate_weekly_summary(current_user, start_at=None, end_at=None, **kwargs):
            captured["user_id"] = current_user.id
            captured["start_at"] = start_at
            captured["end_at"] = end_at
            return {
                "start_at": "2026-03-22T00:00:00+08:00",
                "end_at": "2026-03-28T23:59:59+08:00",
                "already_exists": False,
                "email_sent": False,
            }

        monkeypatch.setattr(
            "app.services.llm.generate_weekly_summary",
            fake_generate_weekly_summary,
        )

        result = send_scheduled_weekly_summaries()

        assert len(result["processed"]) == 1
        assert captured["user_id"] == user
        assert captured["start_at"] == parse_iso_datetime("2026-03-22T00:00:00+08:00")
        assert captured["end_at"] == parse_iso_datetime("2026-03-28T23:59:59.999999+08:00")


def test_generate_weekly_summary_uses_user_week_window_and_context(
    app, user, default_list, monkeypatch
):
    from app.models import LLMConfig
    from app.services.llm import generate_weekly_summary

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        db.session.add(llm_config)
        preference = UserPreference(user_id=user, learning_enabled=False)
        preference.set_preference({"week_start_day": "sunday"})
        db.session.add(preference)
        db.session.add(Task(title="Weekly task", list_id=default_list, user_id=user))
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-03-27T10:00:00+08:00"),
        )

        captured = {}

        def fake_call_llm(config, messages, expect_json=False):
            payload = json.loads(messages[1]["content"])
            captured["start_at"] = payload["start_at"]
            captured["end_at"] = payload["end_at"]
            captured["week_context"] = payload["week_context"]
            captured["weekly_stats"] = payload["weekly_stats"]
            captured["planning_quality"] = payload["planning_quality"]
            return {
                "content": "# 本周总结\n\n| 指标 | 数值 |\n| --- | --- |\n| 完成任务 | 0 |",
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)

        result = generate_weekly_summary(llm_config.user)

        assert captured["start_at"] == "2026-03-22T00:00:00+08:00"
        assert captured["end_at"] == "2026-03-28T23:59:59+08:00"
        assert captured["week_context"]["week_start_day"] == "sunday"
        assert captured["week_context"]["weekend_days"] == ["周五", "周六"]
        assert "quality_metrics" in captured["weekly_stats"]
        assert captured["planning_quality"] == captured["weekly_stats"]["quality_metrics"]
        assert result["start_at"] == "2026-03-22T00:00:00+08:00"
        assert result["end_at"] == "2026-03-28T23:59:59+08:00"
        assert "weekly_stats" in result


def test_send_scheduled_weekly_summaries_skips_users_before_their_week_end(
    app, user, monkeypatch
):
    from app.models import LLMConfig
    from app.services.llm import send_scheduled_weekly_summaries

    with app.app_context():
        config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        db.session.add(config)
        db.session.add(UserPreference(user_id=user, learning_enabled=False))
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm.utc_now",
            lambda: parse_iso_datetime("2026-03-28T10:00:00+08:00"),
        )

        calls = {"count": 0}

        def fake_generate_weekly_summary(current_user, start_at=None, end_at=None, **kwargs):
            calls["count"] += 1
            return {}

        monkeypatch.setattr(
            "app.services.llm.generate_weekly_summary",
            fake_generate_weekly_summary,
        )

        result = send_scheduled_weekly_summaries()

        assert result["processed"] == []
        assert calls["count"] == 0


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
                suggestion_type="plan_window",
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


def test_plan_proposal_generate_requires_new_inbox_task_or_rejection(
    client, auth_headers, default_list, monkeypatch
):
    create_llm_config(client, auth_headers)

    task_response = client.post(
        "/api/tasks",
        json={"title": "Prepare roadmap", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]

    monkeypatch.setattr(
        "app.services.llm._call_llm",
        lambda *args, **kwargs: {
            "content": (
                '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-27T09:00:00+08:00","proposed_due_date":"2026-03-27T11:00:00+08:00","target_list_name":"Inbox","proposed_priority":"high","needs_reminder":true,"reasoning":"集中处理"}]}'
                % task_id
            ),
            "usage": {"prompt_tokens": 11, "completion_tokens": 22, "total_tokens": 33},
        },
    )
    monkeypatch.setattr(
        "app.services.llm.send_email_message_to_user",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "app.services.llm.push_message_for_user",
        lambda *args, **kwargs: {
            "sent_count": 0,
            "sent_channels": [],
            "failed_channels": [],
        },
    )
    monkeypatch.setattr(
        "app.services.llm.get_enabled_notification_providers_for_user",
        lambda user_id: [],
    )

    first_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    assert first_response.status_code == 200

    blocked_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    assert blocked_response.status_code == 400
    assert "收集箱" in blocked_response.get_json()["message"]

    client.post(
        "/api/tasks",
        json={"title": "New inbox task", "list_id": default_list},
        headers=auth_headers,
    )
    allowed_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    assert allowed_response.status_code == 200


def test_plan_proposal_generate_allowed_after_week_start_preference_changes(
    client, auth_headers, default_list, monkeypatch
):
    create_llm_config(client, auth_headers)

    task_response = client.post(
        "/api/tasks",
        json={"title": "Prepare roadmap", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]
    llm_calls = {"count": 0}

    def fake_call_llm(*args, **kwargs):
        llm_calls["count"] += 1
        return {
            "content": (
                '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-27T09:00:00+08:00","proposed_due_date":"2026-03-27T11:00:00+08:00","target_list_name":"Inbox","proposed_priority":"high","needs_reminder":true,"reasoning":"第%d次生成"}]}'
                % (task_id, llm_calls["count"])
            ),
            "usage": {"prompt_tokens": 11, "completion_tokens": 22, "total_tokens": 33},
        }

    monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)
    monkeypatch.setattr(
        "app.services.llm.send_email_message_to_user",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "app.services.llm.push_message_for_user",
        lambda *args, **kwargs: {
            "sent_count": 0,
            "sent_channels": [],
            "failed_channels": [],
        },
    )
    monkeypatch.setattr(
        "app.services.llm.get_enabled_notification_providers_for_user",
        lambda user_id: [],
    )

    first_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    assert first_response.status_code == 200
    first_payload = first_response.get_json()
    assert first_payload["raw_response"]["planning_context"]["week_context"]["week_start_day"] == "monday"

    client.put(
        "/api/user-preferences",
        json={
            "learning_enabled": False,
            "preference": {
                "planning_horizon_days": 3,
                "week_start_day": "sunday",
                "weekday_work_morning_start": "09:00",
                "weekday_work_morning_end": "12:00",
                "weekday_work_afternoon_start": "14:00",
                "weekday_work_afternoon_end": "18:00",
                "weekday_study_start": "19:00",
                "weekday_study_end": "21:00",
                "weekend_leisure_start": "14:00",
                "weekend_leisure_end": "22:00",
                "holiday_leisure_start": "10:00",
                "holiday_leisure_end": "22:00",
                "planning_notes": "",
            },
        },
        headers=auth_headers,
    )

    state_response = client.get(
        "/api/llm/plan-proposals/state",
        headers=auth_headers,
    )
    assert state_response.status_code == 200
    state_payload = state_response.get_json()
    assert state_payload["can_generate"] is True
    assert state_payload["has_preference_changes"] is True
    assert "规划偏好" in state_payload["reason"]

    second_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    assert second_response.status_code == 200
    second_payload = second_response.get_json()

    assert second_payload["id"] != first_payload["id"]
    assert second_payload["raw_response"]["planning_context"]["week_context"]["week_start_day"] == "sunday"
    assert llm_calls["count"] == 2


def test_reject_plan_proposal_stores_feedback(client, auth_headers, default_list, monkeypatch):
    create_llm_config(client, auth_headers)

    task_response = client.post(
        "/api/tasks",
        json={"title": "Draft update", "list_id": default_list},
        headers=auth_headers,
    )
    task_id = task_response.get_json()["id"]

    monkeypatch.setattr(
        "app.services.llm._call_llm",
        lambda *args, **kwargs: {
            "content": (
                '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-27T13:00:00+08:00","proposed_due_date":"2026-03-27T15:00:00+08:00","target_list_name":"Inbox","proposed_priority":"high","needs_reminder":false,"reasoning":"下午安排"}]}'
                % task_id
            ),
            "usage": {"prompt_tokens": 9, "completion_tokens": 18, "total_tokens": 27},
        },
    )
    monkeypatch.setattr(
        "app.services.llm.send_email_message_to_user",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "app.services.llm.push_message_for_user",
        lambda *args, **kwargs: {
            "sent_count": 0,
            "sent_channels": [],
            "failed_channels": [],
        },
    )
    monkeypatch.setattr(
        "app.services.llm.get_enabled_notification_providers_for_user",
        lambda user_id: [],
    )

    proposal_response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )
    proposal_id = proposal_response.get_json()["id"]

    reject_response = client.post(
        f"/api/llm/plan-proposals/{proposal_id}/reject",
        json={"feedback": "上午留给深度工作，下午不要超过两小时"},
        headers=auth_headers,
    )

    assert reject_response.status_code == 200
    payload = reject_response.get_json()
    assert payload["status"] == "rejected"
    assert payload["raw_response"]["rejection_feedback"] == "上午留给深度工作，下午不要超过两小时"


def test_generate_schedule_uses_previous_rejected_plan_as_multi_turn_context(
    app, user, default_list, monkeypatch
):
    from app.models import LLMConfig, User
    from app.services.llm import generate_three_day_schedule

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        task = Task(
            title="Prepare roadmap",
            list_id=default_list,
            user_id=user,
        )
        db.session.add(task)
        db.session.flush()

        proposal = PlanProposal(
            user_id=user,
            proposal_type="plan_window_batch",
            status="rejected",
            delivery_kind="manual",
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00+08:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59+08:00"),
            title="三日工作规划",
            summary="上一轮预案摘要",
            model_name="gpt-test",
            responded_at=parse_iso_datetime("2026-03-26T18:00:00+08:00"),
        )
        proposal.set_raw_response(
            {
                "fixed_task_ids": [],
                "rejection_feedback": "上午不要排会，下午任务块不要超过两小时",
            }
        )
        db.session.add(proposal)
        db.session.flush()

        suggestion = TaskScheduleSuggestion(
            user_id=user,
            proposal_id=proposal.id,
            task_id=task.id,
            suggestion_type="plan_window",
            status="rejected",
            proposed_start_at=parse_iso_datetime("2026-03-27T13:00:00+08:00"),
            proposed_due_date=parse_iso_datetime("2026-03-27T16:00:00+08:00"),
            proposed_priority="high",
            proposed_notify_enabled=False,
            reasoning="上一轮安排在下午",
            model_name="gpt-test",
        )
        suggestion.set_raw_response({})
        db.session.add(suggestion)
        db.session.commit()

        captured = {}

        def fake_call_llm(config, messages, expect_json=False):
            captured["messages"] = messages
            return {
                "content": '{"suggestions":[]}',
                "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)

        generate_three_day_schedule(db.session.get(User, user))

        assert len(captured["messages"]) == 4
        assert captured["messages"][1]["role"] == "assistant"
        assert captured["messages"][2]["role"] == "user"

        previous_plan_payload = json.loads(captured["messages"][1]["content"])
        feedback_payload = json.loads(captured["messages"][2]["content"])
        current_payload = json.loads(captured["messages"][3]["content"])

        assert previous_plan_payload["previous_rejected_plan"]["proposal_id"] == proposal.id
        assert previous_plan_payload["previous_rejected_plan"]["suggestions"][0]["task_title"] == "Prepare roadmap"
        assert feedback_payload["feedback_on_previous_plan"] == "上午不要排会，下午任务块不要超过两小时"
        assert current_payload["rejection_feedback"] == "上午不要排会，下午任务块不要超过两小时"


def test_plan_proposal_generation_failure_does_not_persist_failed_record(
    client, auth_headers, default_list, monkeypatch
):
    create_llm_config(client, auth_headers)

    client.post(
        "/api/tasks",
        json={"title": "Prepare roadmap", "list_id": default_list},
        headers=auth_headers,
    )

    monkeypatch.setattr(
        "app.services.llm._call_llm",
        lambda *args, **kwargs: (_ for _ in ()).throw(ValueError("LLM timed out")),
    )

    response = client.post(
        "/api/llm/plan-proposals/generate",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "LLM timed out"
    assert PlanProposal.query.count() == 0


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
            suggestion_type="plan_window",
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


def test_generate_schedule_ignores_fully_scheduled_tasks_and_keeps_partial_time(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, TaskList, User
    from app.services.llm import generate_three_day_schedule

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        fixed_task = Task(
            title="Fixed slot",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-25T09:00:00+08:00"),
            due_date=parse_iso_datetime("2026-03-25T10:00:00+08:00"),
        )
        partial_task = Task(
            title="Need due date only",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-26T14:00:00+08:00"),
        )
        work_list = TaskList(name="工作", description="", user_id=user)
        db.session.add(work_list)
        db.session.add_all([fixed_task, partial_task])
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": (
                    '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-26T14:00:00+08:00","proposed_due_date":"2026-03-26T16:00:00+08:00","target_list_name":"工作","proposed_priority":"medium","needs_reminder":true,"reasoning":"补齐结束时间"}]}'
                    % partial_task.id
                ),
                "usage": {"prompt_tokens": 8, "completion_tokens": 12, "total_tokens": 20},
            },
        )

        result = generate_three_day_schedule(db.session.get(User, user))
        assert len(result["suggestions"]) == 1
        suggestion = TaskScheduleSuggestion.query.one()
        assert suggestion.task_id == partial_task.id
        assert suggestion.proposed_start_at == partial_task.start_at
        assert suggestion.proposed_due_date == parse_iso_datetime(
            "2026-03-26T16:00:00+08:00"
        )
        assert suggestion.proposed_priority == "medium"
        assert suggestion.proposed_list_id == work_list.id
        assert suggestion.proposed_notify_enabled is True


def test_generate_schedule_payload_contains_estimated_duration_minutes(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, User
    from app.services.llm import generate_three_day_schedule

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        task = Task(
            title="Write proposal",
            list_id=default_list,
            user_id=user,
            estimated_duration_minutes=90,
        )
        db.session.add(task)
        db.session.commit()

        captured = {}

        def fake_call_llm(config, messages, expect_json=False):
            captured["payload"] = json.loads(messages[-1]["content"])
            return {
                "content": '{"suggestions":[]}',
                "usage": {"prompt_tokens": 4, "completion_tokens": 6, "total_tokens": 10},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)

        generate_three_day_schedule(db.session.get(User, user))

        assert (
            captured["payload"]["tasks_needing_schedule"][0]["estimated_duration_minutes"]
            == 90
        )


def test_generate_schedule_payload_contains_window_capacity(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, User
    from app.services.llm import generate_three_day_schedule

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        task = Task(
            title="Write proposal",
            list_id=default_list,
            user_id=user,
            estimated_duration_minutes=90,
        )
        db.session.add(task)
        db.session.commit()

        captured = {}

        def fake_call_llm(config, messages, expect_json=False):
            captured["payload"] = json.loads(messages[-1]["content"])
            return {
                "content": '{"suggestions":[]}',
                "usage": {"prompt_tokens": 4, "completion_tokens": 6, "total_tokens": 10},
            }

        monkeypatch.setattr("app.services.llm._call_llm", fake_call_llm)

        generate_three_day_schedule(db.session.get(User, user))

        assert "today_capacity" in captured["payload"]
        assert "window_capacity" in captured["payload"]
        assert captured["payload"]["window_capacity"]["days"]


def test_plan_proposal_marks_capacity_overload(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, User
    from app.services.llm import create_three_day_plan_proposal

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        tasks = []
        for index in range(10):
            task = Task(
                title="Task {0}".format(index + 1),
                list_id=default_list,
                user_id=user,
                estimated_duration_minutes=60,
            )
            tasks.append(task)
            db.session.add(task)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": json.dumps(
                    {
                        "suggestions": [
                            {
                                "task_id": task.id,
                                "proposed_start_at": "2026-03-27T09:00:00+08:00",
                                "proposed_due_date": "2026-03-27T10:00:00+08:00",
                                "target_list_name": "工作",
                                "proposed_priority": "medium",
                                "needs_reminder": False,
                                "reasoning": "集中处理",
                            }
                            for task in tasks
                        ]
                    },
                    ensure_ascii=True,
                ),
                "usage": {"prompt_tokens": 10, "completion_tokens": 12, "total_tokens": 22},
            },
        )
        monkeypatch.setattr(
            "app.services.llm._resolve_proposed_list_id",
            lambda user_id, task, target_list_name: task.list_id,
        )

        payload = create_three_day_plan_proposal(
            db.session.get(User, user),
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00+08:00"),
            window_end_at=parse_iso_datetime("2026-03-27T23:59:59+08:00"),
            delivery_kind="manual",
        )

        assert payload["raw_response"]["capacity_overview"]["has_overload"] is True
        assert payload["raw_response"]["capacity_overview"]["overloaded_days"][0]["over_capacity_minutes"] == 60


def test_plan_proposal_includes_reasoning_for_suggestions_and_deferred_tasks(
    app,
    user,
    default_list,
    monkeypatch,
):
    from app.models import LLMConfig, User
    from app.services.llm import create_three_day_plan_proposal

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        first_task = Task(
            title="Write proposal",
            list_id=default_list,
            user_id=user,
            priority="high",
            estimated_duration_minutes=90,
            due_date=parse_iso_datetime("2026-03-27T18:00:00+08:00"),
        )
        second_task = Task(
            title="Review notes",
            list_id=default_list,
            user_id=user,
            priority="medium",
            estimated_duration_minutes=60,
        )
        db.session.add(first_task)
        db.session.add(second_task)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": json.dumps(
                    {
                        "suggestions": [
                            {
                                "task_id": first_task.id,
                                "proposed_start_at": "2026-03-27T09:00:00+08:00",
                                "proposed_due_date": "2026-03-27T10:30:00+08:00",
                                "target_list_name": "工作",
                                "proposed_priority": "high",
                                "needs_reminder": True,
                                "reasoning": "因为截止时间在今天晚些时候，且优先级高，所以优先放在上午专注时段处理。",
                            }
                        ],
                        "deferred_tasks": [
                            {
                                "task_id": second_task.id,
                                "reasoning": "当前容量优先留给更紧急任务，且这项任务优先级更低，所以延后到后续周期。",
                            }
                        ],
                    },
                    ensure_ascii=True,
                ),
                "usage": {"prompt_tokens": 9, "completion_tokens": 11, "total_tokens": 20},
            },
        )
        monkeypatch.setattr(
            "app.services.llm._resolve_proposed_list_id",
            lambda user_id, task, target_list_name: task.list_id,
        )

        payload = create_three_day_plan_proposal(
            db.session.get(User, user),
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00+08:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59+08:00"),
            delivery_kind="manual",
        )

        assert payload["suggestions"][0]["reasoning"]
        deferred_tasks = payload["raw_response"]["deferred_tasks"]
        assert len(deferred_tasks) == 1
        assert deferred_tasks[0]["id"] == second_task.id
        assert "容量" in deferred_tasks[0]["reasoning"]


def test_generate_schedule_does_not_move_task_to_inbox(app, user, default_list, monkeypatch):
    from app.models import LLMConfig, TaskList, User
    from app.services.llm import generate_three_day_schedule

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        inbox_task = Task(
            title="Inbox candidate",
            list_id=default_list,
            user_id=user,
        )
        work_list = TaskList(name="工作", description="", user_id=user)
        db.session.add(work_list)
        db.session.add(inbox_task)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": (
                    '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-26T10:00:00+08:00","proposed_due_date":"2026-03-26T12:00:00+08:00","target_list_name":"Inbox","proposed_priority":"medium","needs_reminder":false,"reasoning":"错误地想放回收集箱"}]}'
                    % inbox_task.id
                ),
                "usage": {"prompt_tokens": 6, "completion_tokens": 10, "total_tokens": 16},
            },
        )

        result = generate_three_day_schedule(db.session.get(User, user))
        assert len(result["suggestions"]) == 1
        suggestion = TaskScheduleSuggestion.query.one()
        assert suggestion.proposed_list_id == default_list


def test_fixed_inbox_task_can_get_ai_list_assignment(app, user, default_list, monkeypatch):
    from app.models import LLMConfig, TaskList, User
    from app.services.llm import generate_three_day_schedule
    from app.common.time import serialize_datetime, utc_now

    with app.app_context():
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)

        work_list = TaskList(name="工作", description="", user_id=user)
        db.session.add(work_list)
        db.session.flush()

        start_at = utc_now() + timedelta(hours=1)
        due_date = start_at + timedelta(hours=1)
        inbox_fixed_task = Task(
            title="Inbox fixed slot",
            list_id=default_list,
            user_id=user,
            start_at=start_at,
            due_date=due_date,
        )
        db.session.add(inbox_fixed_task)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": (
                    '{"suggestions":[{"task_id":%d,"proposed_start_at":"%s","proposed_due_date":"%s","target_list_name":"工作","proposed_priority":"medium","needs_reminder":false,"reasoning":"保留固定时间，只调整清单"}]}'
                    % (
                        inbox_fixed_task.id,
                        serialize_datetime(start_at),
                        serialize_datetime(due_date),
                    )
                ),
                "usage": {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18},
            },
        )

        result = generate_three_day_schedule(db.session.get(User, user))
        assert len(result["suggestions"]) == 1
        suggestion = TaskScheduleSuggestion.query.one()
        assert suggestion.task_id == inbox_fixed_task.id
        assert suggestion.proposed_start_at == inbox_fixed_task.start_at
        assert suggestion.proposed_due_date == inbox_fixed_task.due_date
        assert suggestion.proposed_list_id == work_list.id


def test_accept_schedule_suggestion_preserves_existing_start_at(app, user, default_list):
    from app.models import TaskList
    from app.services.llm import accept_schedule_suggestion

    with app.app_context():
        life_list = TaskList(name="生活", description="", user_id=user)
        db.session.add(life_list)
        db.session.flush()
        task = Task(
            title="Partial task",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-25T13:00:00+08:00"),
        )
        db.session.add(task)
        db.session.flush()

        suggestion = TaskScheduleSuggestion(
            user_id=user,
            task_id=task.id,
            suggestion_type="plan_window",
            status="pending",
            proposed_start_at=parse_iso_datetime("2026-03-25T09:00:00+08:00"),
            proposed_due_date=parse_iso_datetime("2026-03-25T15:00:00+08:00"),
            proposed_list_id=life_list.id,
            proposed_priority="high",
            reasoning="补齐时间",
            model_name="gpt-test",
        )
        suggestion.set_raw_response({})
        db.session.add(suggestion)
        db.session.commit()

        accept_schedule_suggestion(suggestion)
        db.session.refresh(task)

        assert task.start_at == parse_iso_datetime("2026-03-25T13:00:00+08:00")
        assert task.due_date == parse_iso_datetime("2026-03-25T15:00:00+08:00")
        assert task.estimated_duration_minutes == 120
        assert task.list_id == life_list.id
        assert task.priority == "high"


def test_public_plan_proposal_accept_link(client, app, user, default_list, monkeypatch):
    from app.models import LLMConfig, User
    from app.services.llm import create_three_day_plan_proposal

    with app.app_context():
        app.config["APP_BASE_URL"] = "http://localhost:5001"
        llm_config = LLMConfig(
            user_id=user,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        llm_config.set_config({"temperature": 0.1})
        db.session.add(llm_config)
        task = Task(title="Plan me", list_id=default_list, user_id=user)
        db.session.add(task)
        db.session.commit()

        monkeypatch.setattr(
            "app.services.llm._call_llm",
            lambda *args, **kwargs: {
                "content": (
                    '{"suggestions":[{"task_id":%d,"proposed_start_at":"2026-03-27T09:00:00+08:00","proposed_due_date":"2026-03-27T10:00:00+08:00","needs_reminder":true,"reasoning":"上午处理"}]}'
                    % task.id
                ),
                "usage": {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16},
            },
        )
        monkeypatch.setattr(
            "app.services.llm.send_email_message_to_user",
            lambda *args, **kwargs: None,
        )
        monkeypatch.setattr(
            "app.services.llm.push_message_for_user",
            lambda *args, **kwargs: {
                "sent_count": 0,
                "sent_channels": [],
                "failed_channels": [],
            },
        )
        monkeypatch.setattr(
            "app.services.llm.get_enabled_notification_providers_for_user",
            lambda user_id: [],
        )

        payload = create_three_day_plan_proposal(
            db.session.get(User, user),
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00+08:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59+08:00"),
            delivery_kind="manual",
        )
        proposal = db.session.get(PlanProposal, payload["id"])
        assert proposal.status == "pending"

        from app.services.llm import _build_plan_proposal_token

        response = client.get(
            "/api/llm/plan-proposals/respond",
            query_string={
                "token": _build_plan_proposal_token(proposal, "accept"),
                "action": "accept",
            },
        )

        assert response.status_code == 200
        db.session.refresh(proposal)
        db.session.refresh(task)
        assert proposal.status == "accepted"
        assert task.start_at == parse_iso_datetime("2026-03-27T09:00:00+08:00")
        assert task.due_date == parse_iso_datetime("2026-03-27T10:00:00+08:00")
        assert task.estimated_duration_minutes == 60


def test_plan_email_content_uses_metadata_instead_of_raw_reasoning(app, user, default_list):
    from app.models import PlanProposal, TaskList
    from app.services.llm import _build_plan_email_content

    with app.app_context():
        task_list = TaskList.query.get(default_list)
        proposal = PlanProposal(
            user_id=user,
            proposal_type="plan_window_batch",
            status="pending",
            delivery_kind="manual",
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00+08:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59+08:00"),
            title="三日工作规划",
            summary="测试摘要",
            model_name="gpt-test",
        )
        db.session.add(proposal)
        db.session.flush()

        task = Task(
            title="Write report",
            list_id=task_list.id,
            user_id=user,
            priority="high",
        )
        db.session.add(task)
        db.session.flush()

        suggestion = TaskScheduleSuggestion(
            user_id=user,
            proposal_id=proposal.id,
            task_id=task.id,
            suggestion_type="plan_window",
            status="pending",
            proposed_start_at=parse_iso_datetime("2026-03-27T09:00:00+08:00"),
            proposed_due_date=parse_iso_datetime("2026-03-27T11:00:00+08:00"),
            proposed_list_id=task_list.id,
            proposed_priority="high",
            reasoning="Task scheduled at the beginning of the window with a full workday duration, considering medium priority and typical work hours.",
            model_name="gpt-test",
        )
        suggestion.set_raw_response({})
        db.session.add(suggestion)
        db.session.commit()

        plain_text, html_text = _build_plan_email_content(proposal, [])
        assert "Task scheduled at the beginning of the window" not in plain_text
        assert "Task scheduled at the beginning of the window" not in html_text
        assert "清单：Inbox" in html_text
        assert "优先级：high" in html_text
