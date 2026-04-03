from datetime import timedelta

from app.common.time import local_date, local_now_naive, parse_iso_datetime
from app.extensions import db
from app.models import PlanProposal, Task, TaskScheduleSuggestion
from app.services.tasks import refresh_all_task_statuses


def test_create_task(client, auth_headers, default_list):
    tomorrow = local_now_naive().date() + timedelta(days=1)
    due_date = "{0}T09:00:00".format(tomorrow.isoformat())
    reminder_at = "{0}T20:00:00".format(
        (tomorrow - timedelta(days=1)).isoformat()
    )

    response = client.post(
        "/api/tasks",
        json={
            "title": "Finish report",
            "description": "Before Monday",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 90,
            "due_date": due_date,
            "reminder_at": reminder_at,
            "is_pinned": True,
            "tags": ["work", "important"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["title"] == "Finish report"
    assert data["status"] == "not_started"
    assert data["is_pinned"] is True
    assert data["auto_complete_on_overdue"] is False
    assert data["estimated_duration_minutes"] == 90
    assert data["start_at"].startswith(
        "{0}T07:30:00".format(tomorrow.isoformat())
    )
    assert data["tags"] == ["work", "important"]
    assert data["reminder_at"].startswith(reminder_at)
    assert data["source"]["provider"] == "timeassistant"
    assert data["source"]["label"] == "TimeAssistant"
    assert data["created_via"] == "manual"

    tag_response = client.get("/api/tags", headers=auth_headers)
    assert tag_response.status_code == 200
    tag_names = [item["name"] for item in tag_response.get_json()]
    assert sorted(tag_names) == ["important", "work"]


def test_create_task_uses_default_estimated_duration_when_missing(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Finish report",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.get_json()["estimated_duration_minutes"] == 30


def test_list_tasks_supports_paginated_payload(client, auth_headers, default_list):
    for index in range(3):
        response = client.post(
            "/api/tasks",
            json={
                "title": f"Task {index}",
                "list_id": default_list,
            },
            headers=auth_headers,
        )
        assert response.status_code == 201

    response = client.get(
        "/api/tasks?paginate=true&page=1&page_size=2",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["items"]) == 2
    assert data["pagination"]["page"] == 1
    assert data["pagination"]["page_size"] == 2
    assert data["pagination"]["total"] == 3
    assert data["pagination"]["has_more"] is True
    assert data["stats"]["pending_count"] == 3
    assert data["stats"]["completed_count"] == 0


def test_list_tasks_recent_days_and_exclude_recent_days_filters(
        client, auth_headers, default_list, app):
    with app.app_context():
        older_task = Task(
            title="Older task",
            list_id=default_list,
            user_id=1,
            status="completed",
        )
        db.session.add(older_task)
        db.session.commit()
        older_task.created_at = parse_iso_datetime("2026-03-01T10:00:00")
        older_task.updated_at = parse_iso_datetime("2026-03-01T10:00:00")
        older_task.completed_at = parse_iso_datetime("2026-03-01T10:00:00")

        recent_task = Task(
            title="Recent task",
            list_id=default_list,
            user_id=1,
            status="completed",
        )
        db.session.add(recent_task)
        db.session.commit()
        recent_task.created_at = parse_iso_datetime("2026-03-28T10:00:00")
        recent_task.updated_at = parse_iso_datetime("2026-03-28T10:00:00")
        recent_task.completed_at = parse_iso_datetime("2026-03-28T10:00:00")
        db.session.commit()

    recent_response = client.get(
        "/api/tasks?paginate=true&status=completed&recent_days=7",
        headers=auth_headers,
    )
    older_response = client.get(
        "/api/tasks?paginate=true&status=completed&exclude_recent_days=7",
        headers=auth_headers,
    )

    assert recent_response.status_code == 200
    assert older_response.status_code == 200
    assert [item["title"] for item in recent_response.get_json()["items"]] == ["Recent task"]
    assert [item["title"] for item in older_response.get_json()["items"]] == ["Older task"]


def test_create_task_extracts_inline_tags_from_title(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Finish report #work #urgent",
            "list_id": default_list,
            "tags": ["manual"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["title"] == "Finish report"
    assert sorted(data["tags"]) == ["manual", "urgent", "work"]

    tag_response = client.get("/api/tags", headers=auth_headers)
    tag_colors = {
        item["name"]: item["color"]
        for item in tag_response.get_json()
    }
    assert tag_colors["work"]
    assert tag_colors["urgent"]


def test_create_task_supports_recurrence_fields(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Weekly review",
            "list_id": default_list,
            "start_at": "2026-03-23T09:00:00",
            "due_date": "2026-03-23T10:00:00",
            "recurrence_rule": "weekly",
            "recurrence_interval": 1,
            "recurrence_days": [0, 2, 4],
            "recurrence_end_at": "2026-04-30T23:59:59",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["recurrence_rule"] == "weekly"
    assert data["recurrence_interval"] == 1
    assert data["recurrence_days"] == [0, 2, 4]
    assert data["recurrence_end_at"].startswith("2026-04-30T23:59:59")


def test_update_task_reschedules_recurring_task_past_recurrence_end_at(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Old recurring task",
            "list_id": default_list,
            "start_at": "2026-03-23T09:00:00",
            "due_date": "2026-03-23T10:00:00",
            "recurrence_rule": "weekly",
            "recurrence_interval": 1,
            "recurrence_days": [0],
            "recurrence_end_at": "2026-03-24T00:00:00",
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task_id = create_response.get_json()["id"]

    update_response = client.patch(
        f"/api/tasks/{task_id}",
        json={
            "start_at": "2026-04-02T09:00:00",
            "due_date": "2026-04-02T10:00:00",
        },
        headers=auth_headers,
    )

    assert update_response.status_code == 200
    data = update_response.get_json()
    assert data["start_at"].startswith("2026-04-02T09:00:00")
    assert data["recurrence_end_at"].startswith("2026-04-02T09:00:00")


def test_create_task_validates_estimated_duration_minutes(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Weekly review",
            "list_id": default_list,
            "estimated_duration_minutes": 0,
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == (
        "estimated_duration_minutes must be greater than 0"
    )


def test_create_task_treats_empty_estimated_duration_as_default(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Weekly review",
            "list_id": default_list,
            "estimated_duration_minutes": "",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.get_json()["estimated_duration_minutes"] == 30


def test_create_task_infers_due_date_from_start_and_duration(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Focus block",
            "list_id": default_list,
            "start_at": "2026-03-27T09:00:00",
            "estimated_duration_minutes": 90,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["start_at"].startswith("2026-03-27T09:00:00")
    assert data["due_date"].startswith("2026-03-27T10:30:00")
    assert data["estimated_duration_minutes"] == 90


def test_update_task_recomputes_estimated_duration_from_start_and_due_date(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Deep work",
            "list_id": default_list,
            "start_at": "2026-03-27T09:00:00",
            "due_date": "2026-03-27T10:00:00",
            "estimated_duration_minutes": 30,
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    response = client.patch(
        f"/api/tasks/{task_id}",
        json={"due_date": "2026-03-27T11:15:00"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["estimated_duration_minutes"] == 135
    assert data["reschedule_count"] == 1


def test_get_daily_capacity_display_uses_full_day_total(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Early task",
            "list_id": default_list,
            "start_at": "2026-03-27T07:00:00",
            "due_date": "2026-03-27T08:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["total_capacity_minutes"] == 1440
    assert data["occupied_minutes"] == 60
    assert data["timeline_occupied_minutes"] == 60
    assert len(data["time_windows"]) == 7
    assert data["time_windows"][0]["kind"] == "rest"
    assert data["time_windows"][0]["label"] == "休息时间"
    assert data["time_windows"][0]["occupied_minutes"] == 60


def test_get_today_overview_groups_today_tasks_completed_and_pending_proposal(
        app, client, auth_headers, user, default_list):
    create_pending_today = client.post(
        "/api/tasks",
        json={
            "title": "Today focus",
            "list_id": default_list,
            "start_at": "2026-03-27T09:00:00",
            "due_date": "2026-03-27T10:00:00",
            "priority": "high",
            "is_pinned": True,
        },
        headers=auth_headers,
    )
    pending_task_id = create_pending_today.get_json()["id"]

    create_carryover = client.post(
        "/api/tasks",
        json={
            "title": "Carryover item",
            "list_id": default_list,
            "due_date": "2026-03-26T18:00:00",
            "priority": "medium",
        },
        headers=auth_headers,
    )
    carryover_task_id = create_carryover.get_json()["id"]

    create_completed = client.post(
        "/api/tasks",
        json={
            "title": "Done today",
            "list_id": default_list,
            "start_at": "2026-03-27T13:00:00",
            "due_date": "2026-03-27T14:00:00",
        },
        headers=auth_headers,
    )
    completed_task_id = create_completed.get_json()["id"]
    client.post(
        f"/api/tasks/{completed_task_id}/complete",
        headers=auth_headers,
    )
    with app.app_context():
        completed_task = db.session.get(Task, completed_task_id)
        completed_task.completed_at = parse_iso_datetime("2026-03-27T14:10:00")
        db.session.commit()

    with app.app_context():
        proposal = PlanProposal(
            proposal_type="plan_window_batch",
            status="pending",
            delivery_kind="manual",
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59"),
            title="三日预案",
            summary="请确认今日安排",
            model_name="gpt-test",
            user_id=user,
        )
        db.session.add(proposal)
        db.session.flush()
        db.session.add(
            TaskScheduleSuggestion(
                suggestion_type="plan_window",
                status="pending",
                proposed_start_at=parse_iso_datetime("2026-03-27T15:00:00"),
                proposed_due_date=parse_iso_datetime("2026-03-27T16:00:00"),
                proposed_list_id=default_list,
                proposed_priority="high",
                proposed_notify_enabled=False,
                reasoning="集中处理今天的重点任务",
                model_name="gpt-test",
                user_id=user,
                proposal_id=proposal.id,
                task_id=pending_task_id,
            )
        )
        db.session.commit()

    response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["date"] == "2026-03-27"
    assert data["summary"]["pending_task_count"] == 2
    assert data["summary"]["completed_task_count"] == 1
    assert data["summary"]["carryover_task_count"] == 1
    assert [item["id"] for item in data["pending_tasks"]] == [
        pending_task_id,
        carryover_task_id,
    ]
    assert data["pending_tasks"][0]["is_today"] is True
    assert data["pending_tasks"][1]["is_overdue_carryover"] is True
    assert data["completed_tasks"][0]["id"] == completed_task_id
    assert data["pending_proposal"]["title"] == "三日预案"
    assert data["pending_proposal"]["pending_suggestion_count"] == 1
    assert len(data["pending_proposal"]["today_suggestions"]) == 1
    assert data["pending_proposal"]["today_suggestions"][0]["task_id"] == pending_task_id


def test_get_today_overview_hides_historical_pending_when_latest_proposal_is_handled(
        app, client, auth_headers, user, default_list):
    create_pending_today = client.post(
        "/api/tasks",
        json={
            "title": "Today focus",
            "list_id": default_list,
            "start_at": "2026-03-27T09:00:00",
            "due_date": "2026-03-27T10:00:00",
        },
        headers=auth_headers,
    )
    pending_task_id = create_pending_today.get_json()["id"]

    with app.app_context():
        older_pending = PlanProposal(
            proposal_type="plan_window_batch",
            status="pending",
            delivery_kind="manual",
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59"),
            title="旧 pending 预案",
            summary="旧预案",
            model_name="gpt-test",
            user_id=user,
        )
        db.session.add(older_pending)
        db.session.flush()
        db.session.add(
            TaskScheduleSuggestion(
                suggestion_type="plan_window",
                status="pending",
                proposed_start_at=parse_iso_datetime("2026-03-27T15:00:00"),
                proposed_due_date=parse_iso_datetime("2026-03-27T16:00:00"),
                proposed_list_id=default_list,
                proposed_priority="high",
                proposed_notify_enabled=False,
                reasoning="旧建议",
                model_name="gpt-test",
                user_id=user,
                proposal_id=older_pending.id,
                task_id=pending_task_id,
            )
        )
        db.session.commit()
        older_pending.created_at = parse_iso_datetime("2026-03-27T08:00:00")
        older_pending.updated_at = parse_iso_datetime("2026-03-27T08:00:00")

        latest_handled = PlanProposal(
            proposal_type="plan_window_batch",
            status="accepted",
            delivery_kind="manual",
            window_start_at=parse_iso_datetime("2026-03-27T00:00:00"),
            window_end_at=parse_iso_datetime("2026-03-29T23:59:59"),
            title="最新已处理预案",
            summary="已接受",
            model_name="gpt-test",
            user_id=user,
        )
        db.session.add(latest_handled)
        db.session.commit()
        latest_handled.created_at = parse_iso_datetime("2026-03-27T09:00:00")
        latest_handled.updated_at = parse_iso_datetime("2026-03-27T09:00:00")
        db.session.commit()

    response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["pending_proposal"] is None


def test_complete_daily_ritual_creates_summary_and_updates_today_payload(
        app, client, auth_headers, user, default_list):
    carryover_response = client.post(
        "/api/tasks",
        json={
            "title": "Yesterday carryover",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 60,
            "due_date": "2026-03-26T17:00:00",
        },
        headers=auth_headers,
    )
    today_response = client.post(
        "/api/tasks",
        json={
            "title": "Today focus",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 90,
            "due_date": "2026-03-27T15:00:00",
        },
        headers=auth_headers,
    )
    inbox_response = client.post(
        "/api/tasks",
        json={
            "title": "Inbox candidate",
            "list_id": default_list,
            "priority": "medium",
            "estimated_duration_minutes": 45,
        },
        headers=auth_headers,
    )

    carryover_task_id = carryover_response.get_json()["id"]
    today_task_id = today_response.get_json()["id"]
    inbox_task_id = inbox_response.get_json()["id"]

    ritual_preview = client.get(
        "/api/tasks/daily-ritual?date=2026-03-27",
        headers=auth_headers,
    )

    assert ritual_preview.status_code == 200
    preview_data = ritual_preview.get_json()
    assert preview_data["plan_date"] == "2026-03-27"
    assert carryover_task_id in [item["id"] for item in preview_data["carryover_tasks"]]
    assert today_task_id in [item["id"] for item in preview_data["candidate_tasks"]]
    assert inbox_task_id in [item["id"] for item in preview_data["candidate_tasks"]]

    complete_response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "top3_task_ids": [today_task_id, carryover_task_id],
            "committed_task_ids": [today_task_id, carryover_task_id],
            "candidate_task_ids": [today_task_id, carryover_task_id, inbox_task_id],
            "carryover_decisions": [
                {
                    "task_id": carryover_task_id,
                    "decision_type": "defer",
                    "target_date": "2026-03-28",
                }
            ],
        },
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    ritual_data = complete_response.get_json()
    assert ritual_data["status"] == "completed"
    assert ritual_data["run"]["status"] == "completed"
    assert [item["id"] for item in ritual_data["top3_tasks"]] == [
        today_task_id,
        carryover_task_id,
    ]
    assert "Today focus" in ritual_data["summary"]

    today_overview_response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )

    assert today_overview_response.status_code == 200
    today_overview = today_overview_response.get_json()
    assert today_overview["daily_ritual"]["status"] == "completed"
    assert len(today_overview["daily_ritual"]["top3_tasks"]) == 2

    with app.app_context():
        carryover_task = db.session.get(Task, carryover_task_id)
        assert local_date(carryover_task.due_date).isoformat() == "2026-03-28"


def test_morning_carryover_ignores_future_target_date(
        app, client, auth_headers, default_list):
    carryover_response = client.post(
        "/api/tasks",
        json={
            "title": "Carryover should stay today",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 60,
            "due_date": "2026-03-26T17:00:00",
        },
        headers=auth_headers,
    )
    carryover_task_id = carryover_response.get_json()["id"]

    response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "morning",
            "top3_task_ids": [carryover_task_id],
            "committed_task_ids": [carryover_task_id],
            "candidate_task_ids": [carryover_task_id],
            "carryover_decisions": [
                {
                    "task_id": carryover_task_id,
                    "decision_type": "carryover",
                    "target_date": "2026-03-28",
                }
            ],
        },
        headers=auth_headers,
    )

    assert response.status_code == 200

    with app.app_context():
        carryover_task = db.session.get(Task, carryover_task_id)
        assert carryover_task is not None
        assert local_date(carryover_task.due_date).isoformat() == "2026-03-27"


def test_complete_evening_ritual_prepares_next_morning_candidates(
        app, client, auth_headers, user, default_list):
    today_focus_response = client.post(
        "/api/tasks",
        json={
            "title": "Today focus",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 90,
            "due_date": "2026-03-27T15:00:00",
        },
        headers=auth_headers,
    )
    commit_response = client.post(
        "/api/tasks",
        json={
            "title": "Another commitment",
            "list_id": default_list,
            "priority": "medium",
            "estimated_duration_minutes": 45,
            "due_date": "2026-03-27T18:00:00",
        },
        headers=auth_headers,
    )
    tomorrow_response = client.post(
        "/api/tasks",
        json={
            "title": "Tomorrow scheduled",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 60,
            "due_date": "2026-03-28T11:00:00",
        },
        headers=auth_headers,
    )
    inbox_response = client.post(
        "/api/tasks",
        json={
            "title": "Inbox seed",
            "list_id": default_list,
            "priority": "medium",
            "estimated_duration_minutes": 30,
        },
        headers=auth_headers,
    )

    today_focus_id = today_focus_response.get_json()["id"]
    commit_task_id = commit_response.get_json()["id"]
    tomorrow_task_id = tomorrow_response.get_json()["id"]
    inbox_task_id = inbox_response.get_json()["id"]

    morning_response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "morning",
            "top3_task_ids": [today_focus_id, commit_task_id],
            "committed_task_ids": [today_focus_id, commit_task_id],
            "candidate_task_ids": [today_focus_id, commit_task_id, inbox_task_id],
        },
        headers=auth_headers,
    )

    assert morning_response.status_code == 200

    client.post(
        f"/api/tasks/{today_focus_id}/complete",
        json={},
        headers=auth_headers,
    )
    with app.app_context():
        completed_task = db.session.get(Task, today_focus_id)
        completed_task.completed_at = parse_iso_datetime("2026-03-27T12:00:00")
        db.session.commit()

    evening_preview = client.get(
        "/api/tasks/daily-ritual?date=2026-03-27&mode=evening",
        headers=auth_headers,
    )

    assert evening_preview.status_code == 200
    preview_data = evening_preview.get_json()
    assert preview_data["mode"] == "evening"
    assert commit_task_id in [item["id"] for item in preview_data["unfinished_tasks"]]

    complete_response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "evening",
            "reflection_note": "下午被会议打断",
            "risk_note": "明早需要先补完遗留",
            "tomorrow_candidate_task_ids": [commit_task_id, tomorrow_task_id, inbox_task_id],
            "tomorrow_top3_seed_task_ids": [commit_task_id, tomorrow_task_id],
            "task_decisions": [
                {
                    "task_id": commit_task_id,
                    "decision_type": "carryover",
                }
            ],
        },
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    evening_data = complete_response.get_json()
    assert evening_data["status"] == "completed"
    assert evening_data["run"]["mode"] == "evening"
    assert evening_data["run"]["reflection_note"] == "下午被会议打断"
    assert [item["id"] for item in evening_data["tomorrow_top3_seed_tasks"]] == [
        commit_task_id,
        tomorrow_task_id,
    ]

    today_overview_response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )

    assert today_overview_response.status_code == 200
    today_overview = today_overview_response.get_json()
    assert today_overview["evening_ritual"]["status"] == "completed"
    assert today_overview["evening_ritual"]["completion_overview"]["top3_completed_count"] == 1

    next_morning_response = client.get(
        "/api/tasks/daily-ritual?date=2026-03-28",
        headers=auth_headers,
    )

    assert next_morning_response.status_code == 200
    next_morning_data = next_morning_response.get_json()
    next_candidate_ids = [item["id"] for item in next_morning_data["candidate_tasks"]]
    assert next_candidate_ids[:2] == [commit_task_id, tomorrow_task_id]

    with app.app_context():
        carried_task = db.session.get(Task, commit_task_id)
        assert local_date(carried_task.due_date).isoformat() == "2026-03-28"


def test_evening_ritual_supports_split_and_drop_decisions(client, auth_headers, default_list):
    split_response = client.post(
        "/api/tasks",
        json={
            "title": "Split me later",
            "list_id": default_list,
            "estimated_duration_minutes": 60,
            "due_date": "2026-03-27T17:00:00",
        },
        headers=auth_headers,
    )
    drop_response = client.post(
        "/api/tasks",
        json={
            "title": "Drop me",
            "list_id": default_list,
            "estimated_duration_minutes": 30,
            "due_date": "2026-03-27T18:00:00",
        },
        headers=auth_headers,
    )

    split_task_id = split_response.get_json()["id"]
    drop_task_id = drop_response.get_json()["id"]

    response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "evening",
            "task_decisions": [
                {"task_id": split_task_id, "decision_type": "split"},
                {"task_id": drop_task_id, "decision_type": "drop"},
            ],
            "tomorrow_candidate_task_ids": [],
            "tomorrow_top3_seed_task_ids": [],
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    decision_types = [item["decision_type"] for item in data["run"]["decisions"]]
    assert decision_types == ["split", "drop"]


def test_evening_carryover_keeps_due_after_late_start(
        app, client, auth_headers, default_list):
    late_task_response = client.post(
        "/api/tasks",
        json={
            "title": "Late evening task",
            "list_id": default_list,
            "estimated_duration_minutes": 90,
            "start_at": "2026-03-27T21:00:00",
        },
        headers=auth_headers,
    )
    late_task_id = late_task_response.get_json()["id"]

    response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "evening",
            "task_decisions": [
                {"task_id": late_task_id, "decision_type": "carryover"},
            ],
            "tomorrow_candidate_task_ids": [late_task_id],
            "tomorrow_top3_seed_task_ids": [],
        },
        headers=auth_headers,
    )

    assert response.status_code == 200

    with app.app_context():
        task = db.session.get(Task, late_task_id)
        assert task is not None
        assert task.start_at is not None
        assert task.due_date is not None
        assert task.due_date > task.start_at
        assert local_date(task.start_at).isoformat() == "2026-03-28"


def test_today_overview_exposes_drift_card_and_supports_mark_complete(
        client, auth_headers, default_list):
    overloaded_task = client.post(
        "/api/tasks",
        json={
            "title": "Long deep work",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 900,
            "start_at": "2026-03-27T07:00:00",
            "due_date": "2026-03-27T22:00:00",
        },
        headers=auth_headers,
    )
    extra_task = client.post(
        "/api/tasks",
        json={
            "title": "Extra commitment",
            "list_id": default_list,
            "priority": "medium",
            "estimated_duration_minutes": 120,
            "due_date": "2026-03-27T20:00:00",
        },
        headers=auth_headers,
    )

    overloaded_task_id = overloaded_task.get_json()["id"]
    extra_task_id = extra_task.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "morning",
            "top3_task_ids": [overloaded_task_id],
            "committed_task_ids": [overloaded_task_id, extra_task_id],
            "candidate_task_ids": [overloaded_task_id, extra_task_id],
        },
        headers=auth_headers,
    )
    assert complete_response.status_code == 200

    today_response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )
    assert today_response.status_code == 200
    today_data = today_response.get_json()
    drift = today_data["daily_ritual"]["drift"]
    assert drift["card_visible"] is True
    assert drift["snapshot"]["drift_level"] in ("mild", "high")
    assert "overload" in (drift["snapshot"]["drift_types"] or [])
    assert len(drift["suggestions"]) >= 1

    complete_drift_response = client.post(
        "/api/tasks/daily-ritual/drift/complete",
        json={"date": "2026-03-27"},
        headers=auth_headers,
    )
    assert complete_drift_response.status_code == 200
    completed_data = complete_drift_response.get_json()
    assert completed_data["drift"]["card_visible"] is False
    assert completed_data["run"]["drift_card_completed_at"] is not None


def test_drift_selected_work_minutes_only_counts_today_relevant_committed_tasks(
        client, auth_headers, default_list):
    today_task = client.post(
        "/api/tasks",
        json={
            "title": "Today task",
            "list_id": default_list,
            "priority": "high",
            "estimated_duration_minutes": 100,
            "start_at": "2026-03-27T10:00:00",
            "due_date": "2026-03-27T12:00:00",
        },
        headers=auth_headers,
    )
    future_task = client.post(
        "/api/tasks",
        json={
            "title": "Future long task",
            "list_id": default_list,
            "priority": "medium",
            "estimated_duration_minutes": 1500,
            "start_at": "2026-04-03T09:00:00",
            "due_date": "2026-04-03T20:00:00",
        },
        headers=auth_headers,
    )

    today_task_id = today_task.get_json()["id"]
    future_task_id = future_task.get_json()["id"]
    expected_today_minutes = int(today_task.get_json()["estimated_duration_minutes"] or 0)

    complete_response = client.post(
        "/api/tasks/daily-ritual/complete",
        json={
            "date": "2026-03-27",
            "mode": "morning",
            "top3_task_ids": [today_task_id],
            "committed_task_ids": [today_task_id, future_task_id],
            "candidate_task_ids": [today_task_id, future_task_id],
        },
        headers=auth_headers,
    )
    assert complete_response.status_code == 200
    ritual_data = complete_response.get_json()
    assert ritual_data["run"]["committed_task_ids"] == [today_task_id]
    assert future_task_id not in [item["id"] for item in ritual_data["candidate_tasks"]]

    today_response = client.get(
        "/api/tasks/today?date=2026-03-27",
        headers=auth_headers,
    )
    assert today_response.status_code == 200
    today_data = today_response.get_json()
    snapshot = today_data["daily_ritual"]["drift"]["snapshot"]

    assert snapshot["selected_work_minutes"] == expected_today_minutes
    assert "overload" not in (snapshot["drift_types"] or [])


def test_create_external_task_requires_source(client, auth_headers, default_list):
    response = client.post(
        "/api/external/tasks",
        json={
            "title": "External task",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "source is required"


def test_create_external_task_persists_source(client, auth_headers, default_list):
    response = client.post(
        "/api/external/tasks",
        json={
            "title": "External task",
            "list_id": default_list,
            "source": {
                "provider": "custom_api",
                "label": "My Integration",
                "external_id": "ext-123",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["source"]["provider"] == "custom_api"
    assert data["source"]["label"] == "My Integration"
    assert data["source"]["external_id"] == "ext-123"
    assert data["created_via"] == "api"


def test_notify_offset_prefers_due_date_over_start_at(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Call customer",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "due_date": "2026-03-30T18:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 30,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["notify_at"].startswith("2026-03-30T17:30:00")


def test_notify_offset_uses_start_at_when_due_date_is_inferred_from_duration(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Focus session",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "estimated_duration_minutes": 30,
            "notify_enabled": True,
            "notify_offset_minutes": 15,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["due_date"].startswith("2026-03-30T09:30:00")
    assert data["notify_at"].startswith("2026-03-30T08:45:00")


def test_list_tasks_supports_keyword_search(client, auth_headers,
                                            default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Write API doc",
            "description": "swagger later",
            "list_id": default_list,
            "tags": ["backend", "api"],
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "Buy groceries",
            "description": "milk and bread",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    response = client.get("/api/tasks?q=API", headers=auth_headers)

    assert response.status_code == 200
    tasks = response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Write API doc"

    tag_response = client.get("/api/tasks?tag=backend", headers=auth_headers)
    assert tag_response.status_code == 200
    assert len(tag_response.get_json()) == 1


def test_task_search_supports_status_priority_and_time_range(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "In range",
            "list_id": default_list,
            "status": "pending",
            "priority": "high",
            "start_at": "2026-03-25T09:00:00",
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "Out of range",
            "list_id": default_list,
            "status": "completed",
            "priority": "low",
            "start_at": "2026-04-02T09:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks?status=pending&priority=high&time_field=start_at"
        "&time_from=2026-03-24T00:00:00&time_to=2026-03-30T23:59:59",
        headers=auth_headers,
    )

    assert response.status_code == 200
    tasks = response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "In range"


def test_get_daily_capacity_excludes_completed_tasks(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Focus block",
            "list_id": default_list,
            "estimated_duration_minutes": 90,
            "start_at": "2026-03-27T09:00:00",
            "due_date": "2026-03-27T10:30:00",
        },
        headers=auth_headers,
    )
    completed_response = client.post(
        "/api/tasks",
        json={
            "title": "Done already",
            "list_id": default_list,
            "estimated_duration_minutes": 120,
            "start_at": "2026-03-27T14:00:00",
            "due_date": "2026-03-27T16:00:00",
            "status": "completed",
        },
        headers=auth_headers,
    )
    assert completed_response.status_code == 201

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["date"] == "2026-03-27"
    assert data["total_capacity_minutes"] == 1440
    assert data["occupied_minutes"] == 90
    assert data["remaining_minutes"] == 1350
    assert data["scheduled_task_count"] == 1
    assert data["has_overload"] is False
    assert [item["kind"] for item in data["time_windows"]] == [
        "rest",
        "core_work",
        "rest",
        "core_work",
        "rest",
        "study",
        "rest",
    ]
    assert data["time_windows"][1]["occupied_minutes"] == 90


def test_get_daily_capacity_allocates_early_task_to_other_window(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Night shift",
            "list_id": default_list,
            "estimated_duration_minutes": 60,
            "start_at": "2026-03-27T02:00:00",
            "due_date": "2026-03-27T03:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["occupied_minutes"] == 60
    assert data["timeline_occupied_minutes"] == 60
    assert data["time_windows"][0]["kind"] == "rest"
    assert data["time_windows"][0]["occupied_minutes"] == 60


def test_get_daily_capacity_includes_due_only_task_crossing_midnight(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Late finish",
            "list_id": default_list,
            "estimated_duration_minutes": 180,
            "due_date": "2026-03-27T01:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["scheduled_task_count"] == 1
    assert data["occupied_minutes"] == 60
    assert data["timeline_occupied_minutes"] == 60
    assert data["time_windows"][0]["occupied_minutes"] == 60


def test_get_daily_capacity_excludes_tasks_from_other_dates(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "March 27 task",
            "list_id": default_list,
            "estimated_duration_minutes": 120,
            "start_at": "2026-03-27T14:00:00",
            "due_date": "2026-03-27T16:00:00",
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "March 28 task",
            "list_id": default_list,
            "estimated_duration_minutes": 120,
            "start_at": "2026-03-28T14:00:00",
            "due_date": "2026-03-28T16:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["scheduled_task_count"] == 1
    assert data["occupied_minutes"] == 120
    assert data["time_windows"][3]["occupied_minutes"] == 120


def test_get_daily_capacity_display_caps_overlap_within_full_day(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Long task",
            "list_id": default_list,
            "estimated_duration_minutes": 1200,
            "start_at": "2026-03-26T15:56:00",
            "due_date": "2026-03-27T11:56:00",
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "Nested task",
            "list_id": default_list,
            "estimated_duration_minutes": 30,
            "start_at": "2026-03-27T10:41:00",
            "due_date": "2026-03-27T11:11:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["occupied_minutes"] == (11 * 60) + 56
    assert data["occupied_minutes"] <= 1440
    assert data["time_windows"][0]["occupied_minutes"] == 9 * 60
    assert data["time_windows"][1]["occupied_minutes"] == (2 * 60) + 56


def test_get_daily_capacity_uses_sunday_week_start_for_weekend_rules(
        client, auth_headers, default_list):
    client.put(
        "/api/user-preferences",
        json={"preference": {"week_start_day": "sunday"}},
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/daily-capacity?date=2026-03-27",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["date"] == "2026-03-27"
    assert data["time_windows"][1]["kind"] == "rest"
    assert data["time_windows"][1]["label"] == "休息时间"


def test_task_normalizes_legacy_quadrant_priority_strategy(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Quarter planning",
            "list_id": default_list,
            "priority": "q2",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    assert create_response.get_json()["priority"] == "high"

    search_response = client.get(
        "/api/tasks?priority=q2",
        headers=auth_headers,
    )

    assert search_response.status_code == 200
    tasks = search_response.get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Quarter planning"


def test_calendar_view_groups_tasks_by_week_and_unscheduled(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Scheduled task",
            "list_id": default_list,
            "start_at": "2026-03-25T09:00:00",
            "due_date": "2026-03-25T11:00:00",
        },
        headers=auth_headers,
    )
    client.post(
        "/api/tasks",
        json={
            "title": "Unscheduled task",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/calendar?view=week&date=2026-03-25",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["view"] == "week"
    assert data["summary"]["day_count"] == 7
    day_payload = next(
        item for item in data["days"] if item["date"] == "2026-03-25"
    )
    assert len(day_payload["tasks"]) == 1
    assert day_payload["tasks"][0]["title"] == "Scheduled task"
    assert day_payload["tasks"][0]["schedule_span"] == "single_day"
    assert len(data["unscheduled_tasks"]) == 1
    assert data["unscheduled_tasks"][0]["title"] == "Unscheduled task"


def test_calendar_view_uses_sunday_as_week_start_when_configured(
        client, auth_headers, default_list):
    client.put(
        "/api/user-preferences",
        json={
            "learning_enabled": False,
            "preference": {"week_start_day": "sunday"},
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/calendar?view=week&date=2026-03-25",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["week_start_day"] == "sunday"
    assert data["range_start"].startswith("2026-03-22T00:00:00")
    assert data["range_end"].startswith("2026-03-28T23:59:59")
    assert data["days"][0]["date"] == "2026-03-22"
    assert data["days"][-1]["date"] == "2026-03-28"


def test_calendar_view_expands_multi_day_tasks_in_month_view(
        client, auth_headers, default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Multi-day task",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "due_date": "2026-04-02T18:00:00",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/tasks/calendar?view=month&date=2026-04-01"
        "&include_unscheduled=false",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    dates_with_task = [
        item["date"] for item in data["days"] if item["tasks"]
    ]
    assert dates_with_task == [
        "2026-03-30",
        "2026-03-31",
        "2026-04-01",
        "2026-04-02",
    ]
    assert data["days"][-1]["date"] == "2026-05-03"


def test_create_tag_endpoint(client, auth_headers):
    response = client.post(
        "/api/tags",
        json={
            "name": "Backend",
            "color": "#3366ff"
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "backend"
    assert data["color"] == "#3366ff"


def test_complete_reopen_and_postpone_task(client, auth_headers, default_list):
    # Use dynamic time to avoid test failures in the future
    tomorrow = local_now_naive() + timedelta(days=1)
    tomorrow_str = tomorrow.replace(hour=18, minute=0, second=0, microsecond=0).isoformat()

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Prepare slides",
            "list_id": default_list
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post("/api/tasks/{0}/complete".format(task_id),
                                    headers=auth_headers)
    assert complete_response.status_code == 200
    assert complete_response.get_json()["task"]["status"] == "completed"

    reopen_response = client.post("/api/tasks/{0}/reopen".format(task_id),
                                  headers=auth_headers)
    assert reopen_response.status_code == 200
    assert reopen_response.get_json()["status"] == "pending"

    postpone_response = client.post(
        "/api/tasks/{0}/postpone".format(task_id),
        json={"due_date": tomorrow_str},
        headers=auth_headers,
    )
    assert postpone_response.status_code == 200
    assert postpone_response.get_json()["due_date"].startswith(
            tomorrow_str[:10])  # Check date part matches
    assert postpone_response.get_json()["status"] == "not_started"

    task_list_response = client.get("/api/tasks", headers=auth_headers)
    task_titles = [item["title"] for item in task_list_response.get_json()]
    assert task_titles.count("Prepare slides") == 1


def test_complete_task_exposes_on_time_completion_metrics(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Prepare review",
            "list_id": default_list,
            "start_at": "2020-03-27T09:00:00",
            "due_date": "2099-03-27T18:00:00",
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        f"/api/tasks/{task_id}/complete",
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    task = complete_response.get_json()["task"]
    assert task["completed_at"] is not None
    assert task["completion_timing"] == "completed_on_time"
    assert task["completed_on_time"] is True
    assert task["completed_late"] is False
    assert task["completion_delay_seconds"] is not None
    assert task["completion_delay_seconds"] < 0


def test_completed_task_marks_late_completion_metrics(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Late follow-up",
            "list_id": default_list,
            "due_date": "2000-01-01T09:00:00",
            "status": "completed",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    task = create_response.get_json()
    assert task["completion_timing"] == "completed_late"
    assert task["completed_on_time"] is False
    assert task["completed_late"] is True
    assert task["completion_delay_seconds"] is not None
    assert task["completion_delay_seconds"] > 0


def test_reopen_completed_overdue_cleanup_task_with_new_due_date(
        client, auth_headers, default_list):
    # Use dynamic time to avoid test failures in the future
    tomorrow = local_now_naive() + timedelta(days=1)
    tomorrow_str = tomorrow.replace(hour=18, minute=0, second=0, microsecond=0).isoformat()

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Follow up invoice",
            "list_id": default_list,
            "due_date": "2020-01-01T09:00:00",
            "auto_complete_on_overdue": True,
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        f"/api/tasks/{task_id}/complete",
        headers=auth_headers,
    )
    assert complete_response.status_code == 200
    assert complete_response.get_json()["task"]["status"] == "completed"

    reopen_response = client.post(
        f"/api/tasks/{task_id}/reopen",
        json={"due_date": tomorrow_str},
        headers=auth_headers,
    )
    assert reopen_response.status_code == 200
    assert reopen_response.get_json()["status"] == "in_progress"
    assert reopen_response.get_json()["due_date"].startswith(
        tomorrow_str[:10])  # Check date part matches


def test_reopen_rejects_due_date_earlier_than_now(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Retry payment",
            "list_id": default_list,
            "due_date": "2020-01-01T09:00:00",
            "auto_complete_on_overdue": True,
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    client.post(
        f"/api/tasks/{task_id}/complete",
        headers=auth_headers,
    )

    reopen_response = client.post(
        f"/api/tasks/{task_id}/reopen",
        json={"due_date": "2020-01-01T10:00:00"},
        headers=auth_headers,
    )
    assert reopen_response.status_code == 400
    assert reopen_response.get_json()["message"] == (
        "due_date must be greater than or equal to now"
    )


def test_task_status_derives_from_schedule_fields(client, auth_headers,
                                                  default_list):
    pending_response = client.post(
        "/api/tasks",
        json={
            "title": "Inbox item",
            "list_id": default_list,
        },
        headers=auth_headers,
    )
    not_started_response = client.post(
        "/api/tasks",
        json={
            "title": "Future start",
            "list_id": default_list,
            "start_at": "2099-04-01T09:00:00",
        },
        headers=auth_headers,
    )
    overdue_response = client.post(
        "/api/tasks",
        json={
            "title": "Past due",
            "list_id": default_list,
            "due_date": "2000-04-01T09:00:00",
        },
        headers=auth_headers,
    )

    assert pending_response.status_code == 201
    assert pending_response.get_json()["status"] == "pending"
    assert not_started_response.get_json()["status"] == "not_started"
    assert overdue_response.get_json()["status"] == "overdue"


def test_overdue_task_can_auto_complete_via_status_refresh(
        client, auth_headers, default_list, app):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Auto archive",
            "list_id": default_list,
            "due_date": "2026-03-23T09:00:00",
            "auto_complete_on_overdue": True,
        },
        headers=auth_headers,
    )

    task_id = create_response.get_json()["id"]

    with app.app_context():
        changed_task_ids = refresh_all_task_statuses(
            now=parse_iso_datetime("2026-03-23T10:00:00")
        )
        task = Task.query.get(task_id)

        assert task is not None
        assert task.id in changed_task_ids
        assert task.status == "completed"
        assert task.completed_at is not None


def test_status_refresh_recomputes_missing_estimated_duration_from_schedule(
        app, user, default_list):
    with app.app_context():
        task = Task(
            title="Recompute me",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-23T09:00:00"),
            due_date=parse_iso_datetime("2026-03-23T11:30:00"),
            estimated_duration_minutes=30,
            status="pending",
        )
        db.session.add(task)
        db.session.commit()

        changed_task_ids = refresh_all_task_statuses(
            now=parse_iso_datetime("2026-03-23T10:00:00")
        )
        db.session.refresh(task)

        assert task.id in changed_task_ids
        assert task.estimated_duration_minutes == 150


def test_status_refresh_repairs_inverted_schedule_without_crashing(
        client, auth_headers, app, user, default_list):
    with app.app_context():
        task = Task(
            title="Broken schedule",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-23T11:00:00"),
            due_date=parse_iso_datetime("2026-03-23T09:00:00"),
            estimated_duration_minutes=60,
            status="pending",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    response = client.get("/api/lists", headers=auth_headers)

    assert response.status_code == 200

    with app.app_context():
        repaired = Task.query.get(task_id)
        assert repaired is not None
        assert repaired.due_date >= repaired.start_at


def test_status_refresh_repairs_ambiguous_inverted_schedule_using_due_anchor(
        app, user, default_list):
    with app.app_context():
        task = Task(
            title="Ambiguous inversion",
            list_id=default_list,
            user_id=user,
            start_at=parse_iso_datetime("2026-03-24T09:00:00"),
            due_date=parse_iso_datetime("2026-03-23T18:00:00"),
            estimated_duration_minutes=60,
            status="pending",
        )
        db.session.add(task)
        db.session.commit()

        refresh_all_task_statuses(now=parse_iso_datetime("2026-03-23T10:00:00"))
        db.session.refresh(task)

        assert task.start_at == parse_iso_datetime("2026-03-23T17:00:00")
        assert task.due_date == parse_iso_datetime("2026-03-23T18:00:00")


def test_overdue_recurring_task_auto_complete_creates_next_instance(
        client, auth_headers, default_list, app):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Daily cleanup",
            "list_id": default_list,
            "due_date": "2026-03-23T09:00:00",
            "auto_complete_on_overdue": True,
            "recurrence_rule": "daily",
            "recurrence_interval": 1,
        },
        headers=auth_headers,
    )

    task_id = create_response.get_json()["id"]

    with app.app_context():
        refresh_all_task_statuses(now=parse_iso_datetime("2026-03-23T10:00:00"))
        tasks = Task.query.filter_by(title="Daily cleanup").order_by(Task.id.asc()).all()

        assert len(tasks) == 2
        assert tasks[0].id == task_id
        assert tasks[0].status == "completed"
        assert tasks[0].completed_at is not None
        assert tasks[1].status == "pending"
        assert tasks[1].due_date == parse_iso_datetime("2026-03-24T09:00:00")
        assert tasks[1].auto_complete_on_overdue is True


def test_complete_recurring_daily_task_creates_next_instance(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Daily standup",
            "list_id": default_list,
            "start_at": "2026-03-23T09:00:00",
            "estimated_duration_minutes": 45,
            "recurrence_rule": "daily",
            "recurrence_interval": 1,
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    payload = complete_response.get_json()
    assert payload["task"]["status"] == "completed"
    assert payload["next_task"]["status"] == "pending"
    assert payload["next_task"]["start_at"].startswith("2026-03-24T09:00:00")
    assert payload["next_task"]["due_date"].startswith("2026-03-24T09:45:00")
    assert payload["next_task"]["estimated_duration_minutes"] == 45


def test_complete_weekdays_task_skips_weekend(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Weekday sync",
            "list_id": default_list,
            "start_at": "2026-03-27T09:00:00",
            "recurrence_rule": "weekdays",
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    next_task = complete_response.get_json()["next_task"]
    assert next_task["start_at"].startswith("2026-03-30T09:00:00")


def test_complete_weekdays_task_respects_sunday_week_start(
        client, auth_headers, default_list):
    client.put(
        "/api/user-preferences",
        json={"preference": {"week_start_day": "sunday"}},
        headers=auth_headers,
    )
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Weekday sync",
            "list_id": default_list,
            "start_at": "2026-03-26T09:00:00",
            "recurrence_rule": "weekdays",
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    next_task = complete_response.get_json()["next_task"]
    assert next_task["start_at"].startswith("2026-03-29T09:00:00")


def test_historical_generated_weekdays_task_uses_updated_week_start_for_next_generation(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Weekday sync",
            "list_id": default_list,
            "start_at": "2026-03-26T09:00:00",
            "recurrence_rule": "weekdays",
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    first_complete = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert first_complete.status_code == 200
    friday_task = first_complete.get_json()["next_task"]
    assert friday_task["start_at"].startswith("2026-03-27T09:00:00")

    client.put(
        "/api/user-preferences",
        json={"preference": {"week_start_day": "sunday"}},
        headers=auth_headers,
    )

    second_complete = client.post(
        "/api/tasks/{0}/complete".format(friday_task["id"]),
        headers=auth_headers,
    )

    assert second_complete.status_code == 200
    sunday_task = second_complete.get_json()["next_task"]
    assert sunday_task["start_at"].startswith("2026-03-29T09:00:00")


def test_complete_monthly_task_clamps_end_of_month(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Month-end close",
            "list_id": default_list,
            "due_date": "2026-01-31T18:00:00",
            "recurrence_rule": "monthly",
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    next_task = complete_response.get_json()["next_task"]
    assert next_task["due_date"].startswith("2026-02-28T18:00:00")


def test_complete_weekly_task_uses_selected_weekdays(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Tri-weekly plan",
            "list_id": default_list,
            "start_at": "2026-03-23T09:00:00",
            "recurrence_rule": "weekly",
            "recurrence_days": [0, 2, 4],
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    first_complete = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )
    assert first_complete.status_code == 200
    next_task = first_complete.get_json()["next_task"]
    assert next_task["start_at"].startswith("2026-03-25T09:00:00")

    second_complete = client.post(
        "/api/tasks/{0}/complete".format(next_task["id"]),
        headers=auth_headers,
    )
    assert second_complete.status_code == 200
    second_next_task = second_complete.get_json()["next_task"]
    assert second_next_task["start_at"].startswith("2026-03-27T09:00:00")


def test_complete_biweekly_task_skips_inactive_weeks(
        client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Biweekly review",
            "list_id": default_list,
            "start_at": "2026-03-25T09:00:00",
            "recurrence_rule": "weekly",
            "recurrence_interval": 2,
            "recurrence_days": [0, 2],
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    complete_response = client.post(
        "/api/tasks/{0}/complete".format(task_id),
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    next_task = complete_response.get_json()["next_task"]
    assert next_task["start_at"].startswith("2026-04-06T09:00:00")


def test_move_task_and_pin_ordering(client, auth_headers, default_list):
    first_response = client.post(
        "/api/tasks",
        json={
            "title": "First",
            "list_id": default_list
        },
        headers=auth_headers,
    )
    second_response = client.post(
        "/api/tasks",
        json={
            "title": "Second",
            "list_id": default_list
        },
        headers=auth_headers,
    )

    first_id = first_response.get_json()["id"]
    second_id = second_response.get_json()["id"]

    move_response = client.post(
        "/api/tasks/{0}/move".format(second_id),
        json={"sort_order": 0},
        headers=auth_headers,
    )
    assert move_response.status_code == 200

    pin_response = client.patch(
        "/api/tasks/{0}".format(first_id),
        json={"is_pinned": True},
        headers=auth_headers,
    )
    assert pin_response.status_code == 200

    list_response = client.get("/api/tasks", headers=auth_headers)
    assert list_response.status_code == 200
    tasks = list_response.get_json()
    assert tasks[0]["id"] == first_id
    assert tasks[0]["is_pinned"] is True


def test_create_task_from_natural_language(client, auth_headers, default_list,
                                           monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task",
        lambda text: {
            "title": "代码开发",
            "scheduled_at": datetime(2026, 3, 22, 15, 0, 0),
            "estimated_duration_minutes": 45,
            "source_text": text,
        },
    )

    response = client.post(
        "/api/tasks/natural-language",
        json={
            "text": "今天下午三点完成代码开发",
            "list_id": default_list,
            "notify_enabled": True,
            "notify_offset_minutes": 30,
            "notify_channels": ["feishu"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["parsed"]["title"] == "代码开发"
    assert data["task"]["title"] == "代码开发"
    assert data["task"]["start_at"].startswith("2026-03-22T15:00:00")
    assert data["task"]["due_date"].startswith("2026-03-22T15:45:00")
    assert data["task"]["estimated_duration_minutes"] == 45
    assert data["task"]["notify_at"].startswith("2026-03-22T15:15:00")


def test_create_task_from_natural_language_uses_llm_when_enabled(
        client, auth_headers, default_list, app, monkeypatch):
    from app.models import LLMConfig, TaskList
    from app.extensions import db

    with app.app_context():
        task_list = TaskList(name="生活", description="", user_id=1)
        db.session.add(task_list)
        config = LLMConfig(
            user_id=1,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        config.set_config({})
        db.session.add(config)
        db.session.commit()
        llm_list_id = task_list.id

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task_with_llm",
        lambda user, text, fallback_list_id=None: {
            "task_payload": {
                "title": "买菜",
                "list_id": llm_list_id,
                "priority": "medium",
                "estimated_duration_minutes": 30,
                "tags": ["life", "errand"],
                "start_at": "2026-03-23T18:30:00",
                "due_date": "2026-03-23T19:00:00",
            },
            "raw_response": {
                "title": "买菜",
                "target_list_name": "生活",
                "priority": "medium",
                "estimated_duration_minutes": 30,
                "tags": ["life", "errand"],
            },
            "model_name": "gpt-test",
        },
    )

    response = client.post(
        "/api/tasks/natural-language",
        json={"text": "今晚下班后去买菜"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["task"]["title"] == "买菜"
    assert data["task"]["priority"] == "medium"
    assert data["task"]["estimated_duration_minutes"] == 30
    assert data["task"]["list_id"] == llm_list_id
    assert sorted(data["task"]["tags"]) == ["errand", "life"]
    assert data["parsed"]["target_list_name"] == "生活"


def test_create_task_from_natural_language_uses_llm_estimated_duration_fallback(
        client, auth_headers, default_list, app, monkeypatch):
    from app.models import LLMConfig
    from app.extensions import db

    with app.app_context():
        config = LLMConfig(
            user_id=1,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        config.set_config({})
        db.session.add(config)
        db.session.commit()

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task_with_llm",
        lambda user, text, fallback_list_id=None: {
            "task_payload": {
                "title": "准备汇报",
                "list_id": fallback_list_id,
                "priority": "medium",
                "estimated_duration_minutes": 60,
            },
            "raw_response": {
                "title": "准备汇报",
                "priority": "medium",
                "estimated_duration_minutes": 60,
            },
            "model_name": "gpt-test",
        },
    )

    response = client.post(
        "/api/tasks/natural-language",
        json={"text": "准备明天的汇报", "list_id": default_list},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["task"]["estimated_duration_minutes"] == 60


def test_create_task_from_natural_language_skips_llm_when_manual_schedule_is_set(
        client, auth_headers, default_list, app, monkeypatch):
    from app.models import LLMConfig
    from app.extensions import db

    with app.app_context():
        config = LLMConfig(
            user_id=1,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        config.set_config({})
        db.session.add(config)
        db.session.commit()

    def fail_if_called(*args, **kwargs):
        raise AssertionError("LLM parser should not be called")

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task_with_llm",
        fail_if_called,
    )

    response = client.post(
        "/api/tasks/natural-language",
        json={
            "text": "准备明天的汇报",
            "list_id": default_list,
            "start_at": "2026-03-28T09:00:00",
            "due_date": "2026-03-28T10:00:00",
            "estimated_duration_minutes": 60,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["task"]["title"] == "准备明天的汇报"
    assert data["task"]["start_at"].startswith("2026-03-28T09:00:00")


def test_parse_task_from_natural_language_returns_payload_without_creating_task(
        client, auth_headers, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.local_now_naive",
        lambda: datetime(2026, 3, 28, 9, 12, 0),
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={"text": "明天下午三点准备周报 #work 45分钟"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["title"] == "准备周报"
    assert data["task_payload"]["start_at"].startswith("2026-03-29T15:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-29T15:45:00")
    assert data["task_payload"]["estimated_duration_minutes"] == 45
    assert data["task_payload"]["tags"] == ["work"]
    assert Task.query.count() == 0


def test_parse_task_from_natural_language_handles_quick_capture_sentence(
        client, auth_headers, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.local_now_naive",
        lambda: datetime(2026, 3, 29, 9, 12, 0),
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={"text": "明天下午3 点和产品过需求，45 分钟，放到工作清单 #meeting"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["start_at"].startswith("2026-03-30T15:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-30T15:45:00")
    assert data["task_payload"]["estimated_duration_minutes"] == 45
    assert "meeting" in data["task_payload"]["tags"]


def test_parse_task_from_natural_language_uses_backend_system_time_instead_of_browser_time(
        client, auth_headers, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.local_now_naive",
        lambda: datetime(2026, 3, 28, 23, 30, 0),
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={
            "text": "明早9点和产品过需求，45 分钟，放到工作清单 #meeting",
            "client_now": "2026-03-30T09:12:00+01:00",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["start_at"].startswith("2026-03-29T09:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-29T09:45:00")


def test_parse_task_from_natural_language_handles_tonight_in_system_timezone(
        client, auth_headers, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.local_now_naive",
        lambda: datetime(2026, 3, 30, 18, 12, 0),
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={"text": "今晚19点和产品过需求，45 分钟，放到工作清单 #meeting"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["start_at"].startswith("2026-03-30T19:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-30T19:45:00")
    assert data["parsed"]["start_at"].startswith("2026-03-30T19:00:00")
    assert data["parsed"]["due_date"].startswith("2026-03-30T19:45:00")


def test_parse_task_from_natural_language_uses_llm_when_enabled(
        client, auth_headers, app, monkeypatch):
    from app.models import LLMConfig
    from app.extensions import db

    with app.app_context():
        config = LLMConfig(
            user_id=1,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        config.set_config({})
        db.session.add(config)
        db.session.commit()

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task_with_llm",
        lambda user, text, fallback_list_id=None: {
            "task_payload": {
                "title": "复盘周会",
                "list_id": fallback_list_id,
                "estimated_duration_minutes": 30,
                "start_at": "2026-03-30T10:00:00",
                "due_date": "2026-03-30T10:30:00",
            },
            "raw_response": {
                "title": "复盘周会",
                "estimated_duration_minutes": 30,
            },
            "model_name": "gpt-test",
        },
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={"text": "下周一上午复盘周会", "list_id": 123},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["title"] == "复盘周会"
    assert data["task_payload"]["list_id"] == 123
    assert data["task_payload"]["estimated_duration_minutes"] == 30
    assert data["task_payload"]["start_at"].startswith("2026-03-30T10:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-30T10:30:00")


def test_parse_task_from_natural_language_falls_back_when_llm_misses_schedule(
        client, auth_headers, app, monkeypatch):
    from datetime import datetime
    from app.models import LLMConfig
    from app.extensions import db

    monkeypatch.setattr(
        "app.api.tasks.local_now_naive",
        lambda: datetime(2026, 3, 30, 9, 12, 0),
    )

    with app.app_context():
        config = LLMConfig(
            user_id=1,
            provider="openai_compatible",
            model_name="gpt-test",
            api_base="https://example.com/v1",
            api_key="secret-key",
            enabled=True,
        )
        config.set_config({})
        db.session.add(config)
        db.session.commit()

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task_with_llm",
        lambda user, text, fallback_list_id=None: {
            "task_payload": {
                "title": "和产品过需求",
                "list_id": fallback_list_id,
                "priority": "medium",
                "tags": ["meeting"],
                "estimated_duration_minutes": 45,
            },
            "raw_response": {
                "title": "和产品过需求",
                "description": None,
                "target_list_name": "Inbox",
                "priority": "medium",
                "tags": ["meeting"],
                "estimated_duration_minutes": 45,
                "start_at": None,
                "due_date": None,
                "reminder_at": None,
            },
            "model_name": "gpt-test",
        },
    )

    response = client.post(
        "/api/tasks/natural-language/parse",
        json={
            "text": "明天下午3 点和产品过需求，45 分钟，放到工作清单 #meeting",
            "list_id": 1,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["task_payload"]["start_at"].startswith("2026-03-31T15:00:00")
    assert data["task_payload"]["due_date"].startswith("2026-03-31T15:45:00")
    assert data["parsed"]["start_at"].startswith("2026-03-31T15:00:00")
    assert data["parsed"]["due_date"].startswith("2026-03-31T15:45:00")


def test_create_task_from_natural_language_extracts_inline_tags(
        client, auth_headers, default_list, monkeypatch):
    from datetime import datetime

    monkeypatch.setattr(
        "app.api.tasks.parse_natural_language_task",
        lambda text: {
            "title": "代码开发 #work #backend",
            "scheduled_at": datetime(2026, 3, 22, 15, 0, 0),
            "source_text": text,
            "tags": ["parsed"],
        },
    )

    response = client.post(
        "/api/tasks/natural-language",
        json={
            "text": "今天下午三点完成代码开发 #work #backend",
            "list_id": default_list,
            "tags": ["manual"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["task"]["title"] == "代码开发"
    assert sorted(data["task"]["tags"]) == ["backend", "manual", "parsed", "work"]


def test_natural_language_requires_parseable_time(client, auth_headers,
                                                  default_list):
    response = client.post(
        "/api/tasks/natural-language",
        json={
            "text": "完成代码开发",
            "list_id": default_list
        },
        headers=auth_headers,
    )

    assert response.status_code == 400


def test_natural_language_parser_extracts_estimated_duration_from_text(
        client, auth_headers, default_list):
    response = client.post(
        "/api/tasks/natural-language",
        json={
            "text": "明天下午三点花2小时完成代码开发",
            "list_id": default_list,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["task"]["estimated_duration_minutes"] == 120


def test_list_summary_contains_completion_progress(client, auth_headers,
                                                   default_list):
    client.post(
        "/api/tasks",
        json={
            "title": "Pending task",
            "list_id": default_list
        },
        headers=auth_headers,
    )
    completed_response = client.post(
        "/api/tasks",
        json={
            "title": "Done task",
            "list_id": default_list,
            "status": "completed"
        },
        headers=auth_headers,
    )

    assert completed_response.status_code == 201

    list_response = client.get("/api/lists/{0}".format(default_list),
                               headers=auth_headers)
    assert list_response.status_code == 200
    data = list_response.get_json()
    assert data["task_count"] == 2
    assert data["completed_task_count"] == 1
    assert data["pending_task_count"] == 1
    assert data["completion_rate"] == 0.5


def test_delete_task(client, auth_headers, default_list):
    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Trash",
            "list_id": default_list
        },
        headers=auth_headers,
    )
    task_id = create_response.get_json()["id"]

    response = client.delete("/api/tasks/{0}".format(task_id),
                             headers=auth_headers)

    assert response.status_code == 200


def test_requires_authentication(client):
    response = client.get("/api/tasks")

    assert response.status_code == 401
