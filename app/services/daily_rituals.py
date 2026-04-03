from datetime import datetime, time, timedelta

from sqlalchemy import or_

from app.common.time import (
    local_date,
    local_now_naive,
    parse_iso_datetime,
    serialize_datetime,
    to_local_datetime,
    utc_now,
)
from app.extensions import db
from app.models import DailyRitualRun, DailyRitualTaskDecision, Task, TaskList
from app.services.daily_capacity import build_daily_capacity_display_payload, parse_capacity_date
from app.services.tasks.statuses import derive_task_status

DECISION_TYPES = {"carryover", "defer", "backlog", "split", "drop"}
RUN_STATUSES = {"draft", "completed", "abandoned"}
RITUAL_MODES = {"morning", "evening"}

PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
}
DRIFT_LEVELS = {"none", "mild", "high"}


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


def _task_is_unscheduled(task):
    return task.start_at is None and task.due_date is None


def _task_is_today_relevant(task, target_date):
    return _task_matches_date(task, target_date) or _task_is_carryover(task, target_date)


def _filter_morning_selection_task_ids(user_id, plan_date, task_ids, include_unscheduled=False):
    filtered = []
    seen = set()
    for task in _collect_any_tasks_by_ids(user_id, task_ids):
        if _task_is_today_relevant(task, plan_date) or (include_unscheduled and _task_is_unscheduled(task)):
            if task.id in seen:
                continue
            filtered.append(task.id)
            seen.add(task.id)
    return filtered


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


def _normalize_mode(raw_mode):
    mode = str(raw_mode or "morning").strip().lower()
    if mode not in RITUAL_MODES:
        raise ValueError("unsupported ritual mode")
    return mode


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
        raise ValueError("task_decisions must be a list")
    normalized = []
    seen = set()
    for item in raw_decisions:
        if not isinstance(item, dict):
            raise ValueError("task_decisions items must be objects")
        try:
            task_id = int(item.get("task_id"))
        except (TypeError, ValueError):
            raise ValueError("task_decisions.task_id must be an integer")
        if task_id in seen:
            continue
        task = db.session.get(Task, task_id)
        if task is None or task.user_id != user_id:
            raise ValueError("task not found")
        decision_type = str(item.get("decision_type") or "carryover").strip().lower()
        if decision_type not in DECISION_TYPES:
            raise ValueError("unsupported task decision")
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
    if decision_type == "carryover":
        target_date = fallback_date
    else:
        target_date = decision["target_date"] or fallback_date

    if decision_type in {"carryover", "defer"}:
        next_due = datetime.combine(target_date, time(hour=18, minute=0))
        normalized_duration = max(1, int(task.estimated_duration_minutes or 30))
        if task.start_at is not None:
            local_start = to_local_datetime(task.start_at)
            next_start = datetime.combine(target_date, local_start.timetz().replace(tzinfo=None))
            if next_due <= next_start:
                next_due = next_start + timedelta(minutes=normalized_duration)
            task.start_at = parse_iso_datetime(next_start.isoformat())
        task.due_date = parse_iso_datetime(next_due.isoformat())
        task.reschedule_count = int(task.reschedule_count or 0) + 1
    elif decision_type in {"backlog", "split", "drop"}:
        task.start_at = None
        task.due_date = None
    task.completed_at = None
    task.status = derive_task_status(task)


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


def _get_evening_run(user_id, plan_date):
    return (
        DailyRitualRun.query.filter_by(
            user_id=user_id,
            plan_date=plan_date,
            mode="evening",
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
        if _task_is_unscheduled(task):
            prioritized.append(task)
            seen.add(task.id)
    return prioritized[:12]


def _build_tomorrow_candidate_tasks(user_id, plan_date):
    tomorrow = plan_date + timedelta(days=1)
    tasks = Task.query.filter(Task.user_id == user_id, Task.status != "completed").all()
    prioritized = []
    seen = set()
    for task in sorted(tasks, key=lambda item: _task_sort_key(item, tomorrow)):
        if task.id in seen:
            continue
        if _task_matches_date(task, tomorrow):
            prioritized.append(task)
            seen.add(task.id)
            continue
        if task.start_at is None and task.due_date is None:
            prioritized.append(task)
            seen.add(task.id)
            continue
        local_due = to_local_datetime(task.due_date) if task.due_date is not None else None
        if local_due is not None and 0 <= (local_due.date() - tomorrow).days <= 2:
            prioritized.append(task)
            seen.add(task.id)
    return prioritized[:12]


def _collect_tasks_by_ids(user_id, task_ids):
    tasks = []
    seen = set()
    for task_id in task_ids or []:
        normalized_id = int(task_id)
        if normalized_id in seen:
            continue
        task = db.session.get(Task, normalized_id)
        if task is None or task.user_id != user_id or task.status == "completed":
            continue
        tasks.append(task)
        seen.add(normalized_id)
    return tasks


def _collect_any_tasks_by_ids(user_id, task_ids):
    tasks = []
    seen = set()
    for task_id in task_ids or []:
        normalized_id = int(task_id)
        if normalized_id in seen:
            continue
        task = db.session.get(Task, normalized_id)
        if task is None or task.user_id != user_id:
            continue
        tasks.append(task)
        seen.add(normalized_id)
    return tasks


def _build_completion_snapshot(user_id, plan_date, morning_run):
    completed_tasks = Task.query.filter(
        Task.user_id == user_id,
        Task.status == "completed",
        Task.completed_at.isnot(None),
    ).all()
    completed_today = [
        item for item in completed_tasks if local_date(item.completed_at) == plan_date
    ]
    morning_top3 = _collect_any_tasks_by_ids(user_id, morning_run.top3_task_ids if morning_run else [])
    morning_committed = _collect_any_tasks_by_ids(user_id, morning_run.committed_task_ids if morning_run else [])
    top3_completed_count = 0
    committed_completed_count = 0
    for task_id in (morning_run.top3_task_ids if morning_run else []):
        task = db.session.get(Task, task_id)
        if task is not None and task.user_id == user_id and task.status == "completed" and local_date(task.completed_at) == plan_date:
            top3_completed_count += 1
    for task_id in (morning_run.committed_task_ids if morning_run else []):
        task = db.session.get(Task, task_id)
        if task is not None and task.user_id == user_id and task.status == "completed" and local_date(task.completed_at) == plan_date:
            committed_completed_count += 1
    unfinished_ids = []
    for collection in (
        morning_run.top3_task_ids if morning_run else [],
        morning_run.committed_task_ids if morning_run else [],
    ):
        for task_id in collection:
            task = db.session.get(Task, task_id)
            if task is None or task.user_id != user_id or task.status == "completed":
                continue
            if task.id not in unfinished_ids:
                unfinished_ids.append(task.id)
    return {
        "top3_total_count": len(morning_top3),
        "top3_completed_count": top3_completed_count,
        "committed_total_count": len(morning_committed),
        "committed_completed_count": committed_completed_count,
        "completed_task_ids": [item.id for item in completed_today],
        "unfinished_task_ids": unfinished_ids,
        "completed_task_count": len(completed_today),
    }


def _sum_task_minutes(tasks):
    return sum(max(0, int(item.estimated_duration_minutes or 0)) for item in tasks)


def _minutes_since_midnight(value):
    return (value.hour * 60) + value.minute


def _remaining_minutes_from_windows(plan_date, windows):
    if not isinstance(windows, list) or not windows:
        return {"focus": 0, "buffer": 0}
    today = local_date(utc_now())
    if plan_date > today:
        focus_total = 0
        buffer_total = 0
        for item in windows:
            window_remaining = max(0, int(item.get("duration_minutes") or 0))
            kind = str(item.get("kind") or "")
            if kind in ("core_work", "study"):
                focus_total += window_remaining
            elif kind == "rest":
                buffer_total += window_remaining
        return {"focus": focus_total, "buffer": buffer_total}
    if plan_date < today:
        return {"focus": 0, "buffer": 0}

    now_minutes = _minutes_since_midnight(local_now_naive())
    focus_total = 0
    buffer_total = 0
    for item in windows:
        try:
            start_text = str(item.get("start") or "00:00")
            end_text = str(item.get("end") or "00:00")
            start_minutes = (int(start_text[:2]) * 60) + int(start_text[3:5])
            end_minutes = (int(end_text[:2]) * 60) + int(end_text[3:5])
        except (TypeError, ValueError, IndexError):
            continue
        if end_minutes <= start_minutes:
            continue
        remaining = max(0, end_minutes - max(now_minutes, start_minutes))
        kind = str(item.get("kind") or "")
        if kind in ("core_work", "study"):
            focus_total += remaining
        elif kind == "rest":
            buffer_total += remaining
    return {"focus": focus_total, "buffer": buffer_total}


def _build_drift_payload(
    user_id,
    plan_date,
    run,
    top3_task_ids,
    committed_task_ids,
    capacity_payload,
):
    top3_tasks_any = _collect_any_tasks_by_ids(user_id, top3_task_ids)
    committed_tasks_any = _collect_any_tasks_by_ids(user_id, committed_task_ids)
    relevant_top3_tasks = [
        item for item in top3_tasks_any
        if _task_matches_date(item, plan_date) or _task_is_carryover(item, plan_date)
    ]
    relevant_committed_tasks = [
        item for item in committed_tasks_any
        if _task_matches_date(item, plan_date) or _task_is_carryover(item, plan_date)
    ]
    pending_committed_tasks = [item for item in relevant_committed_tasks if item.status != "completed"]
    relevant_top3_ids = {int(item.id) for item in relevant_top3_tasks}
    pending_non_top3 = [
        item for item in pending_committed_tasks
        if int(item.id) not in relevant_top3_ids
    ]
    pending_non_top3 = sorted(
        pending_non_top3,
        key=lambda item: _task_sort_key(item, plan_date),
    )

    top3_progress_count = 0
    committed_progress_count = 0
    for task in relevant_top3_tasks:
        completed_date = local_date(task.completed_at) if task.completed_at is not None else None
        if task.status == "completed" and completed_date == plan_date:
            top3_progress_count += 1
    for task in relevant_committed_tasks:
        completed_date = local_date(task.completed_at) if task.completed_at is not None else None
        if task.status == "completed" and completed_date == plan_date:
            committed_progress_count += 1

    selected_work_minutes = _sum_task_minutes(pending_committed_tasks)
    remaining_capacity_minutes = max(0, int(capacity_payload.get("remaining_minutes") or 0))
    remaining_committed_minutes = _sum_task_minutes(pending_committed_tasks)

    now_date = local_date(utc_now())
    if plan_date > now_date:
        day_progress_ratio = 0.0
    elif plan_date < now_date:
        day_progress_ratio = 1.0
    else:
        total_capacity_minutes = max(1, int(capacity_payload.get("total_capacity_minutes") or 0))
        occupied_minutes = max(0, int(capacity_payload.get("occupied_minutes") or 0))
        day_progress_ratio = min(1.0, float(occupied_minutes) / float(total_capacity_minutes))

    remaining_by_windows = _remaining_minutes_from_windows(plan_date, capacity_payload.get("time_windows") or [])
    remaining_focus_minutes = int(remaining_by_windows.get("focus") or 0)
    remaining_buffer_minutes = int(remaining_by_windows.get("buffer") or 0)
    overload_ratio = (
        float(selected_work_minutes) / float(max(1, remaining_capacity_minutes))
        if selected_work_minutes > 0 else 0.0
    )
    committed_completion_ratio = (
        float(committed_progress_count) / float(len(relevant_committed_tasks))
        if relevant_committed_tasks else 0.0
    )

    drift_types = []
    if relevant_committed_tasks and selected_work_minutes > remaining_capacity_minutes:
        drift_types.append("overload")
    if relevant_top3_tasks and (
        (day_progress_ratio >= 0.5 and top3_progress_count == 0)
        or (day_progress_ratio >= 0.8 and committed_completion_ratio < 0.4 and len(relevant_committed_tasks) >= 2)
    ):
        drift_types.append("lagging")
    if pending_committed_tasks and remaining_focus_minutes > 0 and remaining_committed_minutes > remaining_focus_minutes:
        drift_types.append("focus_conflict")
    if pending_committed_tasks and (
        (remaining_buffer_minutes <= 15 and remaining_committed_minutes > remaining_capacity_minutes)
        or (remaining_capacity_minutes <= 30 and remaining_committed_minutes > remaining_capacity_minutes)
    ):
        drift_types.append("buffer_exhausted")

    drift_level = "none"
    if drift_types:
        drift_level = "high" if (len(drift_types) >= 2 or overload_ratio >= 1.2 or day_progress_ratio >= 0.8) else "mild"
    if drift_level not in DRIFT_LEVELS:
        drift_level = "none"

    suggestions = []
    if "overload" in drift_types:
        affected = [int(item.id) for item in pending_non_top3[:2]]
        if not affected and len(top3_task_ids) > 1:
            affected = [int(item) for item in top3_task_ids[1:3]]
        suggestions.append(
            {
                "type": "shrink_today",
                "reason": "今天计划已超出可用容量，继续硬撑会导致后续任务整体滑动",
                "affected_task_ids": affected,
                "suggested_action": "将 1-2 个非核心任务移出今日，转入 tomorrow candidate",
            }
        )
    if "lagging" in drift_types:
        affected = [int(item.id) for item in pending_non_top3[:2]]
        suggestions.append(
            {
                "type": "shrink_today",
                "reason": "今日重点推进明显滞后，建议收缩范围，优先保住最重要事项",
                "affected_task_ids": affected,
                "suggested_action": "保留最高优先级 Top 3，其余任务转为 tomorrow candidate / postpone 候选",
            }
        )
    if "focus_conflict" in drift_types:
        affected = [int(item.id) for item in pending_non_top3[:2]]
        suggestions.append(
            {
                "type": "protect_focus",
                "reason": "当前计划会侵占专注块，执行质量会明显下降",
                "affected_task_ids": affected,
                "suggested_action": "优先把 Top 3 绑定剩余专注时段，非核心任务后移",
            }
        )
    if "buffer_exhausted" in drift_types:
        affected = [int(item.id) for item in pending_non_top3[:1]]
        suggestions.append(
            {
                "type": "create_buffer",
                "reason": "当前安排几乎没有缓冲空间，建议主动释放一个缓冲位",
                "affected_task_ids": affected,
                "suggested_action": "移出 1 个低优先级任务，留出缓冲空档",
            }
        )

    detected_at = None
    snapshot = {
        "drift_level": drift_level,
        "drift_types": drift_types,
        "remaining_capacity_minutes": remaining_capacity_minutes,
        "selected_work_minutes": selected_work_minutes,
        "top3_progress_count": top3_progress_count,
        "top3_total_count": len(relevant_top3_tasks),
        "committed_progress_count": committed_progress_count,
        "committed_total_count": len(relevant_committed_tasks),
        "remaining_focus_minutes": remaining_focus_minutes,
        "remaining_buffer_minutes": remaining_buffer_minutes,
        "day_progress_ratio": round(day_progress_ratio, 4),
    }
    if drift_types:
        if (
            run is not None
            and run.last_drift_detected_at is not None
            and run.parsed_drift_snapshot == snapshot
            and run.parsed_reschedule_suggestions == suggestions
        ):
            detected_at = run.last_drift_detected_at
        else:
            detected_at = utc_now()

    if run is not None and not drift_types and run.parsed_drift_snapshot:
        snapshot = run.parsed_drift_snapshot
        suggestions = run.parsed_reschedule_suggestions
        detected_at = run.last_drift_detected_at
        drift_level = str(snapshot.get("drift_level") or "none")
        drift_types = snapshot.get("drift_types") or []

    card_visible = bool(drift_types)
    if card_visible and run is not None:
        completed_at = run.drift_card_completed_at
        detected_value = detected_at or run.last_drift_detected_at
        if completed_at is not None and detected_value is not None and completed_at >= detected_value:
            card_visible = False

    return {
        "snapshot": snapshot,
        "suggestions": suggestions,
        "last_detected_at": detected_at,
        "card_visible": card_visible,
        "card_completed_at": run.drift_card_completed_at if run is not None else None,
    }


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


def _build_evening_summary(completion_snapshot, tomorrow_seed_tasks, reflection_note=None, risk_note=None):
    summary = "今日 Top 3 完成 {0}/{1}，承诺项完成 {2}/{3}".format(
        int(completion_snapshot.get("top3_completed_count") or 0),
        int(completion_snapshot.get("top3_total_count") or 0),
        int(completion_snapshot.get("committed_completed_count") or 0),
        int(completion_snapshot.get("committed_total_count") or 0),
    )
    if tomorrow_seed_tasks:
        summary += "；明日预选 {0}".format("、".join(task.title for task in tomorrow_seed_tasks[:3]))
    elif int(completion_snapshot.get("unfinished_task_ids") and len(completion_snapshot.get("unfinished_task_ids")) or 0):
        summary += "；仍有未完成事项待处理"
    if reflection_note:
        summary += "；复盘：{0}".format(reflection_note)
    elif risk_note:
        summary += "；风险：{0}".format(risk_note)
    return summary


def _serialize_run_with_tasks(run, list_name_map):
    if run is None:
        return None
    payload = run.to_dict(include_decisions=True)
    task_ids = []
    for collection in (
        run.top3_task_ids,
        run.committed_task_ids,
        run.candidate_task_ids,
        run.tomorrow_candidate_task_ids,
        run.tomorrow_top3_seed_task_ids,
    ):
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


def _build_morning_ritual_payload(user_id, plan_date, list_name_map):
    current_run = _get_latest_run(user_id, plan_date, mode="morning")
    previous_evening_run = _get_evening_run(user_id, plan_date - timedelta(days=1))
    carryover_tasks, yesterday_run = _build_yesterday_carryover_tasks(user_id, plan_date)
    candidate_tasks = _build_candidate_tasks(user_id, plan_date, list_name_map)
    capacity_payload = build_daily_capacity_display_payload(user_id, plan_date)

    if previous_evening_run is not None:
        seeded_tasks = _collect_tasks_by_ids(user_id, previous_evening_run.tomorrow_top3_seed_task_ids)
        seeded_tasks += _collect_tasks_by_ids(user_id, previous_evening_run.tomorrow_candidate_task_ids)
        merged = []
        seen = set()
        for task in seeded_tasks + candidate_tasks:
            if task.id in seen:
                continue
            merged.append(task)
            seen.add(task.id)
        candidate_tasks = merged[:12]

    current_top3_tasks = _collect_tasks_by_ids(user_id, current_run.top3_task_ids if current_run else [])
    current_committed_tasks = _collect_tasks_by_ids(user_id, current_run.committed_task_ids if current_run else [])
    drift_payload = _build_drift_payload(
        user_id,
        plan_date,
        current_run,
        current_run.top3_task_ids if current_run is not None else [],
        current_run.committed_task_ids if current_run is not None else [],
        capacity_payload,
    )
    drift_snapshot = drift_payload["snapshot"]
    reschedule_suggestions = drift_payload["suggestions"]

    return {
        "plan_date": plan_date.isoformat(),
        "mode": "morning",
        "run": _serialize_run_with_tasks(current_run, list_name_map),
        "status": current_run.status if current_run is not None else "idle",
        "summary": current_run.summary if current_run is not None else None,
        "top3_tasks": [_serialize_task(item, list_name_map) for item in current_top3_tasks],
        "committed_tasks": [_serialize_task(item, list_name_map) for item in current_committed_tasks],
        "carryover_tasks": [_serialize_task(item, list_name_map) for item in carryover_tasks],
        "candidate_tasks": [_serialize_task(item, list_name_map) for item in candidate_tasks],
        "capacity": capacity_payload,
        "drift_snapshot": drift_snapshot,
        "reschedule_suggestions": reschedule_suggestions,
        "drift": {
            "snapshot": drift_snapshot,
            "suggestions": reschedule_suggestions,
            "last_detected_at": serialize_datetime(drift_payload["last_detected_at"]),
            "card_completed_at": serialize_datetime(drift_payload["card_completed_at"]),
            "card_visible": bool(drift_payload["card_visible"]),
        },
        "yesterday_run": yesterday_run.to_dict(include_decisions=True) if yesterday_run is not None else None,
        "previous_evening_run": _serialize_run_with_tasks(previous_evening_run, list_name_map),
    }


def _build_evening_ritual_payload(user_id, plan_date, list_name_map):
    current_run = _get_latest_run(user_id, plan_date, mode="evening")
    morning_run = _get_latest_run(user_id, plan_date, mode="morning")
    completion_snapshot = current_run.parsed_completion_snapshot if current_run is not None and current_run.parsed_completion_snapshot else _build_completion_snapshot(
        user_id, plan_date, morning_run
    )
    completed_tasks = _collect_any_tasks_by_ids(user_id, completion_snapshot.get("completed_task_ids") or [])
    unfinished_tasks = _collect_tasks_by_ids(user_id, completion_snapshot.get("unfinished_task_ids") or [])
    if not unfinished_tasks:
        pending_today = Task.query.filter(Task.user_id == user_id, Task.status != "completed").all()
        unfinished_tasks = [
            item for item in pending_today if _task_matches_date(item, plan_date) or _task_is_carryover(item, plan_date)
        ][:8]
    tomorrow_candidate_tasks = _build_tomorrow_candidate_tasks(user_id, plan_date)
    if current_run is not None and current_run.tomorrow_candidate_task_ids:
        selected = _collect_tasks_by_ids(user_id, current_run.tomorrow_candidate_task_ids)
        merged = []
        seen = set()
        for task in selected + tomorrow_candidate_tasks:
            if task.id in seen:
                continue
            merged.append(task)
            seen.add(task.id)
        tomorrow_candidate_tasks = merged[:12]
    tomorrow_top3_seed_tasks = _collect_tasks_by_ids(
        user_id,
        current_run.tomorrow_top3_seed_task_ids if current_run is not None else [],
    )
    return {
        "plan_date": plan_date.isoformat(),
        "mode": "evening",
        "run": _serialize_run_with_tasks(current_run, list_name_map),
        "status": current_run.status if current_run is not None else "idle",
        "summary": current_run.summary if current_run is not None else None,
        "morning_run": _serialize_run_with_tasks(morning_run, list_name_map),
        "completion_overview": completion_snapshot,
        "completed_tasks": [_serialize_task(item, list_name_map) for item in completed_tasks],
        "unfinished_tasks": [_serialize_task(item, list_name_map) for item in unfinished_tasks],
        "tomorrow_candidate_tasks": [_serialize_task(item, list_name_map) for item in tomorrow_candidate_tasks],
        "tomorrow_top3_seed_tasks": [_serialize_task(item, list_name_map) for item in tomorrow_top3_seed_tasks],
        "capacity": build_daily_capacity_display_payload(user_id, plan_date),
    }


def build_daily_ritual_payload(user_id, target_date=None, mode="morning"):
    plan_date = target_date or local_date(utc_now())
    normalized_mode = _normalize_mode(mode)
    list_name_map = {
        item.id: item.name
        for item in TaskList.query.filter_by(user_id=user_id).all()
    }
    if normalized_mode == "evening":
        return _build_evening_ritual_payload(user_id, plan_date, list_name_map)
    return _build_morning_ritual_payload(user_id, plan_date, list_name_map)


def save_daily_ritual(user_id, target_date, payload, mark_completed=False):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")

    mode = _normalize_mode(payload.get("mode"))
    top3_task_ids = _normalize_task_ids(user_id, payload.get("top3_task_ids"))
    committed_task_ids = _normalize_task_ids(user_id, payload.get("committed_task_ids"))
    candidate_task_ids = _normalize_task_ids(user_id, payload.get("candidate_task_ids"))
    task_decisions = _normalize_decisions(
        user_id,
        payload.get("task_decisions", payload.get("carryover_decisions")),
    )
    tomorrow_candidate_task_ids = _normalize_task_ids(user_id, payload.get("tomorrow_candidate_task_ids"))
    tomorrow_top3_seed_task_ids = _normalize_task_ids(user_id, payload.get("tomorrow_top3_seed_task_ids"))

    if top3_task_ids and len(top3_task_ids) > 3:
        raise ValueError("top3_task_ids can contain at most 3 tasks")
    if tomorrow_top3_seed_task_ids and len(tomorrow_top3_seed_task_ids) > 3:
        raise ValueError("tomorrow_top3_seed_task_ids can contain at most 3 tasks")
    if mark_completed and mode == "morning" and not top3_task_ids:
        raise ValueError("top3_task_ids is required to complete ritual")

    if mode == "morning":
        top3_task_ids = _filter_morning_selection_task_ids(user_id, target_date, top3_task_ids)
        committed_task_ids = _filter_morning_selection_task_ids(user_id, target_date, committed_task_ids)
        candidate_task_ids = _filter_morning_selection_task_ids(
            user_id,
            target_date,
            candidate_task_ids,
            include_unscheduled=True,
        )
        if mark_completed and not top3_task_ids:
            raise ValueError("top3_task_ids is required to complete ritual")

    for task_id in top3_task_ids:
        if task_id not in committed_task_ids:
            committed_task_ids.append(task_id)
    for task_id in tomorrow_top3_seed_task_ids:
        if task_id not in tomorrow_candidate_task_ids:
            tomorrow_candidate_task_ids.append(task_id)

    run = _get_or_create_run(user_id, target_date, mode=mode)
    if mode == "morning":
        run.set_top3_task_ids(top3_task_ids)
        run.set_committed_task_ids(committed_task_ids)
        run.set_candidate_task_ids(candidate_task_ids)
    else:
        run.set_tomorrow_candidate_task_ids(tomorrow_candidate_task_ids)
        run.set_tomorrow_top3_seed_task_ids(tomorrow_top3_seed_task_ids)
    run.set_capacity_snapshot(build_daily_capacity_display_payload(user_id, target_date))

    carryover_snapshot = []
    decision_fallback_date = target_date if mode == "morning" else target_date + timedelta(days=1)
    for decision in task_decisions:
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
        _apply_task_decision(task, decision, decision_fallback_date)
    run.set_carryover_snapshot(carryover_snapshot)

    for decision in list(run.decisions):
        db.session.delete(decision)
    db.session.flush()
    for decision in task_decisions:
        db.session.add(
            DailyRitualTaskDecision(
                ritual_run_id=run.id,
                task_id=decision["task_id"],
                decision_type=decision["decision_type"],
                target_date=decision["target_date"],
                note=decision["note"],
            )
        )

    if mode == "morning":
        top3_tasks = [db.session.get(Task, task_id) for task_id in top3_task_ids]
        committed_tasks = [db.session.get(Task, task_id) for task_id in committed_task_ids]
        top3_tasks = [item for item in top3_tasks if item is not None]
        committed_tasks = [item for item in committed_tasks if item is not None]
        run.summary = str(payload.get("summary") or "").strip() or _build_summary(
            top3_tasks,
            committed_tasks,
            run.parsed_capacity_snapshot,
        )
        drift_payload = _build_drift_payload(
            user_id,
            target_date,
            run,
            run.top3_task_ids,
            run.committed_task_ids,
            run.parsed_capacity_snapshot,
        )
        run.set_drift_snapshot(drift_payload["snapshot"])
        run.set_reschedule_suggestions(drift_payload["suggestions"])
        run.last_drift_detected_at = drift_payload["last_detected_at"]
    else:
        run.reflection_note = str(payload.get("reflection_note") or "").strip() or None
        run.risk_note = str(payload.get("risk_note") or "").strip() or None
        morning_run = _get_latest_run(user_id, target_date, mode="morning")
        completion_snapshot = _build_completion_snapshot(user_id, target_date, morning_run)
        run.set_completion_snapshot(completion_snapshot)
        tomorrow_seed_tasks = [
            db.session.get(Task, task_id) for task_id in tomorrow_top3_seed_task_ids
        ]
        tomorrow_seed_tasks = [item for item in tomorrow_seed_tasks if item is not None]
        run.summary = str(payload.get("summary") or "").strip() or _build_evening_summary(
            completion_snapshot,
            tomorrow_seed_tasks,
            reflection_note=run.reflection_note,
            risk_note=run.risk_note,
        )
    run.status = "completed" if mark_completed else str(payload.get("status") or "draft").strip().lower()
    if run.status not in RUN_STATUSES:
        raise ValueError("unsupported ritual status")
    run.completed_at = utc_now() if run.status == "completed" else None
    db.session.commit()
    return build_daily_ritual_payload(user_id, target_date, mode=mode)


def complete_drift_card(user_id, target_date):
    run = _get_or_create_run(user_id, target_date, mode="morning")
    capacity_payload = build_daily_capacity_display_payload(user_id, target_date)
    drift_payload = _build_drift_payload(
        user_id,
        target_date,
        run,
        run.top3_task_ids,
        run.committed_task_ids,
        capacity_payload,
    )
    run.set_capacity_snapshot(capacity_payload)
    run.set_drift_snapshot(drift_payload["snapshot"])
    run.set_reschedule_suggestions(drift_payload["suggestions"])
    run.last_drift_detected_at = drift_payload["last_detected_at"]
    run.drift_card_completed_at = utc_now()
    db.session.commit()
    return build_daily_ritual_payload(user_id, target_date, mode="morning")
