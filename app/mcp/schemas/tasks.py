TOOL_SCHEMAS = {
    "tasks.list": {
        "type": "object",
        "properties": {
            "list_id": {"type": "integer"},
            "status": {"type": "string"},
            "priority": {"type": "string"},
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
}
