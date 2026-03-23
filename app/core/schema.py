from sqlalchemy import inspect, text

from app.extensions import db


def ensure_compatible_schema():
    # Keep old SQLite files bootable by patching additive columns in place.
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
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
