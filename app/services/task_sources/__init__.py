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
        "name": "滴答清单",
        "source_type": "calendar",
        "sync_mode": "import_only",
        "capabilities": ["pull", "import_tasks"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
            "lookback_days": 7,
        },
    },
    "google_calendar": {
        "provider": "google_calendar",
        "name": "Google Calendar",
        "source_type": "calendar",
        "sync_mode": "import_only",
        "capabilities": ["pull", "import_tasks"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
            "lookback_days": 7,
        },
    },
    "icloud_calendar": {
        "provider": "icloud_calendar",
        "name": "iCloud Calendar",
        "source_type": "calendar",
        "sync_mode": "import_only",
        "capabilities": ["pull", "import_tasks"],
        "default_sync_config": {
            "sync_interval_minutes": 5,
            "lookback_days": 7,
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
    "imap_email": {
        "provider": "imap_email",
        "name": "邮件收件箱",
        "source_type": "email",
        "sync_mode": "import_only",
        "capabilities": ["pull", "import_tasks"],
        "default_sync_config": {
            "mailbox": "INBOX",
            "sync_interval_minutes": 5,
            "max_messages_per_sync": 50,
            "unread_only": False,
            "subject_keywords": [],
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

from app.services.task_sources.google_calendar import GoogleCalendarIcsAdapter
from app.services.task_sources.imap_email import ImapEmailAdapter
from app.services.task_sources.icloud_calendar import ICloudCalendarIcsAdapter
from app.services.task_sources.microsoft_todo import MicrosoftTodoAdapter
from app.services.task_sources.ticktick import TickTickIcsAdapter
from app.services.task_sources.todoist import TodoistAdapter

_ADAPTERS = {
    "imap_email": ImapEmailAdapter(),
    "todoist": TodoistAdapter(),
    "ticktick": TickTickIcsAdapter(),
    "google_calendar": GoogleCalendarIcsAdapter(),
    "icloud_calendar": ICloudCalendarIcsAdapter(),
    "microsoft_todo": MicrosoftTodoAdapter(),
}


def get_task_source_definition(provider):
    return TASK_SOURCE_PROVIDER_DEFINITIONS.get(provider)


def list_task_source_definitions():
    return list(TASK_SOURCE_PROVIDER_DEFINITIONS.values())


def get_task_source_adapter(provider):
    return _ADAPTERS.get(provider)
