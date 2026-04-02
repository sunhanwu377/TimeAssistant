from datetime import timedelta


DEFAULT_ESTIMATED_DURATION_MINUTES = 30


def resolve_schedule_triplet(
    start_at=None,
    due_date=None,
    estimated_duration_minutes=None,
):
    """Keep task schedule fields internally consistent when any two are present."""
    duration = _normalize_duration_value(estimated_duration_minutes)

    if start_at is not None and due_date is not None:
        if due_date < start_at:
            raise ValueError("due_date must be later than or equal to start_at")
        if due_date > start_at:
            duration = _minutes_between(start_at, due_date)
        elif duration is None:
            duration = DEFAULT_ESTIMATED_DURATION_MINUTES
        return start_at, due_date, duration

    if duration is None:
        duration = DEFAULT_ESTIMATED_DURATION_MINUTES

    if start_at is not None and due_date is None:
        due_date = start_at + timedelta(minutes=duration)
    elif due_date is not None and start_at is None:
        start_at = due_date - timedelta(minutes=duration)

    return start_at, due_date, duration


def sync_task_schedule_fields(task, allow_repair=False):
    """Apply the resolved schedule back to a task-like object."""
    original_start = getattr(task, "start_at", None)
    original_due = getattr(task, "due_date", None)
    if (
        allow_repair
        and original_start is not None
        and original_due is not None
        and original_due < original_start
    ):
        start_at_inferred = getattr(task, "start_at_inferred", False)
        due_date_inferred = getattr(task, "due_date_inferred", False)
        if due_date_inferred and not start_at_inferred:
            original_due = None
        elif start_at_inferred and not due_date_inferred:
            original_start = None
        else:
            original_due = original_start

    start_at, due_date, estimated_duration_minutes = resolve_schedule_triplet(
        start_at=original_start,
        due_date=original_due,
        estimated_duration_minutes=getattr(task, "estimated_duration_minutes", None),
    )
    changed = False
    start_at_inferred = getattr(task, "start_at_inferred", False)
    due_date_inferred = getattr(task, "due_date_inferred", False)
    if original_start is None and start_at is not None and original_due is not None:
        start_at_inferred = True
        due_date_inferred = False
    elif original_due is None and due_date is not None and original_start is not None:
        due_date_inferred = True
        start_at_inferred = False
    elif start_at is None:
        start_at_inferred = False
    elif due_date is None:
        due_date_inferred = False
    if getattr(task, "start_at", None) != start_at:
        task.start_at = start_at
        changed = True
    if getattr(task, "due_date", None) != due_date:
        task.due_date = due_date
        changed = True
    if getattr(task, "estimated_duration_minutes", None) != estimated_duration_minutes:
        task.estimated_duration_minutes = estimated_duration_minutes
        changed = True
    if getattr(task, "start_at_inferred", False) != start_at_inferred:
        task.start_at_inferred = start_at_inferred
        changed = True
    if getattr(task, "due_date_inferred", False) != due_date_inferred:
        task.due_date_inferred = due_date_inferred
        changed = True
    return changed


def _normalize_duration_value(value):
    if value in (None, ""):
        return None
    duration = int(value)
    return duration if duration > 0 else DEFAULT_ESTIMATED_DURATION_MINUTES


def _minutes_between(start_at, due_date):
    seconds = max(0, int((due_date - start_at).total_seconds()))
    minutes, remainder = divmod(seconds, 60)
    return max(1, minutes + (1 if remainder else 0))
