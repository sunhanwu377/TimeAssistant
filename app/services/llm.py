import ipaddress
import json
import socket
from datetime import datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.extensions import db
from app.models import LLMConfig, Task, TaskScheduleSuggestion
from app.services.notifications import push_message_for_user
from app.services.tasks import build_priority_ordering


SUPPORTED_LLM_PROVIDERS = ("openai_compatible",)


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
    """Return the current user's active LLM configuration."""
    return LLMConfig.query.filter_by(user_id=user_id).first()


def _build_task_snapshot(task):
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "start_at": task.start_at.isoformat() + "Z" if task.start_at else None,
        "due_date": task.due_date.isoformat() + "Z" if task.due_date else None,
        "tags": task.tags,
        "list_id": task.list_id,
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

    response_body = urlopen(request, timeout=30).read().decode("utf-8")
    parsed = json.loads(response_body)
    return parsed["choices"][0]["message"]["content"]


def _call_llm(config, messages, expect_json=False):
    if config.provider != "openai_compatible":
        raise ValueError("Unsupported LLM provider")

    response_format = {"type": "json_object"} if expect_json else None
    return _call_openai_compatible(
        config,
        messages,
        response_format=response_format,
    )


def _require_enabled_config(user_id):
    config = get_llm_config_for_user(user_id)
    if config is None or not config.enabled:
        raise ValueError("LLM config is not enabled")
    return config


def generate_weekly_summary(
    user, start_at=None, end_at=None, push_notify=False
):
    """Generate a weekly summary from recent task activity."""
    config = _require_enabled_config(user.id)
    end_at = end_at or datetime.utcnow()
    start_at = start_at or (end_at - timedelta(days=7))

    tasks = (
        Task.query.filter_by(user_id=user.id)
        .filter(Task.created_at >= start_at)
        .filter(Task.created_at <= end_at)
        .order_by(Task.created_at.asc())
        .all()
    )

    task_snapshots = [_build_task_snapshot(task) for task in tasks]
    messages = [
        {
            "role": "system",
            "content": (
                "You are a productivity assistant. Summarize the user's week "
                "in concise Chinese. Mention completed work, unfinished work, "
                "and practical next-step advice."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "start_at": start_at.isoformat() + "Z",
                    "end_at": end_at.isoformat() + "Z",
                    "tasks": task_snapshots,
                },
                ensure_ascii=True,
            ),
        },
    ]

    summary = _call_llm(config, messages, expect_json=False).strip()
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

    return {
        "summary": summary,
        "task_count": len(task_snapshots),
        "model_name": config.model_name,
        "start_at": start_at.isoformat() + "Z",
        "end_at": end_at.isoformat() + "Z",
        "notification": notify_result,
    }


def generate_three_day_schedule(user, push_notify=False):
    """Ask the LLM to propose schedule slots for unscheduled tasks."""
    config = _require_enabled_config(user.id)
    now = datetime.utcnow()
    three_day_end = now + timedelta(days=3)

    timed_tasks = (
        Task.query.filter(Task.user_id == user.id, Task.status != "completed")
        .filter((Task.start_at.isnot(None)) | (Task.due_date.isnot(None)))
        .order_by(Task.start_at.asc(), Task.due_date.asc(), Task.id.asc())
        .all()
    )
    candidate_tasks = (
        Task.query.filter(Task.user_id == user.id, Task.status != "completed")
        .filter(Task.start_at.is_(None))
        .order_by(
            build_priority_ordering(Task.priority).desc(),
            Task.created_at.asc(),
        )
        .all()
    )

    if not candidate_tasks:
        return {
            "suggestions": [],
            "model_name": config.model_name,
            "notification": {
                "sent_count": 0,
                "sent_channels": [],
                "failed_channels": [],
            },
        }

    messages = [
        {
            "role": "system",
            "content": (
                "You are a scheduling assistant. Return strict JSON with a "
                "`suggestions` array. Each item must include `task_id`, "
                "`proposed_start_at`, `proposed_due_date`, and `reasoning`. "
                "Schedule only within the next three days and keep times "
                "realistic."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "now": now.isoformat() + "Z",
                    "three_day_end": three_day_end.isoformat() + "Z",
                    "existing_timed_tasks": [
                        _build_task_snapshot(task) for task in timed_tasks
                    ],
                    "unscheduled_tasks": [
                        _build_task_snapshot(task)
                        for task in candidate_tasks
                    ],
                },
                ensure_ascii=True,
            ),
        },
    ]

    raw_content = _call_llm(config, messages, expect_json=True)
    parsed = json.loads(raw_content)
    suggestions = []

    for item in parsed.get("suggestions", []):
        task_id = item.get("task_id")
        if not isinstance(task_id, int):
            continue

        task = next(
            (
                candidate for candidate in candidate_tasks
                if candidate.id == task_id
            ),
            None,
        )
        if task is None:
            continue

        proposed_start_at = datetime.fromisoformat(
            item["proposed_start_at"].replace("Z", "")
        )
        proposed_due_date = datetime.fromisoformat(
            item["proposed_due_date"].replace("Z", "")
        )

        suggestion = TaskScheduleSuggestion(
            user_id=user.id,
            task_id=task.id,
            suggestion_type="three_day_plan",
            status="pending",
            proposed_start_at=proposed_start_at,
            proposed_due_date=proposed_due_date,
            reasoning=item.get("reasoning"),
            model_name=config.model_name,
        )
        suggestion.set_raw_response(item)
        db.session.add(suggestion)
        db.session.flush()
        suggestions.append(suggestion.to_dict())

    db.session.commit()

    notify_result = {
        "sent_count": 0,
        "sent_channels": [],
        "failed_channels": [],
    }
    if push_notify and suggestions:
        message_lines = [
            "The LLM prepared a 3-day task plan.",
            "Review and accept the suggestions in the app.",
        ]
        for suggestion in suggestions:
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
        "suggestions": suggestions,
        "model_name": config.model_name,
        "notification": notify_result,
    }


def accept_schedule_suggestion(suggestion):
    """Apply one pending schedule suggestion to the underlying task."""
    if suggestion.status != "pending":
        raise ValueError("Suggestion has already been processed")

    suggestion.task.start_at = suggestion.proposed_start_at
    suggestion.task.due_date = suggestion.proposed_due_date
    suggestion.task.notified_at = None
    suggestion.status = "accepted"
    db.session.commit()
    return suggestion


def reject_schedule_suggestion(suggestion):
    """Reject one pending suggestion without changing the underlying task."""
    if suggestion.status != "pending":
        raise ValueError("Suggestion has already been processed")

    suggestion.status = "rejected"
    db.session.commit()
    return suggestion
