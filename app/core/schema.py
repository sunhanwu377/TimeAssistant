from sqlalchemy import inspect, text

from app.extensions import db


def ensure_compatible_schema():
    # Keep old SQLite files bootable by patching additive columns in place.
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    if "daily_ritual_runs" not in tables:
        db.session.execute(text(
            "CREATE TABLE daily_ritual_runs ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "plan_date DATE NOT NULL, "
            "mode VARCHAR(20) NOT NULL DEFAULT 'morning', "
            "status VARCHAR(20) NOT NULL DEFAULT 'draft', "
            "summary TEXT, "
            "top3_task_ids_raw TEXT NOT NULL DEFAULT '[]', "
            "committed_task_ids_raw TEXT NOT NULL DEFAULT '[]', "
            "candidate_task_ids_raw TEXT NOT NULL DEFAULT '[]', "
            "tomorrow_candidate_task_ids_raw TEXT NOT NULL DEFAULT '[]', "
            "tomorrow_top3_seed_task_ids_raw TEXT NOT NULL DEFAULT '[]', "
            "carryover_snapshot TEXT NOT NULL DEFAULT '[]', "
            "completion_snapshot TEXT NOT NULL DEFAULT '{}', "
            "capacity_snapshot TEXT NOT NULL DEFAULT '{}', "
            "drift_snapshot TEXT NOT NULL DEFAULT '{}', "
            "reschedule_suggestions TEXT NOT NULL DEFAULT '[]', "
            "last_drift_detected_at DATETIME, "
            "drift_card_completed_at DATETIME, "
            "reflection_note TEXT, "
            "risk_note TEXT, "
            "completed_at DATETIME, "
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
        ritual_run_columns = {
            column["name"] for column in inspector.get_columns("daily_ritual_runs")
        }
        ritual_run_ddl_statements = []
        if "tomorrow_candidate_task_ids_raw" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN tomorrow_candidate_task_ids_raw TEXT NOT NULL DEFAULT '[]'"
            )
        if "tomorrow_top3_seed_task_ids_raw" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN tomorrow_top3_seed_task_ids_raw TEXT NOT NULL DEFAULT '[]'"
            )
        if "completion_snapshot" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN completion_snapshot TEXT NOT NULL DEFAULT '{}'"
            )
        if "reflection_note" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN reflection_note TEXT"
            )
        if "risk_note" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN risk_note TEXT"
            )
        if "drift_snapshot" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN drift_snapshot TEXT NOT NULL DEFAULT '{}'"
            )
        if "reschedule_suggestions" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN reschedule_suggestions TEXT NOT NULL DEFAULT '[]'"
            )
        if "last_drift_detected_at" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN last_drift_detected_at DATETIME"
            )
        if "drift_card_completed_at" not in ritual_run_columns:
            ritual_run_ddl_statements.append(
                "ALTER TABLE daily_ritual_runs ADD COLUMN drift_card_completed_at DATETIME"
            )
        for statement in ritual_run_ddl_statements:
            db.session.execute(text(statement))
        if ritual_run_ddl_statements:
            db.session.commit()

    if "daily_ritual_task_decisions" not in tables:
        db.session.execute(text(
            "CREATE TABLE daily_ritual_task_decisions ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "decision_type VARCHAR(20) NOT NULL, "
            "target_date DATE, "
            "note TEXT, "
            "ritual_run_id INTEGER NOT NULL, "
            "task_id INTEGER NOT NULL, "
            "created_at DATETIME NOT NULL, "
            "updated_at DATETIME NOT NULL, "
            "FOREIGN KEY(ritual_run_id) REFERENCES daily_ritual_runs (id), "
            "FOREIGN KEY(task_id) REFERENCES tasks (id)"
            ")"
        ))
        db.session.commit()
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
    if "weekly_goals" not in tables:
        db.session.execute(text(
            "CREATE TABLE weekly_goals ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "title VARCHAR(200) NOT NULL, "
            "description TEXT, "
            "status VARCHAR(20) NOT NULL DEFAULT 'active', "
            "sort_order INTEGER NOT NULL DEFAULT 0, "
            "week_start_date DATE NOT NULL, "
            "week_end_date DATE NOT NULL, "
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
        weekly_goal_columns = {
            column["name"] for column in inspector.get_columns("weekly_goals")
        }
        weekly_goal_ddl_statements = []
        if "status" not in weekly_goal_columns:
            weekly_goal_ddl_statements.append(
                "ALTER TABLE weekly_goals ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'active'"
            )
        if "sort_order" not in weekly_goal_columns:
            weekly_goal_ddl_statements.append(
                "ALTER TABLE weekly_goals ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0"
            )
        for statement in weekly_goal_ddl_statements:
            db.session.execute(text(statement))
        if weekly_goal_ddl_statements:
            db.session.commit()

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

    if "machine_tokens" not in tables:
        db.session.execute(text(
            "CREATE TABLE machine_tokens ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "name VARCHAR(120) NOT NULL, "
            "token_hash VARCHAR(64) NOT NULL, "
            "scopes_raw TEXT NOT NULL DEFAULT '[]', "
            "expires_at DATETIME, "
            "status VARCHAR(20) NOT NULL DEFAULT 'active', "
            "last_used_at DATETIME, "
            "user_id INTEGER NOT NULL, "
            "created_at DATETIME NOT NULL, "
            "updated_at DATETIME NOT NULL, "
            "FOREIGN KEY(user_id) REFERENCES users (id)"
            ")"
        ))
        db.session.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_machine_tokens_token_hash ON machine_tokens (token_hash)"
        ))
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_machine_tokens_status ON machine_tokens (status)"
        ))
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_machine_tokens_user_id ON machine_tokens (user_id)"
        ))
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_machine_tokens_expires_at ON machine_tokens (expires_at)"
        ))
        db.session.commit()

    if "user_preferences" in tables:
        user_preference_columns = {
            column["name"] for column in inspector.get_columns("user_preferences")
        }
        user_preference_ddl_statements = []
        if "onboarding_completed" not in user_preference_columns:
            user_preference_ddl_statements.append(
                "ALTER TABLE user_preferences ADD COLUMN onboarding_completed BOOLEAN NOT NULL DEFAULT 1"
            )
        for statement in user_preference_ddl_statements:
            db.session.execute(text(statement))
        if user_preference_ddl_statements:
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
    if "start_at_inferred" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN start_at_inferred BOOLEAN NOT NULL DEFAULT 0"
        )
    if "due_date_inferred" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN due_date_inferred BOOLEAN NOT NULL DEFAULT 0"
        )
    if "estimated_duration_minutes" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN estimated_duration_minutes INTEGER NOT NULL DEFAULT 30"
        )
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
    if "reschedule_count" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN reschedule_count INTEGER NOT NULL DEFAULT 0"
        )
    if "weekly_goal_id" not in columns:
        ddl_statements.append(
            "ALTER TABLE tasks ADD COLUMN weekly_goal_id INTEGER"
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
    db.session.execute(text(
        "UPDATE tasks "
        "SET estimated_duration_minutes = COALESCE(estimated_duration_minutes, 30)"
    ))
    db.session.execute(text(
        "UPDATE tasks "
        "SET start_at_inferred = COALESCE(start_at_inferred, 0), "
        "due_date_inferred = COALESCE(due_date_inferred, 0)"
    ))
    db.session.execute(text(
        "UPDATE tasks "
        "SET reschedule_count = COALESCE(reschedule_count, 0)"
    ))
    db.session.commit()

    if "task_schedule_suggestions" in tables:
        suggestion_columns = {
            column["name"]
            for column in inspector.get_columns("task_schedule_suggestions")
        }
        suggestion_ddl_statements = []
        if "proposal_id" not in suggestion_columns:
            suggestion_ddl_statements.append(
                "ALTER TABLE task_schedule_suggestions ADD COLUMN proposal_id INTEGER"
            )
        if "proposed_list_id" not in suggestion_columns:
            suggestion_ddl_statements.append(
                "ALTER TABLE task_schedule_suggestions ADD COLUMN proposed_list_id INTEGER"
            )
        if "proposed_priority" not in suggestion_columns:
            suggestion_ddl_statements.append(
                "ALTER TABLE task_schedule_suggestions ADD COLUMN proposed_priority VARCHAR(20)"
            )
        if "proposed_notify_enabled" not in suggestion_columns:
            suggestion_ddl_statements.append(
                "ALTER TABLE task_schedule_suggestions ADD COLUMN proposed_notify_enabled BOOLEAN NOT NULL DEFAULT 0"
            )
        for statement in suggestion_ddl_statements:
            db.session.execute(text(statement))
        if suggestion_ddl_statements:
            db.session.commit()

    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    if "plan_proposals" in tables:
        proposal_columns = {
            column["name"] for column in inspector.get_columns("plan_proposals")
        }
        proposal_ddl_statements = []
        if "prompt_tokens" not in proposal_columns:
            proposal_ddl_statements.append(
                "ALTER TABLE plan_proposals ADD COLUMN prompt_tokens INTEGER NOT NULL DEFAULT 0"
            )
        if "completion_tokens" not in proposal_columns:
            proposal_ddl_statements.append(
                "ALTER TABLE plan_proposals ADD COLUMN completion_tokens INTEGER NOT NULL DEFAULT 0"
            )
        if "total_tokens" not in proposal_columns:
            proposal_ddl_statements.append(
                "ALTER TABLE plan_proposals ADD COLUMN total_tokens INTEGER NOT NULL DEFAULT 0"
            )
        for statement in proposal_ddl_statements:
            db.session.execute(text(statement))
        if proposal_ddl_statements:
            db.session.commit()

    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    if "weekly_summary_reports" not in tables:
        db.session.execute(text(
            "CREATE TABLE weekly_summary_reports ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "start_at DATETIME NOT NULL, "
            "end_at DATETIME NOT NULL, "
            "summary TEXT NOT NULL, "
            "html_summary TEXT NOT NULL DEFAULT '', "
            "model_name VARCHAR(120) NOT NULL, "
            "task_count INTEGER NOT NULL DEFAULT 0, "
            "prompt_tokens INTEGER NOT NULL DEFAULT 0, "
            "completion_tokens INTEGER NOT NULL DEFAULT 0, "
            "total_tokens INTEGER NOT NULL DEFAULT 0, "
            "user_id INTEGER NOT NULL, "
            "created_at DATETIME NOT NULL, "
            "updated_at DATETIME NOT NULL, "
            "FOREIGN KEY(user_id) REFERENCES users (id)"
            ")"
        ))
        db.session.commit()
    else:
        summary_columns = {
            column["name"] for column in inspector.get_columns("weekly_summary_reports")
        }
        summary_ddl_statements = []
        if "html_summary" not in summary_columns:
            summary_ddl_statements.append(
                "ALTER TABLE weekly_summary_reports ADD COLUMN html_summary TEXT NOT NULL DEFAULT ''"
            )
        if "prompt_tokens" not in summary_columns:
            summary_ddl_statements.append(
                "ALTER TABLE weekly_summary_reports ADD COLUMN prompt_tokens INTEGER NOT NULL DEFAULT 0"
            )
        if "completion_tokens" not in summary_columns:
            summary_ddl_statements.append(
                "ALTER TABLE weekly_summary_reports ADD COLUMN completion_tokens INTEGER NOT NULL DEFAULT 0"
            )
        if "total_tokens" not in summary_columns:
            summary_ddl_statements.append(
                "ALTER TABLE weekly_summary_reports ADD COLUMN total_tokens INTEGER NOT NULL DEFAULT 0"
            )
        for statement in summary_ddl_statements:
            db.session.execute(text(statement))
        if summary_ddl_statements:
            db.session.commit()
