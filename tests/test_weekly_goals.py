from datetime import date

from app.extensions import db
from app.models import Task, WeeklyGoal


def test_create_and_list_current_weekly_goals(client, auth_headers):
    create_response = client.post(
        "/api/weekly-goals",
        json={
            "title": "推进时间助手周目标",
            "description": "完成周目标一期设计和开发",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    created = create_response.get_json()
    assert created["title"] == "推进时间助手周目标"
    assert created["status"] == "active"
    assert created["task_count"] == 0

    list_response = client.get(
        "/api/weekly-goals/current",
        headers=auth_headers,
    )
    assert list_response.status_code == 200
    payload = list_response.get_json()
    assert len(payload["items"]) == 1
    assert payload["items"][0]["title"] == "推进时间助手周目标"


def test_update_task_can_bind_and_unbind_weekly_goal(
    client,
    auth_headers,
    default_list,
):
    goal_response = client.post(
        "/api/weekly-goals",
        json={"title": "本周重点"},
        headers=auth_headers,
    )
    goal_id = goal_response.get_json()["id"]

    task_response = client.post(
        "/api/tasks",
        json={
            "title": "实现周目标",
            "list_id": default_list,
            "weekly_goal_id": goal_id,
        },
        headers=auth_headers,
    )

    assert task_response.status_code == 201
    created_task = task_response.get_json()
    assert created_task["weekly_goal_id"] == goal_id
    assert created_task["weekly_goal"]["title"] == "本周重点"

    update_response = client.patch(
        f"/api/tasks/{created_task['id']}",
        json={"weekly_goal_id": None},
        headers=auth_headers,
    )

    assert update_response.status_code == 200
    updated_task = update_response.get_json()
    assert updated_task["weekly_goal_id"] is None
    assert updated_task["weekly_goal"] is None


def test_delete_weekly_goal_clears_task_binding(
    client,
    auth_headers,
    default_list,
    app,
    user,
):
    with app.app_context():
        goal = WeeklyGoal(
            title="清理目标",
            user_id=user,
            week_start_date=date(2026, 3, 30),
            week_end_date=date(2026, 4, 5),
        )
        db.session.add(goal)
        db.session.flush()
        task = Task(
            title="绑定目标的任务",
            user_id=user,
            list_id=default_list,
            weekly_goal_id=goal.id,
        )
        db.session.add(task)
        db.session.commit()
        goal_id = goal.id
        task_id = task.id

    delete_response = client.delete(
        f"/api/weekly-goals/{goal_id}",
        headers=auth_headers,
    )
    assert delete_response.status_code == 200

    with app.app_context():
        task = db.session.get(Task, task_id)
        assert task.weekly_goal_id is None


def test_complete_recurring_task_keeps_weekly_goal_binding(
    client,
    auth_headers,
    default_list,
):
    goal_response = client.post(
        "/api/weekly-goals",
        json={"title": "重复任务目标"},
        headers=auth_headers,
    )
    goal_id = goal_response.get_json()["id"]

    task_response = client.post(
        "/api/tasks",
        json={
            "title": "每日推进目标",
            "list_id": default_list,
            "start_at": "2026-03-31T09:00:00",
            "recurrence_rule": "daily",
            "recurrence_interval": 1,
            "weekly_goal_id": goal_id,
        },
        headers=auth_headers,
    )

    assert task_response.status_code == 201
    task_id = task_response.get_json()["id"]

    complete_response = client.post(
        f"/api/tasks/{task_id}/complete",
        headers=auth_headers,
    )

    assert complete_response.status_code == 200
    payload = complete_response.get_json()
    assert payload["task"]["weekly_goal_id"] == goal_id
    assert payload["next_task"]["weekly_goal_id"] == goal_id
    assert payload["next_task"]["weekly_goal"]["title"] == "重复任务目标"
