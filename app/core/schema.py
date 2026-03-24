from sqlalchemy import inspect, text

from app.extensions import db


def ensure_compatible_schema():
    # Keep old SQLite files bootable by patching additive columns in place.
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    if "list_groups" not in tables:
        db.session.execute(text(
            "CREATE TABLE list_groups ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "name VARCHAR(120) NOT NULL, "
            "description TEXT, "
            "is_pinned BOOLEAN NOT NULL DEFAULT 0, "
            "user_id INTEGER NOT NULL, "
            "created_at DATETIME NOT NULL, "
            "updated_at DATETIME NOT NULL, "
            "FOREIGN KEY(user_id) REFERENCES users (id)"
            ")"
        ))
        db.session.commit()
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
    else:
        list_group_columns = {
            column["name"] for column in inspector.get_columns("list_groups")
        }
        list_group_ddl_statements = []
        if "is_pinned" not in list_group_columns:
            list_group_ddl_statements.append(
                "ALTER TABLE list_groups ADD COLUMN is_pinned BOOLEAN NOT NULL DEFAULT 0"
            )
        for statement in list_group_ddl_statements:
            db.session.execute(text(statement))
        if list_group_ddl_statements:
            db.session.commit()

    if "task_lists" in tables:
        task_list_columns = {
            column["name"] for column in inspector.get_columns("task_lists")
        }
        task_list_ddl_statements = []

        if "group_id" not in task_list_columns:
            task_list_ddl_statements.append(
                "ALTER TABLE task_lists ADD COLUMN group_id INTEGER"
            )

        for statement in task_list_ddl_statements:
            db.session.execute(text(statement))

        if task_list_ddl_statements:
            db.session.commit()

    if "tasks" not in tables:
        return

    columns = {column["name"] for column in inspector.get_columns("tasks")}
    ddl_statements = []

    if "reminder_at" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN reminder_at DATETIME")
    if "recurrence_rule" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN recurrence_rule VARCHAR(20)"
        )
    if "recurrence_interval" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN recurrence_interval INTEGER NOT NULL DEFAULT 1"
        )
    if "recurrence_days_raw" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN recurrence_days_raw TEXT NOT NULL DEFAULT '[]'"
        )
    if "recurrence_end_at" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN recurrence_end_at DATETIME"
        )
    if "start_at" not in columns:
        ddl_statements.append("ALTER TABLE tasks ADD COLUMN start_at DATETIME")
    if "auto_complete_on_overdue" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN auto_complete_on_overdue BOOLEAN NOT NULL DEFAULT 0"
        )
    if "is_pinned" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN is_pinned BOOLEAN NOT NULL DEFAULT 0"
        )
    if "sort_order" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0"
        )
    if "tags_raw" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN tags_raw TEXT NOT NULL DEFAULT '[]'")
    if "notify_enabled" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN notify_enabled BOOLEAN NOT NULL DEFAULT 0"
        )
    if "notify_offset_minutes" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN notify_offset_minutes INTEGER NOT NULL DEFAULT 30"
        )
    if "notify_channels_raw" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks "
            "ADD COLUMN notify_channels_raw TEXT NOT NULL DEFAULT '[]'"
        )
    if "notified_at" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN notified_at DATETIME")
    if "source_kind" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_kind VARCHAR(30)"
        )
    if "source_provider" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_provider VARCHAR(50)"
        )
    if "source_label" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_label VARCHAR(120)"
        )
    if "source_external_id" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_external_id VARCHAR(120)"
        )
    if "source_sync_mode" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_sync_mode VARCHAR(30)"
        )
    if "source_task_source_id" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN source_task_source_id INTEGER"
        )
    if "created_via" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN created_via VARCHAR(30) NOT NULL DEFAULT 'manual'"
        )

    for statement in ddl_statements:
        db.session.execute(text(statement))

    if ddl_statements:
        db.session.commit()

    if "webhook_configs" in tables:
        webhook_columns = {
            column["name"]
            for column in inspector.get_columns("webhook_configs")
        }
        webhook_ddl_statements = []

        if "list_id" not in webhook_columns:
            webhook_ddl_statements.append(
                "ALTER TABLE webhook_configs ADD COLUMN list_id INTEGER")

        for statement in webhook_ddl_statements:
            db.session.execute(text(statement))

        if webhook_ddl_statements:
            db.session.commit()

    db.session.execute(text(
        "UPDATE tasks "
        "SET source_kind = COALESCE(source_kind, 'manual'), "
        "source_provider = COALESCE(source_provider, 'timeassistant'), "
        "source_label = COALESCE(source_label, 'TimeAssistant'), "
        "created_via = COALESCE(created_via, 'manual')"
    ))
    db.session.commit()
