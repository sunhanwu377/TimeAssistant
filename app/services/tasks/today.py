from app.common.time import local_date, to_local_datetime, utc_now
from app.models import PlanProposal, TaskList
from app.services.daily_capacity import build_daily_capacity_display_payload
from app.services.daily_rituals import build_daily_ritual_payload

PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


def _get_task_anchor_local_datetime(task):
    if task.start_at is not None:
        return to_local_datetime(task.start_at)
    if task.due_date is not None:
        return to_local_datetime(task.due_date)
    return None


def _task_matches_date(task, target_date):
    local_start = to_local_datetime(task.start_at) if task.start_at is not None else None
    local_due = to_local_datetime(task.due_date) if task.due_date is not None else None

    if local_start is not None and local_due is not None:
        return local_start.date() <= target_date <= local_due.date()
    if local_start is not None:
        return local_start.date() == target_date
    if local_due is not None:
        return local_due.date() == target_date
    return False


def _task_is_overdue_carryover(task, target_date):
    local_due = to_local_datetime(task.due_date) if task.due_date is not None else None
    return local_due is not None and local_due.date() < target_date


def _build_today_sort_key(task, target_date):
    priority_rank = PRIORITY_ORDER.get(str(task.priority or "medium").lower(), 1)
    anchor = _get_task_anchor_local_datetime(task)
    is_today = _task_matches_date(task, target_date)
    is_carryover = _task_is_overdue_carryover(task, target_date)
    return (
        0 if task.is_pinned else 1,
        0 if is_today else 1,
        0 if is_carryover else 1,
        anchor is None,
        anchor or to_local_datetime(task.created_at) or utc_now(),
        priority_rank,
        int(task.sort_order or 0),
        int(task.id or 0),
    )


def _serialize_task(task, list_name_map, target_date):
    payload = task.to_dict()
    payload["list_name"] = list_name_map.get(task.list_id)
    payload["is_today"] = _task_matches_date(task, target_date)
    payload["is_overdue_carryover"] = _task_is_overdue_carryover(task, target_date)
    return payload


def _serialize_suggestion(suggestion, list_name_map):
    task = suggestion.task
    payload = suggestion.to_dict()
    payload["task"] = task.to_dict() if task is not None else None
    payload["task_title"] = task.title if task is not None else "未命名任务"
    payload["list_name"] = list_name_map.get(
        suggestion.proposed_list_id or (task.list_id if task is not None else None)
    )
    return payload


def build_today_overview_payload(user_id, target_date=None):
    target_date = target_date or local_date(utc_now())
    list_name_map = {
        item.id: item.name
        for item in TaskList.query.filter_by(user_id=user_id).all()
    }

    pending_tasks = []
    completed_tasks = []
    for task_list in TaskList.query.filter_by(user_id=user_id).all():
        for task in task_list.tasks:
            if task.status == "completed":
                completed_date = local_date(task.completed_at) if task.completed_at is not None else None
                if completed_date == target_date:
                    completed_tasks.append(task)
                continue
            if _task_matches_date(task, target_date) or _task_is_overdue_carryover(task, target_date):
                pending_tasks.append(task)

    pending_tasks = sorted(
        pending_tasks,
        key=lambda item: _build_today_sort_key(item, target_date),
    )
    completed_tasks = sorted(
        completed_tasks,
        key=lambda item: (
            local_date(item.completed_at) != target_date,
            _get_task_anchor_local_datetime(item) is None,
            _get_task_anchor_local_datetime(item) or to_local_datetime(item.completed_at) or utc_now(),
            int(item.id or 0),
        ),
    )

    latest_proposal = (
        PlanProposal.query.filter_by(user_id=user_id)
        .order_by(PlanProposal.created_at.desc(), PlanProposal.id.desc())
        .first()
    )
    proposal_payload = None
    if latest_proposal is not None and latest_proposal.status == "pending":
        today_suggestions = [
            suggestion
            for suggestion in latest_proposal.suggestions
            if local_date(suggestion.proposed_start_at or suggestion.proposed_due_date) == target_date
        ]
        proposal_payload = latest_proposal.to_dict(include_suggestions=False)
        proposal_payload["pending_suggestion_count"] = len(
            [item for item in latest_proposal.suggestions if item.status == "pending"]
        )
        proposal_payload["today_suggestions"] = [
            _serialize_suggestion(item, list_name_map) for item in today_suggestions
        ]

    return {
        "date": target_date.isoformat(),
        "capacity": build_daily_capacity_display_payload(user_id, target_date),
        "daily_ritual": build_daily_ritual_payload(user_id, target_date),
        "evening_ritual": build_daily_ritual_payload(user_id, target_date, mode="evening"),
        "pending_tasks": [
            _serialize_task(item, list_name_map, target_date) for item in pending_tasks
        ],
        "completed_tasks": [
            _serialize_task(item, list_name_map, target_date) for item in completed_tasks
        ],
        "pending_proposal": proposal_payload,
        "summary": {
            "pending_task_count": len(pending_tasks),
            "completed_task_count": len(completed_tasks),
            "carryover_task_count": len(
                [item for item in pending_tasks if _task_is_overdue_carryover(item, target_date)]
            ),
            "today_task_count": len(
                [item for item in pending_tasks if _task_matches_date(item, target_date)]
            ),
        },
    }
