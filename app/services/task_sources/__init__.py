TASK_SOURCE_PROVIDER_DEFINITIONS = {
    "memos": {
        "provider": "memos",
        "name": "Memos",
        "source_type": "webhook",
        "sync_mode": "import_only",
        "capabilities": ["webhook", "import_tasks"],
        "default_sync_config": {},
    },
    "todoist": {
        "provider": "todoist",
        "name": "Todoist",
        "source_type": "todo",
        "sync_mode": "bidirectional",
        "capabilities": ["pull", "push", "complete", "reopen"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
        },
    },
    "ticktick": {
        "provider": "ticktick",
        "name": "TickTick",
        "source_type": "todo",
        "sync_mode": "bidirectional",
        "capabilities": ["pull", "push", "complete", "reopen"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
        },
    },
    "microsoft_todo": {
        "provider": "microsoft_todo",
        "name": "Microsoft To Do",
        "source_type": "todo",
        "sync_mode": "bidirectional",
        "capabilities": ["pull", "push", "complete", "reopen"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
        },
    },
    "custom_api": {
        "provider": "custom_api",
        "name": "External API",
        "source_type": "api",
        "sync_mode": "import_only",
        "capabilities": ["create_tasks"],
        "default_sync_config": {},
    },
}

from app.services.task_sources.todoist import TodoistAdapter

_ADAPTERS = {
    "todoist": TodoistAdapter(),
}


def get_task_source_definition(provider):
    return TASK_SOURCE_PROVIDER_DEFINITIONS.get(provider)


def list_task_source_definitions():
    return list(TASK_SOURCE_PROVIDER_DEFINITIONS.values())


def get_task_source_adapter(provider):
    return _ADAPTERS.get(provider)
