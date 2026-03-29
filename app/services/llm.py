import ipaddress
import json
import re
import socket
from datetime import datetime, time, timedelta
from html import escape
from dateutil import parser as dateutil_parser
from urllib.parse import urlencode, urlparse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app
from itsdangerous import BadSignature, BadTimeSignature, URLSafeTimedSerializer

from app.common.priority import coerce_priority_for_display
from app.common.time import (
    get_app_timezone,
    get_app_timezone_name,
    local_date,
    local_now,
    parse_iso_datetime,
    serialize_datetime,
    serialize_local_datetime,
    to_local_datetime,
    to_utc_naive,
    utc_now,
)
from app.extensions import db
from app.models import (
    LLMConfig,
    PlanProposal,
    Task,
    TaskList,
    TaskScheduleSuggestion,
    UserPreference,
    WeeklyGoal,
    WeeklySummaryReport,
)
from app.services.notifications import (
    _build_general_message_html,
    get_enabled_notification_providers_for_user,
    push_message_for_user,
    send_email_message_to_user,
)
from app.services.daily_capacity import (
    build_capacity_overview_for_range,
    build_daily_capacity_payload,
    build_suggestion_task_minutes,
)
from app.services.user_preferences import (
    get_user_preference_payload,
    get_weekend_weekdays,
    get_user_week_start_day,
    get_week_end_date,
    get_week_start_date,
)
from app.services.tasks import (
    build_priority_ordering,
    normalize_priority,
    sync_task_schedule_fields,
)


SUPPORTED_LLM_PROVIDERS = ("openai_compatible", "deepseek")
PLAN_PROPOSAL_TOKEN_SALT = "plan-proposal-response"
SUPPORTED_PLANNING_HORIZON_DAYS = (1, 3, 5)


def _parse_wall_clock_datetime_text(value):
    if value in (None, ""):
        return None
    parsed = dateutil_parser.isoparse(str(value).strip())
    return parsed.replace(tzinfo=None)


def _parse_llm_storage_datetime_text(value):
    return parse_iso_datetime(value)


def _is_private_ip(hostname):
    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False
    for family, _, _, _, sockaddr in infos:
        ip_str = sockaddr[0]
        ip = ipaddress.ip_address(ip_str)
        if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
            return True
    return False


def _validate_api_base(api_base):
    parsed = urlparse(api_base or "")
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("api_base must be http/https URL")
    if _is_private_ip(parsed.hostname):
        raise ValueError("api_base host is not allowed")
    return parsed


def get_llm_config_for_user(user_id):
    return LLMConfig.query.filter_by(user_id=user_id).first()


def _build_task_snapshot(task):
    completion_timing = task.get_completion_timing()
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": coerce_priority_for_display(task.priority),
        "estimated_duration_minutes": task.estimated_duration_minutes,
        "start_at": serialize_datetime(task.start_at),
        "due_date": serialize_datetime(task.due_date),
        "completed_at": serialize_datetime(task.completed_at),
        "completion_timing": completion_timing,
        "completed_on_time": completion_timing in (
            "completed_on_time",
            "completed_early",
        ),
        "completed_late": completion_timing == "completed_late",
        "completion_delay_seconds": task.get_completion_delay_seconds(),
        "reschedule_count": int(task.reschedule_count or 0),
        "tags": task.tags,
        "list_id": task.list_id,
        "list_name": getattr(getattr(task, "task_list", None), "name", None),
        "weekly_goal_id": task.weekly_goal_id,
        "weekly_goal_title": getattr(
            getattr(task, "weekly_goal", None),
            "title",
            None,
        ),
    }


def _build_weekly_goal_snapshot(goal):
    tasks = list(goal.tasks)
    completed_task_count = len(
        [task for task in tasks if task.status == "completed"]
    )
    return {
        "id": goal.id,
        "title": goal.title,
        "description": goal.description,
        "status": goal.status,
        "sort_order": goal.sort_order,
        "week_start_date": goal.week_start_date.isoformat(),
        "week_end_date": goal.week_end_date.isoformat(),
        "task_count": len(tasks),
        "completed_task_count": completed_task_count,
        "pending_task_count": len(tasks) - completed_task_count,
        "completion_rate": (
            round(float(completed_task_count) / float(len(tasks)), 4)
            if tasks
            else 0.0
        ),
        "tasks": [_build_task_snapshot(task) for task in tasks],
    }


def _get_weekly_goals_for_window(user_id, start_at, end_at):
    start_date = to_local_datetime(start_at).date()
    end_date = to_local_datetime(end_at).date()
    return (
        WeeklyGoal.query.filter_by(user_id=user_id)
        .filter(WeeklyGoal.week_start_date <= end_date)
        .filter(WeeklyGoal.week_end_date >= start_date)
        .order_by(
            WeeklyGoal.week_start_date.desc(),
            WeeklyGoal.sort_order.asc(),
            WeeklyGoal.id.asc(),
        )
        .all()
    )


def _build_candidate_task_snapshot(task):
    payload = _build_task_snapshot(task)
    payload["schedule_state"] = {
        "has_start_at": task.start_at is not None,
        "has_due_date": task.due_date is not None,
    }
    return payload


def get_user_preference_for_user(user_id):
    return UserPreference.query.filter_by(user_id=user_id).first()


def _build_user_preference_payload(user_id):
    preference = get_user_preference_for_user(user_id)
    normalized_preference = get_user_preference_payload(user_id)
    if preference is None:
        return {
            "learning_enabled": False,
            "preference": normalized_preference,
            "learned_summary": None,
        }
    planning_horizon_days = normalized_preference.get("planning_horizon_days")
    if planning_horizon_days not in SUPPORTED_PLANNING_HORIZON_DAYS:
        normalized_preference["planning_horizon_days"] = 3
    if "weekday_work_start" in normalized_preference:
        normalized_preference.setdefault(
            "weekday_work_morning_start",
            normalized_preference.get("weekday_work_start"),
        )
    if "weekday_work_end" in normalized_preference:
        normalized_preference.setdefault(
            "weekday_work_morning_end",
            normalized_preference.get("weekday_work_end"),
        )
    return {
        "learning_enabled": preference.learning_enabled,
        "preference": normalized_preference,
        "learned_summary": preference.last_learning_summary,
    }


def _build_week_context_payload(user_id):
    week_start_day = get_user_week_start_day(user_id)
    weekend_weekdays = get_weekend_weekdays(week_start_day)
    weekday_labels = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    weekend_labels = [weekday_labels[index] for index in weekend_weekdays]
    workday_labels = [
        weekday_labels[index]
        for index in range(7)
        if index not in weekend_weekdays
    ]
    return {
        "week_start_day": week_start_day,
        "week_start_day_label": "周日" if week_start_day == "sunday" else "周一",
        "workdays": workday_labels,
        "weekend_days": weekend_labels,
        "notes": "工作日与休息日判断必须遵循用户的每周开始时间偏好。",
    }


def _build_plan_generation_context(user_id):
    return {
        "user_preference": _build_user_preference_payload(user_id),
        "week_context": _build_week_context_payload(user_id),
    }


def _plan_generation_context_changed(user_id, proposal):
    if proposal is None:
        return False
    existing_context = proposal.parsed_raw_response.get("planning_context")
    return existing_context != _build_plan_generation_context(user_id)


def _get_planning_horizon_days_for_user(user_id):
    preference = get_user_preference_for_user(user_id)
    if preference is None:
        return 3
    days = preference.preference.get("planning_horizon_days")
    return days if days in SUPPORTED_PLANNING_HORIZON_DAYS else 3


def _get_planning_horizon_label(days):
    return {
        1: "一日",
        3: "三日",
        5: "五日",
    }.get(days, "{0}日".format(days))


def _time_bucket_label(hour):
    if 6 <= hour < 12:
        return "morning"
    if 12 <= hour < 18:
        return "afternoon"
    if 18 <= hour < 24:
        return "evening"
    return "late_night"


def _get_recent_learning_tasks(user, days=7, limit=40):
    window_start_at = utc_now() - timedelta(days=days)
    return (
        Task.query.filter(Task.user_id == user.id)
        .filter(
            (Task.updated_at >= window_start_at)
            | (Task.created_at >= window_start_at)
            | (Task.completed_at >= window_start_at)
            | (Task.start_at >= window_start_at)
            | (Task.due_date >= window_start_at)
        )
        .order_by(Task.updated_at.desc(), Task.id.desc())
        .limit(limit)
        .all()
    )


def _build_learning_summary(user):
    preference = get_user_preference_for_user(user.id)
    if preference is None or not preference.learning_enabled:
        return {"summary": None, "recent_tasks": []}

    tasks = _get_recent_learning_tasks(user)
    if not tasks:
        preference.last_learning_summary = None
        preference.last_learned_at = utc_now()
        db.session.commit()
        return {"summary": None, "recent_tasks": []}

    bucket_counts = {}
    weekday_counts = {}
    tag_counts = {}
    for task in tasks:
        reference_time = task.start_at or task.due_date or task.completed_at
        if reference_time is None:
            continue
        local_time = to_local_datetime(reference_time)
        bucket = _time_bucket_label(local_time.hour)
        bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
        weekday_name = local_time.strftime("%A")
        weekday_counts[weekday_name] = weekday_counts.get(weekday_name, 0) + 1
        for tag in task.tags[:3]:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    top_bucket = max(bucket_counts, key=bucket_counts.get) if bucket_counts else None
    top_weekday = max(weekday_counts, key=weekday_counts.get) if weekday_counts else None
    top_tags = [item[0] for item in sorted(tag_counts.items(), key=lambda item: (-item[1], item[0]))[:3]]

    parts = []
    if top_bucket:
        parts.append("用户近期更常在 {0} 安排任务".format(top_bucket))
    if top_weekday:
        parts.append("高频活跃日为 {0}".format(top_weekday))
    if top_tags:
        parts.append("高频主题包括 {0}".format("、".join(top_tags)))

    summary = "；".join(parts) if parts else None
    preference.last_learning_summary = summary
    preference.last_learned_at = utc_now()
    db.session.commit()
    return {
        "summary": summary,
        "recent_tasks": [_build_task_snapshot(task) for task in tasks],
    }


def _call_openai_compatible(config, messages, response_format=None):
    parsed_base = _validate_api_base(config.api_base)
    payload = {
        "model": config.model_name,
        "messages": messages,
        "temperature": config.config.get("temperature", 0.2),
    }
    if response_format is not None:
        payload["response_format"] = response_format

    body = json.dumps(payload).encode("utf-8")
    request = Request(
        parsed_base.geturl().rstrip("/") + "/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + config.api_key,
        },
    )

    timeout_seconds = current_app.config["LLM_REQUEST_TIMEOUT_SECONDS"]
    try:
        timeout_seconds = int(config.config.get("timeout_seconds", timeout_seconds))
    except (TypeError, ValueError):
        timeout_seconds = current_app.config["LLM_REQUEST_TIMEOUT_SECONDS"]
    timeout_seconds = max(60, timeout_seconds)

    response_body = urlopen(request, timeout=timeout_seconds).read().decode("utf-8")
    parsed = json.loads(response_body)
    return {
        "content": parsed["choices"][0]["message"]["content"],
        "usage": parsed.get("usage") or {},
        "raw": parsed,
    }


def _call_llm(config, messages, expect_json=False):
    if config.provider not in ("openai_compatible", "deepseek"):
        raise ValueError("Unsupported LLM provider")

    response_format = {"type": "json_object"} if expect_json else None
    return _call_openai_compatible(
        config,
        messages,
        response_format=response_format,
    )


def _extract_token_usage(payload):
    usage = payload.get("usage") or {}
    return {
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
        "total_tokens": int(usage.get("total_tokens") or 0),
    }


def _render_inline_summary_html(text):
    escaped = escape(text or "")
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)


def _render_summary_html(summary):
    blocks = []
    current_list = []
    table_rows = []

    def flush_list():
        nonlocal current_list
        if not current_list:
            return
        items = "".join(
            "<li>{0}</li>".format(_render_inline_summary_html(item))
            for item in current_list
        )
        blocks.append("<ul>{0}</ul>".format(items))
        current_list = []

    def flush_table():
        nonlocal table_rows
        if len(table_rows) < 2:
            table_rows = []
            return
        header = table_rows[0]
        body = table_rows[1:]
        if body and all(set(cell.strip("-: ")) == set() for cell in body[0]):
            body = body[1:]
        thead = "".join(
            "<th>{0}</th>".format(_render_inline_summary_html(cell))
            for cell in header
        )
        tbody = "".join(
            "<tr>{0}</tr>".format(
                "".join(
                    "<td>{0}</td>".format(_render_inline_summary_html(cell))
                    for cell in row
                )
            )
            for row in body
        )
        blocks.append(
            "<table><thead><tr>{0}</tr></thead><tbody>{1}</tbody></table>".format(
                thead, tbody
            )
        )
        table_rows = []

    for raw_line in (summary or "").splitlines():
        line = raw_line.strip()
        if not line:
            flush_list()
            flush_table()
            continue
        if line.startswith("|") and line.endswith("|"):
            flush_list()
            table_rows.append(
                [cell.strip() for cell in line.strip("|").split("|")]
            )
            continue
        flush_table()
        if line.startswith(("- ", "* ", "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.")):
            current_list.append(line[2:].strip() if line[1] == " " else line.split(".", 1)[1].strip())
            continue
        flush_list()
        if "：" in line or ":" in line:
            blocks.append("<p><strong>{0}</strong></p>".format(_render_inline_summary_html(line)))
        else:
            blocks.append("<p>{0}</p>".format(_render_inline_summary_html(line)))
    flush_list()
    flush_table()
    return "\n".join(blocks) if blocks else "<p>暂无内容</p>"


def _build_weekly_summary_stats(tasks, end_at):
    overdue_count = 0
    scheduled_count = 0
    completed_scheduled_count = 0
    completed_count = 0
    completed_on_time_count = 0
    completed_late_count = 0
    pending_count = 0
    pending_scheduled_count = 0
    reschedule_count = 0
    priority_counts = {"high": 0, "medium": 0, "low": 0}
    list_counts = {}
    for task in tasks:
        status = str(task.get("status") or "").lower()
        due_date = parse_iso_datetime(task["due_date"]) if task.get("due_date") else None
        priority = str(task.get("priority") or "medium").lower()
        list_name = str(task.get("list_name") or "未分类")
        completion_timing = str(task.get("completion_timing") or "")
        if task.get("start_at") or task.get("due_date"):
            scheduled_count += 1
            if status == "completed":
                completed_scheduled_count += 1
            else:
                pending_scheduled_count += 1
        if status == "completed":
            completed_count += 1
            if completion_timing in ("completed_on_time", "completed_early"):
                completed_on_time_count += 1
            elif completion_timing == "completed_late":
                completed_late_count += 1
        else:
            pending_count += 1
            if due_date is not None and due_date < end_at:
                overdue_count += 1
        if priority in priority_counts:
            priority_counts[priority] += 1
        list_counts[list_name] = list_counts.get(list_name, 0) + 1
        reschedule_count += max(0, int(task.get("reschedule_count") or 0))
    top_lists = sorted(
        list_counts.items(),
        key=lambda item: (-item[1], item[0]),
    )[:5]
    scheduled_base = max(scheduled_count, 1)
    return {
        "total_task_count": len(tasks),
        "completed_task_count": completed_count,
        "completed_scheduled_task_count": completed_scheduled_count,
        "completed_on_time_count": completed_on_time_count,
        "completed_late_count": completed_late_count,
        "pending_task_count": pending_count,
        "pending_scheduled_task_count": pending_scheduled_count,
        "overdue_task_count": overdue_count,
        "scheduled_task_count": scheduled_count,
        "reschedule_count": reschedule_count,
        "quality_metrics": {
            "plan_hit_rate": round(float(completed_on_time_count) / float(scheduled_base), 4),
            "completion_rate": round(float(completed_scheduled_count) / float(scheduled_base), 4),
            "on_time_completion_rate": round(float(completed_on_time_count) / float(scheduled_base), 4),
            "late_completion_rate": round(float(completed_late_count) / float(scheduled_base), 4),
            "unfinished_rate": round(float(pending_scheduled_count) / float(scheduled_base), 4),
            "reschedule_count": reschedule_count,
        },
        "priority_counts": priority_counts,
        "top_lists": [
            {"list_name": name, "task_count": count}
            for name, count in top_lists
        ],
    }


def _require_enabled_config(user_id):
    config = get_llm_config_for_user(user_id)
    if config is None or not config.enabled:
        raise ValueError("LLM config is not enabled")
    return config


def _task_overlaps_window(task, window_start_at, window_end_at):
    task_start = task.start_at
    task_end = task.due_date or task.start_at
    if task_start is None or task_end is None:
        return False
    return task_start <= window_end_at and task_end >= window_start_at


def _get_fixed_tasks_for_window(user_id, window_start_at, window_end_at):
    tasks = (
        Task.query.filter(Task.user_id == user_id, Task.status != "completed")
        .filter(Task.start_at.isnot(None), Task.due_date.isnot(None))
        .order_by(Task.start_at.asc(), Task.due_date.asc(), Task.id.asc())
        .all()
    )
    return [
        task
        for task in tasks
        if _task_overlaps_window(task, window_start_at, window_end_at)
        and not _is_inbox_list_name(getattr(getattr(task, "task_list", None), "name", None))
    ]


def _get_fixed_inbox_tasks_for_window(user_id, window_start_at, window_end_at):
    tasks = (
        Task.query.filter(Task.user_id == user_id, Task.status != "completed")
        .filter(Task.start_at.isnot(None), Task.due_date.isnot(None))
        .order_by(Task.start_at.asc(), Task.due_date.asc(), Task.id.asc())
        .all()
    )
    return [
        task
        for task in tasks
        if _task_overlaps_window(task, window_start_at, window_end_at)
        and _is_inbox_list_name(getattr(getattr(task, "task_list", None), "name", None))
    ]


def _get_candidate_tasks_for_window(user_id):
    return (
        Task.query.filter(Task.user_id == user_id, Task.status != "completed")
        .filter((Task.start_at.is_(None)) | (Task.due_date.is_(None)))
        .order_by(
            build_priority_ordering(Task.priority).desc(),
            Task.created_at.asc(),
        )
        .all()
    )


def _build_relocatable_fixed_task_snapshot(task):
    payload = _build_task_snapshot(task)
    payload["schedule_state"] = {
        "has_start_at": True,
        "has_due_date": True,
    }
    payload["needs_list_assignment_only"] = True
    return payload


def _get_weekly_summary_report(user_id, start_at, end_at):
    return WeeklySummaryReport.query.filter_by(
        user_id=user_id,
        start_at=start_at,
        end_at=end_at,
    ).first()


def _get_weekly_summary_tasks(user_id, start_at, end_at):
    return (
        Task.query.filter_by(user_id=user_id)
        .filter(
            (Task.created_at >= start_at)
            | (Task.updated_at >= start_at)
            | (Task.completed_at >= start_at)
            | (Task.start_at >= start_at)
            | (Task.due_date >= start_at)
        )
        .filter(Task.created_at <= end_at + timedelta(days=30))
        .order_by(Task.updated_at.asc(), Task.created_at.asc())
        .all()
    )


def _serialize_weekly_summary_report(report):
    task_snapshots = [
        _build_task_snapshot(task)
        for task in _get_weekly_summary_tasks(
            report.user_id,
            report.start_at,
            report.end_at,
        )
    ]
    payload = report.to_dict()
    payload["weekly_stats"] = _build_weekly_summary_stats(
        task_snapshots,
        report.end_at,
    )
    payload["weekly_goals"] = [
        _build_weekly_goal_snapshot(goal)
        for goal in _get_weekly_goals_for_window(
            report.user_id,
            report.start_at,
            report.end_at,
        )
    ]
    return payload


def _resolve_current_week_window_for_user(user_id):
    today = local_date(utc_now())
    week_start_day = get_user_week_start_day(user_id)
    start_date = get_week_start_date(today, week_start_day)
    end_date = get_week_end_date(today, week_start_day)
    return _build_window_bounds(start_date, end_date)


def get_existing_weekly_summary(user, start_at=None, end_at=None):
    end_at = end_at or utc_now()
    start_at = start_at or (end_at - timedelta(days=7))
    report = _get_weekly_summary_report(user.id, start_at, end_at)
    if report is None:
        return None
    return _serialize_weekly_summary_report(report)


def _get_inbox_list_ids(user_id):
    return [
        item.id
        for item in TaskList.query.filter_by(user_id=user_id).all()
        if item.name and item.name.strip().lower() in ("inbox", "收集箱")
    ]


def _is_inbox_list_name(name):
    return bool(name) and str(name).strip().lower() in ("inbox", "收集箱")


def _has_new_inbox_tasks_since(user_id, since_at):
    inbox_list_ids = _get_inbox_list_ids(user_id)
    if not inbox_list_ids:
        return False
    return (
        Task.query.filter(Task.user_id == user_id)
        .filter(Task.list_id.in_(inbox_list_ids))
        .filter(Task.created_at > since_at)
        .count()
        > 0
    )


def _get_latest_plan_proposal_for_user(user_id):
    return (
        PlanProposal.query.filter_by(user_id=user_id)
        .filter(PlanProposal.status != "failed")
        .order_by(PlanProposal.created_at.desc(), PlanProposal.id.desc())
        .first()
    )


def get_plan_proposal_generation_state(user):
    latest_proposal = _get_latest_plan_proposal_for_user(user.id)
    if latest_proposal is None:
        return {
            "can_generate": True,
            "reason": "尚未生成过规划预案。",
            "has_new_inbox_tasks": False,
            "has_preference_changes": False,
            "latest_proposal": None,
        }

    has_new_inbox_tasks = _has_new_inbox_tasks_since(user.id, latest_proposal.created_at)
    has_preference_changes = _plan_generation_context_changed(user.id, latest_proposal)
    if latest_proposal.status == "rejected":
        reason = "上一份预案已被拒绝，可以结合反馈重新生成。"
        can_generate = True
    elif has_preference_changes:
        reason = "规划偏好已更新，可以重新生成预案。"
        can_generate = True
    elif has_new_inbox_tasks:
        reason = "收集箱中有新增任务，可以重新生成预案。"
        can_generate = True
    else:
        reason = "当前没有新的收集箱任务，且上一份预案未被拒绝。"
        can_generate = False

    return {
        "can_generate": can_generate,
        "reason": reason,
        "has_new_inbox_tasks": has_new_inbox_tasks,
        "has_preference_changes": has_preference_changes,
        "latest_proposal": latest_proposal.to_dict(include_suggestions=True),
    }


def _get_latest_rejected_proposal_feedback(user_id):
    proposal_context = _get_latest_rejected_proposal_context(user_id)
    if proposal_context is None:
        return None
    return proposal_context["rejection_feedback"]


def _get_latest_rejected_proposal_context(user_id):
    proposal = (
        PlanProposal.query.filter_by(user_id=user_id, status="rejected")
        .order_by(PlanProposal.responded_at.desc(), PlanProposal.id.desc())
        .first()
    )
    if proposal is None:
        return None
    feedback = proposal.parsed_raw_response.get("rejection_feedback")
    if not isinstance(feedback, str) or not feedback.strip():
        return None

    fixed_task_ids = proposal.parsed_raw_response.get("fixed_task_ids") or []
    fixed_tasks = []
    if fixed_task_ids:
        fixed_tasks = [
            _build_task_snapshot(task)
            for task in Task.query.filter(Task.id.in_(fixed_task_ids)).all()
        ]

    suggestions = sorted(
        proposal.suggestions,
        key=lambda item: (
            item.proposed_start_at or datetime.max,
            item.proposed_due_date or datetime.max,
            item.id,
        ),
    )
    return {
        "proposal_id": proposal.id,
        "title": proposal.title,
        "summary": proposal.summary,
        "window_start_at": serialize_datetime(proposal.window_start_at),
        "window_end_at": serialize_datetime(proposal.window_end_at),
        "fixed_tasks": fixed_tasks,
        "suggestions": [
            {
                "task_id": item.task_id,
                "task_title": item.task.title if item.task else None,
                "proposed_start_at": serialize_datetime(item.proposed_start_at),
                "proposed_due_date": serialize_datetime(item.proposed_due_date),
                "proposed_list_id": item.proposed_list_id,
                "proposed_priority": item.proposed_priority,
                "needs_reminder": item.proposed_notify_enabled,
                "reasoning": item.reasoning,
            }
            for item in suggestions
        ],
        "rejection_feedback": feedback.strip(),
    }


def generate_weekly_summary(
    user,
    start_at=None,
    end_at=None,
    push_notify=False,
    send_email=False,
):
    config = _require_enabled_config(user.id)
    if start_at is None or end_at is None:
        resolved_start_at, resolved_end_at = _resolve_current_week_window_for_user(user.id)
        start_at = start_at or resolved_start_at
        end_at = end_at or resolved_end_at
    existing_report = _get_weekly_summary_report(user.id, start_at, end_at)
    if existing_report is not None:
        payload = _serialize_weekly_summary_report(existing_report)
        payload["notification"] = {
            "sent_count": 0,
            "sent_channels": [],
            "failed_channels": [],
        }
        return payload
    learning_context = _build_learning_summary(user)

    tasks = _get_weekly_summary_tasks(user.id, start_at, end_at)
    weekly_goals = _get_weekly_goals_for_window(user.id, start_at, end_at)

    task_snapshots = [_build_task_snapshot(task) for task in tasks]
    summary_stats = _build_weekly_summary_stats(task_snapshots, end_at)
    week_context = _build_week_context_payload(user.id)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a productivity assistant. Write a concise weekly work "
                "report in Chinese. Include: 1) key completed work, "
                "2) unfinished or blocked work, 3) an evaluation of execution "
                "quality and planning quality, 4) specific improvement "
                "suggestions for next week. Output in Markdown. Include at "
                "least one compact Markdown table with concrete weekly metrics. "
                "When reasoning about this week, next week, workdays, and rest days, "
                "strictly follow the user's configured week_start_day and derived "
                "workday/weekend definitions instead of assuming Monday-start weeks."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "start_at": serialize_datetime(start_at),
                    "end_at": serialize_datetime(end_at),
                    "tasks": task_snapshots,
                    "weekly_goals": [
                        _build_weekly_goal_snapshot(goal) for goal in weekly_goals
                    ],
                    "weekly_stats": summary_stats,
                    "planning_quality": summary_stats["quality_metrics"],
                    "week_context": week_context,
                    "user_preference": _build_user_preference_payload(user.id),
                    "learning_context": learning_context,
                },
                ensure_ascii=True,
            ),
        },
    ]

    llm_result = _call_llm(config, messages, expect_json=False)
    summary = str(llm_result.get("content") or "").strip()
    usage = _extract_token_usage(llm_result)
    html_summary = _render_summary_html(summary)
    notify_result = {
        "sent_count": 0,
        "sent_channels": [],
        "failed_channels": [],
    }
    if push_notify and summary:
        notify_result = push_message_for_user(
            user,
            title="Weekly Task Summary",
            message=summary,
        )

    report = WeeklySummaryReport(
        user_id=user.id,
        start_at=start_at,
        end_at=end_at,
        summary=summary,
        html_summary=html_summary,
        model_name=config.model_name,
        task_count=len(task_snapshots),
        prompt_tokens=usage["prompt_tokens"],
        completion_tokens=usage["completion_tokens"],
        total_tokens=usage["total_tokens"],
    )
    db.session.add(report)
    db.session.commit()

    email_sent = False
    email_error = None
    if send_email and summary:
        try:
            send_email_message_to_user(
                user,
                "Weekly Task Summary",
                summary,
                _build_general_message_html("Weekly Task Summary", summary),
            )
            email_sent = True
        except ValueError as exc:
            email_error = str(exc)

    payload = _serialize_weekly_summary_report(report)
    payload["already_exists"] = False
    payload["email_sent"] = email_sent
    payload["email_error"] = email_error
    payload["notification"] = notify_result
    return payload


def parse_natural_language_task_with_llm(user, text, fallback_list_id=None):
    config = _require_enabled_config(user.id)
    learning_context = _build_learning_summary(user)
    available_lists = [
        {"id": item.id, "name": item.name}
        for item in TaskList.query.filter_by(user_id=user.id)
        .order_by(TaskList.created_at.asc(), TaskList.id.asc())
        .all()
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "You are a Chinese task parsing assistant. Return strict JSON. "
                "Extract a task title, optional description, target_list_name, "
                "priority, tags, estimated_duration_minutes, start_at, due_date, and reminder_at. "
                "Prefer concise titles. If the user mentions work/life/study context, "
                "map it to the most suitable list name from available_lists. "
                "Priority must be one of high,medium,low. "
                "If the user mentions a duration such as 30 minutes, 1 hour, or 2.5 hours, "
                "convert it into estimated_duration_minutes. "
                "If the user does not mention a duration, infer a practical estimate for one focused session. "
                "Return a positive integer minute value, usually between 30 and 180. "
                "Use the provided current_system_time/current_system_timezone as the "
                "authoritative reference for relative expressions such as 今天、明早、今晚. "
                "Return local wall-clock datetimes aligned with that system timezone."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "text": text,
                    "available_lists": available_lists,
                    "default_list_id": fallback_list_id,
                    "current_system_time": serialize_local_datetime(local_now()),
                    "current_system_timezone": get_app_timezone_name(),
                    "user_preference": _build_user_preference_payload(user.id),
                    "learning_context": learning_context,
                },
                ensure_ascii=True,
            ),
        },
    ]

    parsed = json.loads(_call_llm(config, messages, expect_json=True)["content"])
    title = str(parsed.get("title") or "").strip()
    if not title:
        raise ValueError("LLM did not return a valid title")

    resolved_list_id = _resolve_proposed_list_id(
        user.id,
        type("TaskStub", (), {"list_id": fallback_list_id})(),
        parsed.get("target_list_name"),
    )
    if not resolved_list_id:
        raise ValueError("LLM did not return a resolvable list name")

    task_payload = {
        "title": title,
        "list_id": resolved_list_id,
    }
    if parsed.get("description"):
        task_payload["description"] = str(parsed.get("description")).strip()

    priority = parsed.get("priority")
    if priority not in (None, ""):
        task_payload["priority"] = _normalize_proposed_priority(
            type("TaskStub", (), {"priority": "medium"})(),
            priority,
        )

    tags = parsed.get("tags")
    if isinstance(tags, list):
        task_payload["tags"] = [str(item).strip() for item in tags if str(item).strip()]

    estimated_duration_minutes = parsed.get("estimated_duration_minutes")
    if estimated_duration_minutes not in (None, ""):
        try:
            estimated_duration_minutes = int(estimated_duration_minutes)
        except (TypeError, ValueError):
            estimated_duration_minutes = None
        if estimated_duration_minutes and estimated_duration_minutes > 0:
            task_payload["estimated_duration_minutes"] = estimated_duration_minutes
    if "estimated_duration_minutes" not in task_payload:
        task_payload["estimated_duration_minutes"] = 30

    for field in ("start_at", "due_date", "reminder_at"):
        value = parsed.get(field)
        if value in (None, ""):
            continue
        try:
            task_payload[field] = _parse_wall_clock_datetime_text(value).isoformat()
        except ValueError:
            continue

    return {
        "task_payload": task_payload,
        "raw_response": parsed,
        "model_name": config.model_name,
    }


def _normalize_suggestion_window(task, proposed_start_at, proposed_due_date):
    final_start_at = task.start_at or proposed_start_at
    final_due_date = task.due_date or proposed_due_date
    if final_start_at is None or final_due_date is None:
        raise ValueError("Suggestion must resolve both start_at and due_date")
    if final_due_date < final_start_at:
        raise ValueError("Suggestion due_date must be after start_at")
    if (
        task.start_at is None
        and task.due_date is None
        and (final_due_date - final_start_at) > timedelta(hours=6)
    ):
        final_due_date = final_start_at + timedelta(hours=3)
    return final_start_at, final_due_date


def _resolve_proposed_list_id(user_id, task, target_list_name):
    if not target_list_name:
        return task.list_id
    normalized = str(target_list_name).strip().lower()
    if not normalized:
        return task.list_id
    if normalized in ("inbox", "收集箱"):
        return task.list_id
    lists = TaskList.query.filter_by(user_id=user_id).all()
    for item in lists:
        if _is_inbox_list_name(item.name):
            continue
        if item.name.strip().lower() == normalized:
            return item.id
    return task.list_id


def _normalize_proposed_priority(task, raw_priority):
    if raw_priority in (None, ""):
        return task.priority
    try:
        return normalize_priority(raw_priority)
    except ValueError:
        return task.priority


def _build_fallback_suggestion_reasoning(task, proposed_start_at, proposed_due_date):
    clauses = []
    if task.due_date is not None:
        clauses.append(
            "优先靠近截止时间 {0}".format(
                serialize_datetime(task.due_date) or "-"
            )
        )
    if task.priority:
        clauses.append(
            "任务优先级为 {0}".format(
                coerce_priority_for_display(task.priority)
            )
        )
    clauses.append(
        "安排在 {0} - {1}，更符合当前可用时间窗口".format(
            serialize_datetime(proposed_start_at) or "-",
            serialize_datetime(proposed_due_date) or "-",
        )
    )
    if task.estimated_duration_minutes:
        clauses.append(
            "预计耗时 {0} 分钟，适合集中处理".format(
                task.estimated_duration_minutes
            )
        )
    return "；".join(clauses[:3])


def _build_fallback_deferred_reason(task):
    clauses = []
    if task.due_date is not None:
        clauses.append(
            "当前窗口内没有找到更合适且不冲突的时间块，但仍需关注截止时间 {0}".format(
                serialize_datetime(task.due_date) or "-"
            )
        )
    else:
        clauses.append("当前窗口优先安排了更紧急或约束更强的任务")
    if task.priority:
        clauses.append(
            "该任务优先级为 {0}".format(
                coerce_priority_for_display(task.priority)
            )
        )
    if task.estimated_duration_minutes:
        clauses.append(
            "预计耗时 {0} 分钟，建议放到后续周期再安排".format(
                task.estimated_duration_minutes
            )
        )
    return "；".join(clauses[:3])


def _generate_schedule_suggestions(
    user,
    window_start_at,
    window_end_at,
    suggestion_type="plan_window",
    proposal=None,
):
    config = _require_enabled_config(user.id)
    fixed_tasks = _get_fixed_tasks_for_window(user.id, window_start_at, window_end_at)
    fixed_inbox_tasks = _get_fixed_inbox_tasks_for_window(
        user.id,
        window_start_at,
        window_end_at,
    )
    candidate_tasks = _get_candidate_tasks_for_window(user.id)
    schedulable_tasks = candidate_tasks + fixed_inbox_tasks
    learning_context = _build_learning_summary(user)
    rejected_proposal_context = _get_latest_rejected_proposal_context(user.id)
    rejection_feedback = (
        rejected_proposal_context["rejection_feedback"]
        if rejected_proposal_context is not None
        else None
    )
    week_context = _build_week_context_payload(user.id)
    available_lists = [
        {"id": item.id, "name": item.name}
        for item in TaskList.query.filter_by(user_id=user.id)
        .order_by(TaskList.created_at.asc(), TaskList.id.asc())
        .all()
        if not _is_inbox_list_name(item.name)
    ]
    window_capacity = build_capacity_overview_for_range(
        user.id,
        local_date(window_start_at),
        local_date(window_end_at),
    )
    today_capacity = build_daily_capacity_payload(user.id)

    if not schedulable_tasks:
        return {
            "config": config,
            "fixed_tasks": fixed_tasks,
            "fixed_inbox_tasks": fixed_inbox_tasks,
            "suggestions": [],
            "raw_content": json.dumps(
                {"suggestions": [], "deferred_tasks": []},
                ensure_ascii=True,
            ),
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            "deferred_tasks": [],
            "window_capacity": window_capacity,
            "today_capacity": today_capacity,
        }

    messages = [
        {
            "role": "system",
            "content": (
                "You are a scheduling assistant. Return strict JSON with a "
                "`suggestions` array and a `deferred_tasks` array. "
                "Each suggestion item must include `task_id`, "
                "`proposed_start_at`, `proposed_due_date`, `target_list_name`, "
                "`proposed_priority`, `needs_reminder`, and `reasoning`. "
                "Each deferred task item must include `task_id` and `reasoning`. "
                "Only schedule tasks into the requested time window. "
                "It is allowed to leave some non-urgent or lower-priority tasks "
                "unscheduled for a later cycle when the window is tight. "
                "Use the provided current_system_timezone/current_system_time as the "
                "authoritative timezone context. Return proposed timestamps aligned "
                "with that timezone instead of assuming UTC+8 by default. "
                "Do not modify tasks that already have both start_at and due_date. "
                "If a task already has start_at or due_date, preserve the existing "
                "value and infer only the missing side. "
                "For fixed tasks that are still in Inbox/收集箱, keep the existing time window "
                "but choose a non-Inbox target_list_name. "
                "Never schedule tasks into Inbox/收集箱. "
                "Prefer focused blocks of 60-180 minutes. "
                "Do not assign a task to the entire day unless absolutely necessary. "
                "Respect lunch break and the user's work/study preference windows. "
                "Strictly respect the user's configured week_start_day and the "
                "derived workday/weekend definitions when reasoning about which "
                "days are workdays or rest days. "
                "Write reasoning in concise Chinese. "
                "Each reasoning must cite at least 2 concrete factors chosen from "
                "deadline pressure, task priority, user work/study preference, "
                "historical habit/learning context, and current capacity limits. "
                "Avoid generic filler."
            ),
        },
    ]
    if rejected_proposal_context is not None:
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps(
                    {"previous_rejected_plan": rejected_proposal_context},
                    ensure_ascii=True,
                ),
            }
        )
        messages.append(
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "feedback_on_previous_plan": rejected_proposal_context[
                            "rejection_feedback"
                        ],
                        "instruction": (
                            "The previous plan was rejected. Reuse it as context, "
                            "address the feedback explicitly, and avoid repeating "
                            "the same mistakes."
                        ),
                    },
                    ensure_ascii=True,
                ),
            }
        )
    messages.append(
        {
            "role": "user",
            "content": json.dumps(
                {
                    "window_start_at": serialize_datetime(window_start_at),
                    "window_end_at": serialize_datetime(window_end_at),
                    "current_system_time": serialize_local_datetime(local_now()),
                    "current_system_timezone": get_app_timezone_name(),
                    "existing_fixed_tasks": [
                        _build_task_snapshot(task) for task in fixed_tasks
                    ],
                    "fixed_inbox_tasks_needing_list_assignment": [
                        _build_relocatable_fixed_task_snapshot(task)
                        for task in fixed_inbox_tasks
                    ],
                    "tasks_needing_schedule": [
                        _build_candidate_task_snapshot(task)
                        for task in candidate_tasks
                    ],
                    "weekly_goals": [
                        _build_weekly_goal_snapshot(goal)
                        for goal in _get_weekly_goals_for_window(
                            user.id,
                            window_start_at,
                            window_end_at,
                        )
                    ],
                    "available_lists": available_lists,
                    "available_priorities": ["high", "medium", "low"],
                    "today_capacity": today_capacity,
                    "window_capacity": window_capacity,
                    "week_context": week_context,
                    "user_preference": _build_user_preference_payload(user.id),
                    "learning_context": learning_context,
                    "rejection_feedback": rejection_feedback,
                },
                ensure_ascii=True,
            ),
        }
    )

    llm_result = _call_llm(config, messages, expect_json=True)
    raw_content = llm_result["content"]
    parsed = json.loads(raw_content)
    usage = _extract_token_usage(llm_result)
    suggestions = []
    deferred_reason_by_task_id = {}

    accepted_task_ids = set()
    for item in parsed.get("suggestions", []):
        task_id = item.get("task_id")
        if not isinstance(task_id, int):
            continue

        task = next((candidate for candidate in schedulable_tasks if candidate.id == task_id), None)
        if task is None:
            continue

        try:
            proposed_start_at = _parse_llm_storage_datetime_text(
                item.get("proposed_start_at")
            )
            proposed_due_date = _parse_llm_storage_datetime_text(
                item.get("proposed_due_date")
            )
            final_start_at, final_due_date = _normalize_suggestion_window(
                task,
                proposed_start_at,
                proposed_due_date,
            )
            proposed_list_id = _resolve_proposed_list_id(
                user.id,
                task,
                item.get("target_list_name"),
            )
            proposed_priority = _normalize_proposed_priority(
                task,
                item.get("proposed_priority"),
            )
        except (TypeError, ValueError):
            continue

        suggestion = TaskScheduleSuggestion(
            user_id=user.id,
            proposal_id=proposal.id if proposal else None,
            task_id=task.id,
            suggestion_type=suggestion_type,
            status="pending",
            proposed_start_at=final_start_at,
            proposed_due_date=final_due_date,
            proposed_list_id=proposed_list_id,
            proposed_priority=proposed_priority,
            proposed_notify_enabled=bool(item.get("needs_reminder")),
            reasoning=(
                str(item.get("reasoning") or "").strip()
                or _build_fallback_suggestion_reasoning(
                    task,
                    final_start_at,
                    final_due_date,
                )
            ),
            model_name=config.model_name,
        )
        suggestion.set_raw_response(item)
        db.session.add(suggestion)
        db.session.flush()
        suggestions.append(suggestion.to_dict())
        accepted_task_ids.add(task.id)

    for item in parsed.get("deferred_tasks", []):
        task_id = item.get("task_id")
        if not isinstance(task_id, int):
            continue
        reasoning = str(item.get("reasoning") or "").strip()
        if reasoning:
            deferred_reason_by_task_id[task_id] = reasoning

    deferred_tasks = [
        {
            **_build_candidate_task_snapshot(task),
            "reasoning": (
                deferred_reason_by_task_id.get(task.id)
                or _build_fallback_deferred_reason(task)
            ),
        }
        for task in schedulable_tasks
        if task.id not in accepted_task_ids
    ]

    return {
        "config": config,
        "fixed_tasks": fixed_tasks,
        "fixed_inbox_tasks": fixed_inbox_tasks,
        "suggestions": suggestions,
        "deferred_tasks": deferred_tasks,
        "raw_content": raw_content,
        "usage": usage,
        "window_capacity": window_capacity,
        "today_capacity": today_capacity,
    }


def generate_three_day_schedule(user, push_notify=False):
    now = utc_now()
    planning_horizon_days = _get_planning_horizon_days_for_user(user.id)
    window_end_at = now + timedelta(days=max(0, planning_horizon_days - 1))
    result = _generate_schedule_suggestions(
        user,
        window_start_at=now,
        window_end_at=window_end_at,
        suggestion_type="plan_window",
    )
    db.session.commit()

    notify_result = {
        "sent_count": 0,
        "sent_channels": [],
        "failed_channels": [],
    }
    if push_notify and result["suggestions"]:
        horizon_label = _get_planning_horizon_label(planning_horizon_days)
        message_lines = [
            "The LLM prepared a {0} task plan.".format(horizon_label),
            "Review and accept the suggestions in the app.",
        ]
        for suggestion in result["suggestions"]:
            message_lines.append(
                "- Task #{0}: {1} -> {2}".format(
                    suggestion["task_id"],
                    suggestion["proposed_start_at"],
                    suggestion["proposed_due_date"],
                )
            )
        notify_result = push_message_for_user(
            user,
            title="Three-Day Task Plan Ready",
            message="\n".join(message_lines),
        )

    return {
        "suggestions": result["suggestions"],
        "model_name": result["config"].model_name,
        "notification": notify_result,
    }


def accept_schedule_suggestion(suggestion):
    if suggestion.status != "pending":
        raise ValueError("Suggestion has already been processed")

    if suggestion.task.start_at is None:
        suggestion.task.start_at = suggestion.proposed_start_at
    if suggestion.task.due_date is None:
        suggestion.task.due_date = suggestion.proposed_due_date
    sync_task_schedule_fields(suggestion.task)
    if suggestion.proposed_list_id:
        suggestion.task.list_id = suggestion.proposed_list_id
    if suggestion.proposed_priority:
        suggestion.task.priority = suggestion.proposed_priority
    suggestion.task.notified_at = None
    suggestion.status = "accepted"
    db.session.commit()
    return suggestion


def reject_schedule_suggestion(suggestion):
    if suggestion.status != "pending":
        raise ValueError("Suggestion has already been processed")

    suggestion.status = "rejected"
    db.session.commit()
    return suggestion


def _get_plan_proposal_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def _build_plan_proposal_token(proposal, action):
    serializer = _get_plan_proposal_serializer()
    return serializer.dumps(
        {"proposal_id": proposal.id, "action": action},
        salt=PLAN_PROPOSAL_TOKEN_SALT,
    )


def _verify_plan_proposal_token(token, action):
    serializer = _get_plan_proposal_serializer()
    try:
        payload = serializer.loads(
            token,
            salt=PLAN_PROPOSAL_TOKEN_SALT,
            max_age=current_app.config["PLAN_PROPOSAL_TOKEN_EXPIRES_IN"],
        )
    except (BadSignature, BadTimeSignature):
        return None
    if payload.get("action") != action:
        return None
    proposal_id = payload.get("proposal_id")
    if not isinstance(proposal_id, int):
        return None
    return db.session.get(PlanProposal, proposal_id)


def _format_date_label(value):
    return to_local_datetime(value).strftime("%m-%d")


def _build_proposal_title(window_start_at, window_end_at):
    planning_days = (to_local_datetime(window_end_at).date() - to_local_datetime(window_start_at).date()).days + 1
    return "{0}工作规划（{1} 至 {2}）".format(
        _get_planning_horizon_label(planning_days),
        _format_date_label(window_start_at),
        _format_date_label(window_end_at),
    )


def _build_plan_summary(window_start_at, window_end_at, fixed_tasks, suggestions, deferred_tasks):
    planning_days = (to_local_datetime(window_end_at).date() - to_local_datetime(window_start_at).date()).days + 1
    return (
        "{0}窗口：{1} - {2}；已固定任务 {3} 项；待确认建议 {4} 项；暂缓到后续周期 {5} 项。"
    ).format(
        _get_planning_horizon_label(planning_days),
        _format_date_label(window_start_at),
        _format_date_label(window_end_at),
        len(fixed_tasks),
        len(suggestions),
        len(deferred_tasks),
    )


def _append_capacity_summary(summary, capacity_overview):
    if not capacity_overview or not capacity_overview.get("has_overload"):
        return summary
    overloaded_days = capacity_overview.get("overloaded_days") or []
    if not overloaded_days:
        return summary
    labels = [
        "{0} 超出 {1} 分钟".format(item["date"], item["over_capacity_minutes"])
        for item in overloaded_days[:3]
    ]
    return "{0} 容量风险：{1}。".format(summary, "；".join(labels))


def _build_plan_response_url(proposal, action):
    token = _build_plan_proposal_token(proposal, action)
    return "{0}/api/llm/plan-proposals/respond?{1}".format(
        current_app.config["APP_BASE_URL"].rstrip("/"),
        urlencode({"token": token, "action": action}),
    )


def _build_plan_preview_url(proposal):
    return "{0}/planning/{1}".format(
        current_app.config["APP_BASE_URL"].rstrip("/"),
        proposal.id,
    )


def _build_plan_email_content(proposal, fixed_tasks):
    accept_url = _build_plan_response_url(proposal, "accept")
    reject_url = _build_plan_response_url(proposal, "reject")
    preview_url = _build_plan_preview_url(proposal)
    planning_days = (
        to_local_datetime(proposal.window_end_at).date()
        - to_local_datetime(proposal.window_start_at).date()
    ).days + 1
    horizon_label = _get_planning_horizon_label(planning_days)
    suggestions = sorted(
        proposal.suggestions,
        key=lambda item: (
            item.proposed_start_at or datetime.max,
            item.proposed_due_date or datetime.max,
            item.id,
        ),
    )
    list_name_map = {
        item.id: item.name
        for item in TaskList.query.filter_by(user_id=proposal.user_id).all()
    }

    def build_meta_lines(title, start_at, due_date, list_name, priority, tags):
        metadata = [
            "时间: {0} - {1}".format(
                serialize_datetime(start_at) or "-",
                serialize_datetime(due_date) or "-",
            ),
            "清单: {0}".format(list_name or "-"),
            "优先级: {0}".format(
                coerce_priority_for_display(priority, fallback="-")
            ),
        ]
        if tags:
            metadata.append("标签: {0}".format("、".join(tags)))
        return metadata

    agenda_by_day = {}
    for task in fixed_tasks:
        day_key = _format_date_label(task.start_at)
        agenda_by_day.setdefault(day_key, []).append(
            {
                "title": task.title,
                "start_at": task.start_at,
                "due_date": task.due_date,
                "list_name": getattr(getattr(task, "task_list", None), "name", None),
                "priority": task.priority,
                "tags": task.tags,
                "note": "固定任务",
            }
        )
    for suggestion in suggestions:
        day_key = _format_date_label(suggestion.proposed_start_at)
        agenda_by_day.setdefault(day_key, []).append(
            {
                "title": suggestion.task.title,
                "start_at": suggestion.proposed_start_at,
                "due_date": suggestion.proposed_due_date,
                "list_name": list_name_map.get(
                    suggestion.proposed_list_id or suggestion.task.list_id
                ),
                "priority": suggestion.proposed_priority or suggestion.task.priority,
                "tags": suggestion.task.tags,
                "note": "待确认预案",
            }
        )
    for items in agenda_by_day.values():
        items.sort(key=lambda item: (item["start_at"] or datetime.max, item["due_date"] or datetime.max))

    plain_lines = [
        proposal.title,
        "",
        proposal.summary or "",
        "",
        "{0}安排预览：".format(horizon_label),
    ]
    if agenda_by_day:
        for day_key in sorted(agenda_by_day.keys()):
            plain_lines.append("{0}".format(day_key))
            for item in agenda_by_day[day_key]:
                plain_lines.append(
                    "- {0}".format(item["title"])
                )
                for meta_line in build_meta_lines(
                    item["title"],
                    item["start_at"],
                    item["due_date"],
                    item["list_name"],
                    item["priority"],
                    item["tags"],
                ):
                    plain_lines.append("  {0}".format(meta_line))
                plain_lines.append("  类型: {0}".format(item["note"]))
    else:
        plain_lines.append("- 暂无安排")

    plain_lines.extend([
        "",
        "固定任务：",
    ])
    if fixed_tasks:
        for task in fixed_tasks:
            plain_lines.append(
                "- {0}".format(task.title)
            )
            for meta_line in build_meta_lines(
                task.title,
                task.start_at,
                task.due_date,
                getattr(getattr(task, "task_list", None), "name", None),
                task.priority,
                task.tags,
            ):
                plain_lines.append("  {0}".format(meta_line))
    else:
        plain_lines.append("- 无")

    plain_lines.extend(["", "建议安排："])
    if suggestions:
        for suggestion in suggestions:
            plain_lines.append(
                "- {0}".format(suggestion.task.title)
            )
            for meta_line in build_meta_lines(
                suggestion.task.title,
                suggestion.proposed_start_at,
                suggestion.proposed_due_date,
                list_name_map.get(suggestion.proposed_list_id or suggestion.task.list_id),
                suggestion.proposed_priority or suggestion.task.priority,
                suggestion.task.tags,
            ):
                plain_lines.append("  {0}".format(meta_line))
    else:
        plain_lines.append("- 本窗口没有需要 LLM 补排期的任务")

    plain_lines.extend(
        [
            "",
            "预览预案：{0}".format(preview_url),
            "接受预案：{0}".format(accept_url),
            "拒绝预案：{0}".format(reject_url),
        ]
    )

    fixed_items_html = "".join(
        [
            "<li style='margin-bottom:10px;'><strong>{0}</strong><br /><span style='color:#44506a;'>时间：{1} - {2}</span><br /><span style='color:#44506a;'>清单：{3} | 优先级：{4}</span></li>".format(
                escape(task.title),
                escape(serialize_datetime(task.start_at) or "-"),
                escape(serialize_datetime(task.due_date) or "-"),
                escape(getattr(getattr(task, "task_list", None), "name", None) or "-"),
                escape(coerce_priority_for_display(task.priority, fallback="-")),
            )
            for task in fixed_tasks
        ]
    ) or "<li>无</li>"

    suggestion_items_html = "".join(
        [
            "<li style='margin-bottom:12px;'><strong>{0}</strong><br /><span style='color:#44506a;'>时间：{1} - {2}</span><br /><span style='color:#44506a;'>清单：{3} | 优先级：{4}</span></li>".format(
                escape(suggestion.task.title),
                escape(serialize_datetime(suggestion.proposed_start_at) or "-"),
                escape(serialize_datetime(suggestion.proposed_due_date) or "-"),
                escape(list_name_map.get(suggestion.proposed_list_id or suggestion.task.list_id) or "-"),
                escape(
                    coerce_priority_for_display(
                        suggestion.proposed_priority or suggestion.task.priority,
                        fallback="-",
                    )
                ),
            )
            for suggestion in suggestions
        ]
    ) or "<li>本窗口没有需要 LLM 补排期的任务</li>"

    agenda_sections_html = "".join(
        [
            "<section style='margin:0 0 20px;'><h3 style='margin:0 0 10px;font-size:15px;color:#102047;'>{0}</h3><ul style='margin:0 0 0 18px;padding:0;color:#44506a;line-height:1.7;'>{1}</ul></section>".format(
                escape(day_key),
                "".join(
                    [
                        "<li style='margin-bottom:10px;'><strong>{0}</strong><br /><span style='color:#44506a;'>{1} - {2}</span><br /><span style='color:#44506a;'>清单：{3} | 优先级：{4} | {5}</span></li>".format(
                            escape(item["title"]),
                            escape(serialize_datetime(item["start_at"]) or "-"),
                            escape(serialize_datetime(item["due_date"]) or "-"),
                            escape(item["list_name"] or "-"),
                            escape(
                                coerce_priority_for_display(
                                    item["priority"],
                                    fallback="-",
                                )
                            ),
                            escape(item["note"]),
                        )
                        for item in agenda_by_day[day_key]
                    ]
                ),
            )
            for day_key in sorted(agenda_by_day.keys())
        ]
    ) or "<p style='margin:0 0 20px;color:#44506a;'>暂无安排</p>"

    html_text = """
<!doctype html>
<html lang="zh-CN">
  <body style="margin:0;padding:24px;background:#f4f7fb;font-family:'PingFang SC','Helvetica Neue','Microsoft YaHei',sans-serif;color:#102047;">
    <div style="max-width:720px;margin:0 auto;background:#ffffff;border:1px solid #d8dee9;">
      <div style="padding:22px 24px;background:linear-gradient(135deg,#1740a3 0%,#2679db 100%);color:#ffffff;">
        <div style="font-size:13px;letter-spacing:0.08em;text-transform:uppercase;opacity:0.84;">TimeAssistant</div>
        <h1 style="margin:10px 0 0;font-size:24px;line-height:1.3;">{title}</h1>
      </div>
      <div style="padding:24px;">
        <p style="margin:0 0 18px;font-size:14px;line-height:1.8;color:#44506a;">{summary}</p>
        <h2 style="font-size:16px;color:#102047;margin:0 0 12px;">{horizon_label}安排预览</h2>
        {agenda_sections}
        <h2 style="font-size:16px;color:#102047;margin:0 0 12px;">固定任务</h2>
        <ul style="margin:0 0 20px 18px;padding:0;color:#44506a;line-height:1.7;">{fixed_items}</ul>
        <h2 style="font-size:16px;color:#102047;margin:0 0 12px;">建议安排</h2>
        <ul style="margin:0 0 24px 18px;padding:0;color:#44506a;line-height:1.7;">{suggestion_items}</ul>
        <div style="display:flex;gap:12px;flex-wrap:wrap;">
          <a href="{preview_url}" style="display:inline-block;padding:12px 18px;background:#1740a3;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;">预览预案</a>
          <a href="{accept_url}" style="display:inline-block;padding:12px 18px;background:#1f7a45;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;">接受预案</a>
          <a href="{reject_url}" style="display:inline-block;padding:12px 18px;background:#b42318;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;">拒绝预案</a>
        </div>
      </div>
    </div>
  </body>
</html>
    """.format(
        title=escape(proposal.title),
        summary=escape(proposal.summary or ""),
        horizon_label=escape(horizon_label),
        agenda_sections=agenda_sections_html,
        fixed_items=fixed_items_html,
        suggestion_items=suggestion_items_html,
        preview_url=escape(preview_url),
        accept_url=escape(accept_url),
        reject_url=escape(reject_url),
    )

    return "\n".join(plain_lines).strip(), html_text


def _deliver_plan_proposal(proposal, fixed_tasks):
    plain_text, html_text = _build_plan_email_content(proposal, fixed_tasks)
    result = {
        "email_sent": False,
        "email_error": None,
        "notification": {
            "sent_count": 0,
            "sent_channels": [],
            "failed_channels": [],
        },
    }
    try:
        send_email_message_to_user(
            proposal.user,
            proposal.title,
            plain_text,
            html_text,
        )
        result["email_sent"] = True
    except ValueError as exc:
        result["email_error"] = str(exc)

    push_providers = [
        provider
        for provider in get_enabled_notification_providers_for_user(proposal.user_id)
        if provider != "email"
    ]
    if push_providers:
        result["notification"] = push_message_for_user(
            proposal.user,
            title=proposal.title,
            message=(
                "{0}\n请在邮件中查看详细预案并点击接受或拒绝。".format(
                    proposal.summary or proposal.title
                )
            ),
            providers=push_providers,
        )

    proposal.delivered_at = utc_now()
    db.session.commit()
    return result


def _build_window_bounds(start_date, end_date):
    tzinfo = get_app_timezone()
    local_start = datetime.combine(start_date, time.min).replace(tzinfo=tzinfo)
    local_end = datetime.combine(end_date, time.max).replace(tzinfo=tzinfo)
    return to_utc_naive(local_start), to_utc_naive(local_end)


def _resolve_next_plan_window(user):
    today = local_date(utc_now())
    start_date = today + timedelta(days=1)
    planning_horizon_days = _get_planning_horizon_days_for_user(user.id)
    latest_proposal = (
        PlanProposal.query.filter_by(
            user_id=user.id,
            delivery_kind="scheduled",
        )
        .filter(PlanProposal.status != "failed")
        .order_by(PlanProposal.window_end_at.desc(), PlanProposal.id.desc())
        .first()
    )
    if latest_proposal is not None:
        latest_end_date = to_local_datetime(latest_proposal.window_end_at).date()
        if latest_end_date >= start_date:
            return None, None
    end_date = start_date + timedelta(days=planning_horizon_days - 1)
    return _build_window_bounds(start_date, end_date)


def create_three_day_plan_proposal(
    user,
    window_start_at,
    window_end_at,
    delivery_kind="manual",
):
    existing = (
        PlanProposal.query.filter_by(
            user_id=user.id,
            proposal_type="plan_window_batch",
            delivery_kind=delivery_kind,
        )
        .filter(PlanProposal.window_start_at == window_start_at)
        .filter(PlanProposal.window_end_at == window_end_at)
        .order_by(PlanProposal.created_at.desc(), PlanProposal.id.desc())
        .first()
    )
    if (
        existing is not None
        and existing.status != "rejected"
        and not _plan_generation_context_changed(user.id, existing)
    ):
        return existing.to_dict(include_suggestions=True)

    generation_state = get_plan_proposal_generation_state(user)
    if delivery_kind == "manual" and not generation_state["can_generate"]:
        raise ValueError(generation_state["reason"])

    config = _require_enabled_config(user.id)
    proposal = PlanProposal(
        user_id=user.id,
        proposal_type="plan_window_batch",
        status="pending",
        delivery_kind=delivery_kind,
        window_start_at=window_start_at,
        window_end_at=window_end_at,
        title=_build_proposal_title(window_start_at, window_end_at),
        model_name=config.model_name,
    )
    db.session.add(proposal)
    db.session.flush()

    try:
        result = _generate_schedule_suggestions(
            user,
            window_start_at=window_start_at,
            window_end_at=window_end_at,
            suggestion_type="plan_window",
            proposal=proposal,
        )
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "plan proposal generation failed user_id=%s window_start_at=%s window_end_at=%s",
            user.id,
            serialize_datetime(window_start_at),
            serialize_datetime(window_end_at),
            extra={"request_id": "-"},
        )
        raise
    capacity_overview = build_capacity_overview_for_range(
        user.id,
        local_date(window_start_at),
        local_date(window_end_at),
        suggestion_task_minutes=build_suggestion_task_minutes(proposal.suggestions),
    )
    proposal.summary = _append_capacity_summary(
        _build_plan_summary(
            window_start_at,
            window_end_at,
            result["fixed_tasks"],
            result["suggestions"],
            result["deferred_tasks"],
        ),
        capacity_overview,
    )
    proposal.prompt_tokens = result["usage"]["prompt_tokens"]
    proposal.completion_tokens = result["usage"]["completion_tokens"]
    proposal.total_tokens = result["usage"]["total_tokens"]
    proposal.set_raw_response(
        {
            "fixed_task_ids": [task.id for task in result["fixed_tasks"]],
            "suggestion_count": len(result["suggestions"]),
            "deferred_task_ids": [task["id"] for task in result["deferred_tasks"]],
            "deferred_task_count": len(result["deferred_tasks"]),
            "deferred_tasks": result["deferred_tasks"],
            "llm_raw_content": result["raw_content"],
            "generation_reason": generation_state["reason"],
            "has_new_inbox_tasks": generation_state["has_new_inbox_tasks"],
            "has_preference_changes": generation_state["has_preference_changes"],
            "rejection_feedback_used": _get_latest_rejected_proposal_feedback(user.id),
            "today_capacity": result["today_capacity"],
            "window_capacity": result["window_capacity"],
            "capacity_overview": capacity_overview,
            "planning_context": _build_plan_generation_context(user.id),
            "weekly_goals": [
                _build_weekly_goal_snapshot(goal)
                for goal in _get_weekly_goals_for_window(
                    user.id,
                    window_start_at,
                    window_end_at,
                )
            ],
        }
    )
    db.session.commit()

    delivery_result = {"email_sent": False, "email_error": None, "notification": {
        "sent_count": 0, "sent_channels": [], "failed_channels": []
    }}
    if delivery_kind == "scheduled" and (result["fixed_tasks"] or result["suggestions"]):
        delivery_result = _deliver_plan_proposal(proposal, result["fixed_tasks"])

    payload = proposal.to_dict(include_suggestions=True)
    payload["delivery"] = delivery_result
    return payload


def send_scheduled_plan_proposals():
    results = []
    for config in LLMConfig.query.filter_by(enabled=True).all():
        if not config.user:
            continue
        try:
            window_start_at, window_end_at = _resolve_next_plan_window(config.user)
            if window_start_at is None or window_end_at is None:
                continue
            payload = create_three_day_plan_proposal(
                config.user,
                window_start_at=window_start_at,
                window_end_at=window_end_at,
                delivery_kind="scheduled",
            )
            results.append(
                {
                    "user_id": config.user_id,
                    "proposal_id": payload["id"],
                    "status": payload["status"],
                    "window_start_at": payload["window_start_at"],
                    "window_end_at": payload["window_end_at"],
                }
            )
        except (ValueError, HTTPError, URLError):
            current_app.logger.exception(
                "scheduled plan proposal failed user_id=%s",
                config.user_id,
                extra={"request_id": "-"},
            )
    return {"processed": results}


def send_scheduled_weekly_summaries():
    today = local_date(utc_now())
    results = []
    for config in LLMConfig.query.filter_by(enabled=True).all():
        if not config.user:
            continue
        week_start_day = get_user_week_start_day(config.user_id)
        if get_week_end_date(today, week_start_day) != today:
            continue
        start_at, end_at = _resolve_current_week_window_for_user(config.user_id)
        try:
            payload = generate_weekly_summary(
                config.user,
                start_at=start_at,
                end_at=end_at,
                push_notify=True,
                send_email=True,
            )
            results.append(
                {
                    "user_id": config.user_id,
                    "start_at": payload["start_at"],
                    "end_at": payload["end_at"],
                    "already_exists": payload.get("already_exists", False),
                    "email_sent": payload.get("email_sent", False),
                }
            )
        except (ValueError, HTTPError, URLError):
            current_app.logger.exception(
                "scheduled weekly summary failed user_id=%s",
                config.user_id,
                extra={"request_id": "-"},
            )
    processed_start_at = results[0]["start_at"] if results else None
    processed_end_at = results[0]["end_at"] if results else None
    return {
        "start_at": processed_start_at,
        "end_at": processed_end_at,
        "processed": results,
    }


def respond_to_plan_proposal(token, action):
    proposal = _verify_plan_proposal_token(token, action)
    if proposal is None:
        raise ValueError("Invalid or expired proposal token")
    if proposal.status != "pending":
        raise ValueError("Proposal has already been processed")

    pending_suggestions = [item for item in proposal.suggestions if item.status == "pending"]
    if action == "accept":
        for suggestion in pending_suggestions:
            if suggestion.task.start_at is None:
                suggestion.task.start_at = suggestion.proposed_start_at
            if suggestion.task.due_date is None:
                suggestion.task.due_date = suggestion.proposed_due_date
            sync_task_schedule_fields(suggestion.task)
            if suggestion.proposed_list_id:
                suggestion.task.list_id = suggestion.proposed_list_id
            if suggestion.proposed_priority:
                suggestion.task.priority = suggestion.proposed_priority
            if suggestion.proposed_notify_enabled:
                suggestion.task.notify_enabled = True
            suggestion.task.notified_at = None
            suggestion.status = "accepted"
        proposal.status = "accepted"
    elif action == "reject":
        for suggestion in pending_suggestions:
            suggestion.status = "rejected"
        proposal.status = "rejected"
    else:
        raise ValueError("Unsupported action")

    proposal.responded_at = utc_now()
    db.session.commit()
    return proposal


def respond_to_plan_proposal_by_id(proposal, action, feedback=None):
    if proposal.status != "pending":
        raise ValueError("Proposal has already been processed")
    pending_suggestions = [
        item for item in proposal.suggestions if item.status == "pending"
    ]
    if action == "accept":
        for suggestion in pending_suggestions:
            if suggestion.task.start_at is None:
                suggestion.task.start_at = suggestion.proposed_start_at
            if suggestion.task.due_date is None:
                suggestion.task.due_date = suggestion.proposed_due_date
            sync_task_schedule_fields(suggestion.task)
            if suggestion.proposed_list_id:
                suggestion.task.list_id = suggestion.proposed_list_id
            if suggestion.proposed_priority:
                suggestion.task.priority = suggestion.proposed_priority
            if suggestion.proposed_notify_enabled:
                suggestion.task.notify_enabled = True
            suggestion.task.notified_at = None
            suggestion.status = "accepted"
        proposal.status = "accepted"
    elif action == "reject":
        for suggestion in pending_suggestions:
            suggestion.status = "rejected"
        raw_response = proposal.parsed_raw_response
        if isinstance(feedback, str) and feedback.strip():
            raw_response["rejection_feedback"] = feedback.strip()
            proposal.set_raw_response(raw_response)
        proposal.status = "rejected"
    else:
        raise ValueError("Unsupported action")
    proposal.responded_at = utc_now()
    db.session.commit()
    return proposal


def render_plan_proposal_response_html(proposal):
    summary = proposal.summary or proposal.title
    status_text = "预案已接受" if proposal.status == "accepted" else "预案已拒绝"
    return """
<!doctype html>
<html lang="zh-CN">
  <body style="margin:0;padding:24px;background:#f4f7fb;font-family:'PingFang SC','Helvetica Neue','Microsoft YaHei',sans-serif;color:#102047;">
    <div style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #d8dee9;padding:32px;">
      <div style="font-size:13px;letter-spacing:0.08em;text-transform:uppercase;color:#5b6780;">TimeAssistant</div>
      <h1 style="margin:10px 0 12px;font-size:28px;">{0}</h1>
      <p style="margin:0;font-size:14px;line-height:1.8;color:#44506a;">{1}</p>
    </div>
  </body>
</html>
    """.format(
        escape(status_text),
        escape(summary),
    )
    planning_days = (
        to_local_datetime(proposal.window_end_at).date()
        - to_local_datetime(proposal.window_start_at).date()
    ).days + 1
    horizon_label = _get_planning_horizon_label(planning_days)
