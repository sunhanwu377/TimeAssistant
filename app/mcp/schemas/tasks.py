TOOL_SCHEMAS = {
    "tasks.list": {
        "type": "object",
        "properties": {
            "list_id": {"type": "integer"},
            "list_ids": {
                "type": "array",
                "items": {"type": "integer"},
            },
            "status": {"type": "string"},
            "priority": {"type": "string"},
            "q": {"type": "string"},
            "tag": {"type": "string"},
            "pinned": {
                "anyOf": [
                    {"type": "boolean"},
                    {"type": "string"},
                ]
            },
            "due_before": {"type": "string"},
            "due_after": {"type": "string"},
            "reminder_before": {"type": "string"},
            "notify_enabled": {
                "anyOf": [
                    {"type": "boolean"},
                    {"type": "string"},
                ]
            },
            "notify_channel": {"type": "string"},
            "time_field": {"type": "string"},
            "time_from": {"type": "string"},
            "time_to": {"type": "string"},
            "paginate": {"type": "boolean"},
            "page": {"type": "integer", "minimum": 1},
            "page_size": {"type": "integer", "minimum": 1, "maximum": 500},
            "recent_days": {"type": "integer", "minimum": 0},
            "exclude_recent_days": {"type": "integer", "minimum": 0},
        },
        "additionalProperties": False,
    },
    "tasks.get": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
        },
        "required": ["task_id"],
        "additionalProperties": False,
    },
    "tasks.create": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "list_id": {"type": "integer"},
            "description": {"type": "string"},
            "priority": {"type": "string"},
        },
        "required": ["title", "list_id"],
        "additionalProperties": True,
    },
    "tasks.update": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
            "patch": {"type": "object"},
        },
        "required": ["task_id", "patch"],
        "additionalProperties": False,
    },
    "tasks.complete": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
        },
        "required": ["task_id"],
        "additionalProperties": False,
    },
    "tasks.reopen": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
            "due_date": {"type": "string"},
        },
        "required": ["task_id"],
        "additionalProperties": False,
    },
    "tasks.delete": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
        },
        "required": ["task_id"],
        "additionalProperties": False,
    },
    "tasks.reorder": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
            "list_id": {"type": "integer"},
            "sort_order": {"type": "integer", "minimum": 0},
        },
        "required": ["task_id", "sort_order"],
        "additionalProperties": False,
    },
    "tasks.calendar": {
        "type": "object",
        "properties": {
            "view": {"type": "string"},
            "date": {"type": "string"},
            "include_unscheduled": {"type": "string"},
            "list_id": {"type": "integer"},
            "status": {"type": "string"},
            "priority": {"type": "string"},
            "tag": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.daily_capacity": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.today": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.daily_ritual.get": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
            "mode": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.daily_ritual.save": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
            "mode": {"type": "string"},
            "status": {"type": "string"},
            "summary": {"type": "string"},
            "reflection_note": {"type": "string"},
            "risk_note": {"type": "string"},
            "top3_task_ids": {"type": "array", "items": {"type": "integer"}},
            "committed_task_ids": {"type": "array", "items": {"type": "integer"}},
            "candidate_task_ids": {"type": "array", "items": {"type": "integer"}},
            "tomorrow_candidate_task_ids": {
                "type": "array",
                "items": {"type": "integer"},
            },
            "tomorrow_top3_seed_task_ids": {
                "type": "array",
                "items": {"type": "integer"},
            },
            "task_decisions": {"type": "array", "items": {"type": "object"}},
            "carryover_decisions": {"type": "array", "items": {"type": "object"}},
        },
        "additionalProperties": True,
    },
    "tasks.daily_ritual.complete": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
            "mode": {"type": "string"},
            "status": {"type": "string"},
            "summary": {"type": "string"},
            "reflection_note": {"type": "string"},
            "risk_note": {"type": "string"},
            "top3_task_ids": {"type": "array", "items": {"type": "integer"}},
            "committed_task_ids": {"type": "array", "items": {"type": "integer"}},
            "candidate_task_ids": {"type": "array", "items": {"type": "integer"}},
            "tomorrow_candidate_task_ids": {
                "type": "array",
                "items": {"type": "integer"},
            },
            "tomorrow_top3_seed_task_ids": {
                "type": "array",
                "items": {"type": "integer"},
            },
            "task_decisions": {"type": "array", "items": {"type": "object"}},
            "carryover_decisions": {"type": "array", "items": {"type": "object"}},
        },
        "additionalProperties": True,
    },
    "tasks.daily_ritual.drift_complete": {
        "type": "object",
        "properties": {
            "date": {"type": "string"},
        },
        "additionalProperties": False,
    },
    "tasks.postpone": {
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
            "due_date": {"type": "string"},
        },
        "required": ["task_id", "due_date"],
        "additionalProperties": False,
    },
}
