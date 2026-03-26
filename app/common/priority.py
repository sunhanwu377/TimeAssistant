VALID_PRIORITIES = (
    "high",
    "medium",
    "low",
)

LEGACY_PRIORITY_ALIASES = {
    "q1": "high",
    "q2": "high",
    "q3": "medium",
    "q4": "low",
}

PRIORITY_SORT_WEIGHTS = {
    "high": 3,
    "medium": 2,
    "low": 1,
}


def get_priority_error_message():
    return "Priority must be one of: high, medium, low"


def normalize_priority_value(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(get_priority_error_message())

    normalized = value.strip().lower()
    normalized = LEGACY_PRIORITY_ALIASES.get(normalized, normalized)
    if normalized not in VALID_PRIORITIES:
        raise ValueError(get_priority_error_message())
    return normalized


def coerce_priority_for_display(value, fallback="medium"):
    try:
        return normalize_priority_value(value) or fallback
    except ValueError:
        return fallback
