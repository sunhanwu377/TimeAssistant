from datetime import timedelta

from app.common.time import local_date, parse_iso_datetime, to_local_datetime, utc_now
from app.models import Task, UserPreference
from app.services.tasks.schedule_fields import resolve_schedule_triplet


DEFAULT_CAPACITY_PREFERENCE = {
    "weekday_work_morning_start": "09:00",
    "weekday_work_morning_end": "12:00",
    "weekday_work_afternoon_start": "14:00",
    "weekday_work_afternoon_end": "18:00",
    "weekday_study_start": "19:00",
    "weekday_study_end": "21:00",
    "weekend_leisure_start": "14:00",
    "weekend_leisure_end": "22:00",
}


def _parse_clock_text(value):
    hour_text, minute_text = str(value or "00:00").split(":", 1)
    return (int(hour_text) * 60) + int(minute_text)


def _serialize_date(value):
    return value.isoformat() if value is not None else None


def _merge_capacity_preference(user_id):
    merged = dict(DEFAULT_CAPACITY_PREFERENCE)
    preference = UserPreference.query.filter_by(user_id=user_id).first()
    if preference is None:
        return merged

    merged.update(preference.preference or {})
    if "weekday_work_start" in merged and "weekday_work_morning_start" not in merged:
        merged["weekday_work_morning_start"] = merged.get("weekday_work_start")
    if "weekday_work_end" in merged and "weekday_work_morning_end" not in merged:
        merged["weekday_work_morning_end"] = merged.get("weekday_work_end")
    return merged


def _build_capacity_windows(target_date, preference):
    if target_date.weekday() < 5:
        windows = [
            {
                "label": "其他时段",
                "kind": "other",
                "start": "00:00",
                "end": preference["weekday_work_morning_start"],
                "counts_towards_capacity": False,
            },
            {
                "label": "核心工作",
                "kind": "core_work",
                "start": preference["weekday_work_morning_start"],
                "end": preference["weekday_work_morning_end"],
                "counts_towards_capacity": True,
            },
            {
                "label": "休息",
                "kind": "rest",
                "start": preference["weekday_work_morning_end"],
                "end": preference["weekday_work_afternoon_start"],
                "counts_towards_capacity": False,
            },
            {
                "label": "核心工作",
                "kind": "core_work",
                "start": preference["weekday_work_afternoon_start"],
                "end": preference["weekday_work_afternoon_end"],
                "counts_towards_capacity": True,
            },
            {
                "label": "休息",
                "kind": "rest",
                "start": preference["weekday_work_afternoon_end"],
                "end": preference["weekday_study_start"],
                "counts_towards_capacity": False,
            },
            {
                "label": "学习时段",
                "kind": "study",
                "start": preference["weekday_study_start"],
                "end": preference["weekday_study_end"],
                "counts_towards_capacity": True,
            },
            {
                "label": "其他时段",
                "kind": "other",
                "start": preference["weekday_study_end"],
                "end": "24:00",
                "counts_towards_capacity": False,
            },
        ]
    else:
        windows = [
            {
                "label": "其他时段",
                "kind": "other",
                "start": "00:00",
                "end": preference["weekend_leisure_start"],
                "counts_towards_capacity": False,
            },
            {
                "label": "休息时段",
                "kind": "leisure",
                "start": preference["weekend_leisure_start"],
                "end": preference["weekend_leisure_end"],
                "counts_towards_capacity": True,
            },
            {
                "label": "其他时段",
                "kind": "other",
                "start": preference["weekend_leisure_end"],
                "end": "24:00",
                "counts_towards_capacity": False,
            }
        ]

    payload = []
    for item in windows:
        start_minutes = _parse_clock_text(item["start"])
        end_minutes = _parse_clock_text(item["end"])
        payload.append(
            {
                "label": item["label"],
                "kind": item["kind"],
                "start": item["start"],
                "end": item["end"],
                "counts_towards_capacity": bool(item.get("counts_towards_capacity", True)),
                "duration_minutes": max(0, end_minutes - start_minutes),
            }
        )
    return [item for item in payload if item["duration_minutes"] > 0]


def _build_task_interval_minutes(task, target_date):
    start_value = task.get("start_at") if isinstance(task, dict) else getattr(task, "start_at", None)
    due_value = task.get("due_date") if isinstance(task, dict) else getattr(task, "due_date", None)
    duration_value = (
        task.get("estimated_duration_minutes")
        if isinstance(task, dict)
        else getattr(task, "estimated_duration_minutes", None)
    )
    start_at, due_date, estimated_minutes = resolve_schedule_triplet(
        start_at=start_value,
        due_date=due_value,
        estimated_duration_minutes=duration_value,
    )
    local_start = to_local_datetime(start_at) if start_at is not None else None
    local_due = to_local_datetime(due_date) if due_date is not None else None

    if local_start is not None and local_due is not None:
        if target_date < local_start.date() or target_date > local_due.date():
            return None
        start_minutes = (local_start.hour * 60) + local_start.minute
        end_minutes = (local_due.hour * 60) + local_due.minute
        if local_start.date() < target_date:
            start_minutes = 0
        if local_due.date() > target_date:
            end_minutes = 24 * 60
        if end_minutes <= start_minutes:
            end_minutes = start_minutes + estimated_minutes
        day_minutes = max(0, min(24 * 60, end_minutes) - max(0, start_minutes))
        return {
            "start_minutes": max(0, start_minutes),
            "end_minutes": min(24 * 60, end_minutes),
            "estimated_minutes": max(1, day_minutes) if day_minutes else estimated_minutes,
        }

    if local_start is not None and local_start.date() == target_date:
        start_minutes = (local_start.hour * 60) + local_start.minute
        end_minutes = min(24 * 60, start_minutes + estimated_minutes)
        return {
            "start_minutes": start_minutes,
            "end_minutes": end_minutes,
            "estimated_minutes": max(1, end_minutes - start_minutes),
        }

    if local_due is not None and local_due.date() == target_date:
        end_minutes = (local_due.hour * 60) + local_due.minute
        start_minutes = max(0, end_minutes - estimated_minutes)
        return {
            "start_minutes": start_minutes,
            "end_minutes": end_minutes,
            "estimated_minutes": max(1, end_minutes - start_minutes),
        }

    return None


def _allocate_minutes_to_windows(task_entries, windows, target_date):
    allocations = [0 for _ in windows]
    for task in task_entries:
        interval = _build_task_interval_minutes(task, target_date)
        if interval is None:
            continue
        total_overlap = 0
        overlaps = []
        for window in windows:
            window_start = _parse_clock_text(window["start"])
            window_end = _parse_clock_text(window["end"])
            overlap = max(
                0,
                min(interval["end_minutes"], window_end) - max(interval["start_minutes"], window_start),
            )
            overlaps.append(overlap)
            total_overlap += overlap

        estimated_minutes = interval["estimated_minutes"]
        if total_overlap <= 0:
            continue

        allocated = 0
        for index, overlap in enumerate(overlaps):
            if overlap <= 0:
                continue
            minutes = int(round(float(estimated_minutes) * float(overlap) / float(total_overlap)))
            allocations[index] += minutes
            allocated += minutes

        diff = estimated_minutes - allocated
        if diff != 0:
            best_index = max(range(len(overlaps)), key=lambda item: overlaps[item]) if overlaps else None
            if best_index is not None and overlaps[best_index] > 0:
                allocations[best_index] += diff
    return allocations


def _merge_ranges(ranges):
    if not ranges:
        return []
    ordered = sorted(ranges, key=lambda item: (item[0], item[1]))
    merged = [ordered[0]]
    for start_value, end_value in ordered[1:]:
        last_start, last_end = merged[-1]
        if start_value <= last_end:
            merged[-1] = (last_start, max(last_end, end_value))
        else:
            merged.append((start_value, end_value))
    return merged


def _calculate_union_occupancy_by_windows(task_entries, windows, target_date):
    window_ranges = [[] for _ in windows]
    for task in task_entries:
        interval = _build_task_interval_minutes(task, target_date)
        if interval is None:
            continue
        for index, window in enumerate(windows):
            window_start = _parse_clock_text(window["start"])
            window_end = _parse_clock_text(window["end"])
            overlap_start = max(interval["start_minutes"], window_start)
            overlap_end = min(interval["end_minutes"], window_end)
            if overlap_end > overlap_start:
                window_ranges[index].append((overlap_start, overlap_end))

    occupancies = []
    for ranges in window_ranges:
        merged = _merge_ranges(ranges)
        occupancies.append(sum(end_value - start_value for start_value, end_value in merged))
    return occupancies


def _build_display_capacity_windows(base_windows, occupancies):
    payload = []
    for index, window in enumerate(base_windows):
        display_kind = window["kind"] if window["kind"] in ("core_work", "study") else "rest"
        if display_kind == "core_work":
            display_label = "核心工作时间"
        elif display_kind == "study":
            display_label = "学习时间"
        else:
            display_label = "休息时间"
        occupied_minutes = occupancies[index]
        duration_minutes = window["duration_minutes"]
        usage_ratio = 0
        if duration_minutes > 0:
            usage_ratio = round(
                float(occupied_minutes) / float(duration_minutes),
                4,
            )
        payload.append(
            {
                "label": display_label,
                "kind": display_kind,
                "start": window["start"],
                "end": window["end"],
                "duration_minutes": duration_minutes,
                "occupied_minutes": occupied_minutes,
                "remaining_minutes": max(0, duration_minutes - occupied_minutes),
                "usage_ratio": usage_ratio,
                "has_overload": False,
            }
        )
    return payload


def _task_has_interval_on_date(task, target_date):
    interval = _build_task_interval_minutes(task, target_date)
    if interval is None:
        return False
    return interval["end_minutes"] > interval["start_minutes"]


def _get_task_capacity_minutes(task):
    if isinstance(task, dict):
        value = int(task.get("estimated_duration_minutes", 30) or 30)
    else:
        value = int(getattr(task, "estimated_duration_minutes", 30) or 30)
    return value if value > 0 else 30


def _load_scheduled_tasks_for_range(user_id, start_date, end_date, excluded_task_ids=None):
    excluded_task_ids = set(excluded_task_ids or [])
    tasks = (
        Task.query.filter(Task.user_id == user_id, Task.status != "completed")
        .filter((Task.start_at.isnot(None)) | (Task.due_date.isnot(None)))
        .order_by(Task.id.asc())
        .all()
    )
    payload = []
    for task in tasks:
        if task.id in excluded_task_ids:
            continue
        current_date = start_date
        while current_date <= end_date:
            if _task_has_interval_on_date(task, current_date):
                payload.append(task)
                break
            current_date += timedelta(days=1)
    return payload


def _group_tasks_by_capacity_date(tasks, start_date, end_date):
    grouped = {}
    for task in tasks:
        current_date = start_date
        while current_date <= end_date:
            if _task_has_interval_on_date(task, current_date):
                grouped.setdefault(current_date, []).append(task)
            current_date += timedelta(days=1)
    return grouped


def _sum_capacity_minutes(windows, allocations):
    return sum(
        allocations[index]
        for index, item in enumerate(windows)
        if item.get("counts_towards_capacity", True)
    )


def build_daily_capacity_payload(user_id, target_date=None, tasks=None, extra_tasks=None):
    target_date = target_date or local_date(utc_now())
    preference = _merge_capacity_preference(user_id)
    windows = _build_capacity_windows(target_date, preference)
    total_capacity_minutes = sum(
        item["duration_minutes"]
        for item in windows
        if item.get("counts_towards_capacity", True)
    )

    scheduled_tasks = tasks
    if scheduled_tasks is None:
        scheduled_tasks = _load_scheduled_tasks_for_range(user_id, target_date, target_date)

    window_allocations = _allocate_minutes_to_windows(
        scheduled_tasks,
        windows,
        target_date,
    )
    proposed_allocations = _allocate_minutes_to_windows(
        extra_tasks or [],
        windows,
        target_date,
    )
    combined_allocations = [
        window_allocations[index] + proposed_allocations[index]
        for index in range(len(windows))
    ]

    enriched_windows = []
    for index, item in enumerate(windows):
        occupied_window_minutes = max(0, combined_allocations[index])
        remaining_window_minutes = max(
            0,
            item["duration_minutes"] - occupied_window_minutes,
        )
        usage_ratio = 0
        if item["duration_minutes"] > 0:
            usage_ratio = round(
                float(occupied_window_minutes) / float(item["duration_minutes"]),
                4,
            )
        enriched_windows.append(
            {
                **item,
                "occupied_minutes": occupied_window_minutes,
                "remaining_minutes": remaining_window_minutes,
                "usage_ratio": usage_ratio,
                "has_overload": occupied_window_minutes > item["duration_minutes"],
            }
        )
    timeline_occupied_minutes = sum(max(0, item) for item in combined_allocations)
    occupied_minutes = timeline_occupied_minutes
    proposed_minutes = sum(max(0, item) for item in proposed_allocations)
    remaining_minutes = max(0, total_capacity_minutes - occupied_minutes)
    over_capacity_minutes = max(0, occupied_minutes - total_capacity_minutes)
    usage_ratio = 0
    if total_capacity_minutes > 0:
        usage_ratio = round(float(occupied_minutes) / float(total_capacity_minutes), 4)

    return {
        "date": _serialize_date(target_date),
        "time_windows": enriched_windows,
        "total_capacity_minutes": total_capacity_minutes,
        "occupied_minutes": occupied_minutes,
        "remaining_minutes": remaining_minutes,
        "over_capacity_minutes": over_capacity_minutes,
        "has_overload": over_capacity_minutes > 0,
        "scheduled_task_count": len(scheduled_tasks),
        "timeline_occupied_minutes": timeline_occupied_minutes,
        "proposed_minutes": proposed_minutes,
        "usage_ratio": usage_ratio,
    }


def build_daily_capacity_display_payload(user_id, target_date=None, tasks=None):
    target_date = target_date or local_date(utc_now())
    preference = _merge_capacity_preference(user_id)
    windows = _build_capacity_windows(target_date, preference)

    scheduled_tasks = tasks
    if scheduled_tasks is None:
        scheduled_tasks = _load_scheduled_tasks_for_range(
            user_id,
            target_date,
            target_date,
        )

    occupancies = _calculate_union_occupancy_by_windows(
        scheduled_tasks,
        windows,
        target_date,
    )
    display_windows = _build_display_capacity_windows(windows, occupancies)
    occupied_minutes = sum(item["occupied_minutes"] for item in display_windows)
    total_minutes = 24 * 60
    usage_ratio = round(float(occupied_minutes) / float(total_minutes), 4) if total_minutes else 0

    return {
        "date": _serialize_date(target_date),
        "time_windows": display_windows,
        "total_capacity_minutes": total_minutes,
        "occupied_minutes": occupied_minutes,
        "remaining_minutes": max(0, total_minutes - occupied_minutes),
        "over_capacity_minutes": 0,
        "has_overload": False,
        "scheduled_task_count": len(scheduled_tasks),
        "timeline_occupied_minutes": occupied_minutes,
        "proposed_minutes": 0,
        "usage_ratio": usage_ratio,
    }


def build_capacity_overview_for_range(
    user_id,
    start_date,
    end_date,
    suggestion_task_minutes=None,
):
    suggestion_task_minutes = suggestion_task_minutes or []
    excluded_task_ids = {
        item["task_id"]
        for item in suggestion_task_minutes
        if isinstance(item.get("task_id"), int)
    }
    scheduled_tasks = _load_scheduled_tasks_for_range(
        user_id,
        start_date,
        end_date,
        excluded_task_ids=excluded_task_ids,
    )
    tasks_by_date = _group_tasks_by_capacity_date(
        scheduled_tasks,
        start_date,
        end_date,
    )

    suggestion_tasks_by_date = {}
    for item in suggestion_task_minutes:
        suggestion_date = item.get("date")
        if suggestion_date is None:
            continue
        suggestion_tasks_by_date.setdefault(suggestion_date, []).append(item)

    days = []
    overloaded_days = []
    current_date = start_date
    total_capacity_minutes = 0
    total_occupied_minutes = 0
    total_proposed_minutes = 0
    while current_date <= end_date:
        base_tasks = tasks_by_date.get(current_date, [])
        proposed_tasks = suggestion_tasks_by_date.get(current_date, [])
        day_payload = build_daily_capacity_payload(
            user_id,
            target_date=current_date,
            tasks=base_tasks,
            extra_tasks=proposed_tasks,
        )
        day_payload["base_occupied_minutes"] = (
            day_payload["occupied_minutes"] - day_payload["proposed_minutes"]
        )
        days.append(day_payload)
        if day_payload["has_overload"]:
            overloaded_days.append(day_payload)
        total_capacity_minutes += day_payload["total_capacity_minutes"]
        total_occupied_minutes += day_payload["occupied_minutes"]
        total_proposed_minutes += day_payload["proposed_minutes"]
        current_date += timedelta(days=1)

    return {
        "start_date": _serialize_date(start_date),
        "end_date": _serialize_date(end_date),
        "days": days,
        "has_overload": len(overloaded_days) > 0,
        "overloaded_days": overloaded_days,
        "total_capacity_minutes": total_capacity_minutes,
        "total_occupied_minutes": total_occupied_minutes,
        "total_proposed_minutes": total_proposed_minutes,
    }


def parse_capacity_date(value):
    if not value:
        return local_date(utc_now())
    return local_date(parse_iso_datetime(value))


def build_suggestion_task_minutes(suggestions):
    payload = []
    for item in suggestions or []:
        task = getattr(item, "task", None)
        reference = item.proposed_start_at or item.proposed_due_date
        suggestion_date = local_date(reference) if reference is not None else None
        if suggestion_date is None:
            continue
        payload.append(
            {
                "task_id": item.task_id,
                "date": suggestion_date,
                "minutes": _get_task_capacity_minutes(task),
                "start_at": item.proposed_start_at,
                "due_date": item.proposed_due_date,
                "estimated_duration_minutes": _get_task_capacity_minutes(task),
            }
        )
    return payload
