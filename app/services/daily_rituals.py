from datetime import datetime, time, timedelta

from sqlalchemy import or_

from app.common.time import local_date, parse_iso_datetime, to_local_datetime, utc_now
from app.extensions import db
from app.models import DailyRitualRun, DailyRitualTaskDecision, Task, TaskList
from app.services.daily_capacity import build_daily_capacity_display_payload, parse_capacity_date

DECISION_TYPES = {"carryover", "defer", "backlog"}
RUN_STATUSES = {"draft", "completed", "abandoned"}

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


def _task_is_carryover(task, target_date):
    local_due = to_local_datetime(task.due_date) if task.due_date is not None else None
    return local_due is not None and local_due.date() < target_date and task.status != "completed"


def _task_sort_key(task, target_date):
    priority_rank = PRIORITY_ORDER.get(str(task.priority or "medium").lower(), 1)
    anchor = _get_task_anchor_local_datetime(task)
    return (
        0 if _task_matches_date(task, target_date) else 1,
        0 if _task_is_carryover(task, target_date) else 1,
        anchor is None,
        anchor or to_local_datetime(task.updated_at) or utc_now(),
        priority_rank,
        int(task.reschedule_count or 0) * -1,
        int(task.id or 0),
    )


def _serialize_task(task, list_name_map):
    payload = task.to_dict()
    payload["list_name"] = list_name_map.get(task.list_id)
    if task.weekly_goal is not None:
        payload["weekly_goal"] = {
            "id": task.weekly_goal.id,
            "title": task.weekly_goal.title,
        }
    else:
        payload["weekly_goal"] = None
    return payload


def _normalize_task_ids(user_id, raw_ids, allow_empty=True):
    if raw_ids in (None, ""):
        return [] if allow_empty else None
    if not isinstance(raw_ids, list):
        raise ValueError("task ids must be a list")
    seen = set()
    result = []
    for item in raw_ids:
        try:
            task_id = int(item)
        except (TypeError, ValueError):
            raise ValueError("task ids must be integers")
        if task_id in seen:
            continue
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != user_id:
            raise ValueError("task not found")
        if task.status == "completed":
            continue
        seen.add(task_id)
        result.append(task_id)
    return result


def _normalize_decisions(user_id, raw_decisions):
    if raw_decisions in (None, ""):
        return []
    if not isinstance(raw_decisions, list):
        raise ValueError("carryover_decisions must be a list")
    normalized = []
    seen = set()
    for item in raw_decisions:
        if not isinstance(item, dict):
            raise ValueError("carryover_decisions items must be objects")
        try:
            task_id = int(item.get("task_id"))
        except (TypeError, ValueError):
            raise ValueError("carryover_decisions.task_id must be an integer")
        if task_id in seen:
            continue
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != user_id:
            raise ValueError("task not found")
        decision_type = str(item.get("decision_type") or "carryover").strip().lower()
        if decision_type not in DECISION_TYPES:
            raise ValueError("unsupported carryover decision")
        target_date = None
        if item.get("target_date") not in (None, ""):
            target_date = parse_capacity_date(item.get("target_date"))
        normalized.append(
            {
                "task_id": task_id,
                "decision_type": decision_type,
                "target_date": target_date,
                "note": str(item.get("note") or "").strip() or None,
            }
        )
        seen.add(task_id)
    return normalized


def _apply_task_decision(task, decision, fallback_date):
    decision_type = decision["decision_type"]
    target_date = decision["target_date"] or fallback_date

    if decision_type == "defer":
        next_due = datetime.combine(target_date, time(hour=18, minute=0))
        task.due_date = parse_iso_datetime(next_due.isoformat())
        if task.start_at is not None:
            local_start = to_local_datetime(task.start_at)
            next_start = datetime.combine(target_date, local_start.timetz().replace(tzinfo=None))
            task.start_at = parse_iso_datetime(next_start.isoformat())
        task.reschedule_count = int(task.reschedule_count or 0) + 1
    elif decision_type == "backlog":
        task.start_at = None
        task.due_date = None
    else:
        task.status = "pending"


def _get_or_create_run(user_id, plan_date, mode="morning"):
    run = (
        DailyRitualRun.query.filter_by(user_id=user_id, plan_date=plan_date, mode=mode)
        .order_by(DailyRitualRun.created_at.desc(), DailyRitualRun.id.desc())
        .first()
    )
    if run is not None:
        return run
    run = DailyRitualRun(
        user_id=user_id,
        plan_date=plan_date,
        mode=mode,
        status="draft",
    )
    db.session.add(run)
    db.session.flush()
    return run


def _get_latest_run(user_id, plan_date, mode="morning"):
    return (
        DailyRitualRun.query.filter_by(user_id=user_id, plan_date=plan_date, mode=mode)
        .order_by(DailyRitualRun.created_at.desc(), DailyRitualRun.id.desc())
        .first()
    )


def _get_yesterday_run(user_id, plan_date):
    return (
        DailyRitualRun.query.filter_by(
            user_id=user_id,
            plan_date=plan_date - timedelta(days=1),
            mode="morning",
            status="completed",
        )
        .order_by(DailyRitualRun.completed_at.desc(), DailyRitualRun.id.desc())
        .first()
    )


def _build_yesterday_carryover_tasks(user_id, plan_date):
    yesterday_run = _get_yesterday_run(user_id, plan_date)
    if yesterday_run is None:
        carryover_tasks = (
            Task.query.filter(
                Task.user_id == user_id,
                Task.status != "completed",
                Task.due_date.isnot(None),
            )
            .all()
        )
        tasks = [task for task in carryover_tasks if _task_is_carryover(task, plan_date)]
        tasks = sorted(tasks, key=lambda item: _task_sort_key(item, plan_date))
        return tasks[:8], None

    task_ids = yesterday_run.top3_task_ids or yesterday_run.committed_task_ids
    if not task_ids:
        task_ids = [item.task_id for item in yesterday_run.decisions]
    tasks = []
    for task_id in task_ids:
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != user_id or task.status == "completed":
            continue
        tasks.append(task)
    tasks = sorted(tasks, key=lambda item: _task_sort_key(item, plan_date))
    return tasks[:8], yesterday_run


def _build_candidate_tasks(user_id, plan_date, list_name_map):
    tasks = Task.query.filter(Task.user_id == user_id, Task.status != "completed").all()
    prioritized = []
    seen = set()
    for task in sorted(tasks, key=lambda item: _task_sort_key(item, plan_date)):
        if task.id in seen:
            continue
        if _task_matches_date(task, plan_date) or _task_is_carryover(task, plan_date):
            prioritized.append(task)
            seen.add(task.id)
            continue
        if task.start_at is None and task.due_date is None:
            prioritized.append(task)
            seen.add(task.id)
            continue
        local_due = to_local_datetime(task.due_date) if task.due_date is not None else None
        if local_due is not None and 0 <= (local_due.date() - plan_date).days <= 2:
            prioritized.append(task)
            seen.add(task.id)
    return prioritized[:12]


def _build_summary(top3_tasks, committed_tasks, capacity_payload):
    if not top3_tasks:
        return "今天还没有确认 Top 3。"
    top3_titles = "、".join(task.title for task in top3_tasks[:3])
    total_minutes = sum(int(task.estimated_duration_minutes or 0) for task in committed_tasks)
    risk_parts = []
    if capacity_payload.get("has_overload"):
        risk_parts.append(
            "超载 {0} 分钟".format(int(capacity_payload.get("over_capacity_minutes") or 0))
        )
    missing_duration_count = len(
        [task for task in committed_tasks if int(task.estimated_duration_minutes or 0) <= 0]
    )
    if missing_duration_count:
        risk_parts.append("{0} 个任务未填写时长".format(missing_duration_count))
    summary = "今日重点：{0}。承诺 {1} 项，共 {2} 分钟".format(
        top3_titles,
        len(committed_tasks),
        total_minutes,
    )
    if risk_parts:
        summary += "；风险：{0}".format("，".join(risk_parts))
    return summary


def _serialize_run_with_tasks(run, list_name_map):
    if run is None:
        return None
    payload = run.to_dict(include_decisions=True)
    task_ids = []
    for collection in (run.top3_task_ids, run.committed_task_ids, run.candidate_task_ids):
        for task_id in collection:
            if task_id not in task_ids:
                task_ids.append(task_id)
    tasks = []
    for task_id in task_ids:
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != run.user_id:
            continue
        tasks.append(_serialize_task(task, list_name_map))
    payload["tasks"] = tasks
    return payload


def build_daily_ritual_payload(user_id, target_date=None):
    plan_date = target_date or local_date(utc_now())
    list_name_map = {
        item.id: item.name
        for item in TaskList.query.filter_by(user_id=user_id).all()
    }
    current_run = _get_latest_run(user_id, plan_date)
    carryover_tasks, yesterday_run = _build_yesterday_carryover_tasks(user_id, plan_date)
    candidate_tasks = _build_candidate_tasks(user_id, plan_date, list_name_map)
    capacity_payload = build_daily_capacity_display_payload(user_id, plan_date)

    selected_ids = set()
    if current_run is not None:
        selected_ids.update(current_run.top3_task_ids)
        selected_ids.update(current_run.committed_task_ids)
        selected_ids.update(current_run.candidate_task_ids)

    selected_tasks = []
    for task_id in selected_ids:
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != user_id or task.status == "completed":
            continue
        selected_tasks.append(task)

    current_top3_tasks = []
    current_committed_tasks = []
    if current_run is not None:
        for task_id in current_run.top3_task_ids:
            task = db.session.get(Task, task_id)
            if task is not None and task.user_id == user_id and task.status != "completed":
                current_top3_tasks.append(task)
        for task_id in current_run.committed_task_ids:
            task = db.session.get(Task, task_id)
            if task is not None and task.user_id == user_id and task.status != "completed":
                current_committed_tasks.append(task)

    return {
        "plan_date": plan_date.isoformat(),
        "run": _serialize_run_with_tasks(current_run, list_name_map),
        "status": current_run.status if current_run is not None else "idle",
        "summary": current_run.summary if current_run is not None else None,
        "top3_tasks": [_serialize_task(item, list_name_map) for item in current_top3_tasks],
        "committed_tasks": [_serialize_task(item, list_name_map) for item in current_committed_tasks],
        "carryover_tasks": [_serialize_task(item, list_name_map) for item in carryover_tasks],
        "candidate_tasks": [_serialize_task(item, list_name_map) for item in candidate_tasks],
        "capacity": capacity_payload,
        "yesterday_run": yesterday_run.to_dict(include_decisions=True) if yesterday_run is not None else None,
    }


def save_daily_ritual(user_id, target_date, payload, mark_completed=False):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")

    top3_task_ids = _normalize_task_ids(user_id, payload.get("top3_task_ids"))
    committed_task_ids = _normalize_task_ids(user_id, payload.get("committed_task_ids"))
    candidate_task_ids = _normalize_task_ids(user_id, payload.get("candidate_task_ids"))
    carryover_decisions = _normalize_decisions(user_id, payload.get("carryover_decisions"))

    if top3_task_ids and len(top3_task_ids) > 3:
        raise ValueError("top3_task_ids can contain at most 3 tasks")
    if mark_completed and not top3_task_ids:
        raise ValueError("top3_task_ids is required to complete ritual")

    for task_id in top3_task_ids:
        if task_id not in committed_task_ids:
            committed_task_ids.append(task_id)

    run = _get_or_create_run(user_id, target_date)
    run.set_top3_task_ids(top3_task_ids)
    run.set_committed_task_ids(committed_task_ids)
    run.set_candidate_task_ids(candidate_task_ids)
    run.set_capacity_snapshot(build_daily_capacity_display_payload(user_id, target_date))

    carryover_snapshot = []
    for decision in carryover_decisions:
        task = db.session.get(Task, decision["task_id"])
        if task is None or task.user_id != user_id:
            continue
        carryover_snapshot.append(
            {
                "task_id": task.id,
                "title": task.title,
                "decision_type": decision["decision_type"],
                "target_date": decision["target_date"].isoformat() if decision["target_date"] else None,
            }
        )
        _apply_task_decision(task, decision, target_date)
    run.set_carryover_snapshot(carryover_snapshot)

    for decision in list(run.decisions):
        db.session.delete(decision)
    db.session.flush()
    for decision in carryover_decisions:
        db.session.add(
            DailyRitualTaskDecision(
                ritual_run_id=run.id,
                task_id=decision["task_id"],
                decision_type=decision["decision_type"],
                target_date=decision["target_date"],
                note=decision["note"],
            )
        )

    top3_tasks = [db.session.get(Task, task_id) for task_id in top3_task_ids]
    committed_tasks = [db.session.get(Task, task_id) for task_id in committed_task_ids]
    top3_tasks = [item for item in top3_tasks if item is not None]
    committed_tasks = [item for item in committed_tasks if item is not None]
    run.summary = str(payload.get("summary") or "").strip() or _build_summary(
        top3_tasks,
        committed_tasks,
        run.parsed_capacity_snapshot,
    )
    run.status = "completed" if mark_completed else str(payload.get("status") or "draft").strip().lower()
    if run.status not in RUN_STATUSES:
        raise ValueError("unsupported ritual status")
    run.completed_at = utc_now() if run.status == "completed" else None
    db.session.commit()
    return build_daily_ritual_payload(user_id, target_date)
