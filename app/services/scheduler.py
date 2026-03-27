from flask import current_app

from app.extensions import scheduler
from app.services.llm import (
    send_scheduled_plan_proposals,
    send_scheduled_weekly_summaries,
)
from app.services.notifications import send_due_notifications_for_all_users
from app.services.task_sources.sync import sync_due_task_sources
from app.services.tasks import refresh_all_task_statuses


def run_task_status_refresh_job():
    if scheduler.app is None:
        return

    with scheduler.app.app_context():
        changed_task_ids = refresh_all_task_statuses()
        current_app.logger.info(
            "task_status_refresh completed: changed_tasks=%s",
            len(changed_task_ids),
            extra={"request_id": "-"},
        )


def run_notification_scan_job():
    if scheduler.app is None:
        return

    with scheduler.app.app_context():
        result = send_due_notifications_for_all_users()
        current_app.logger.info(
            "notification_scan completed: sent_count=%s processed_tasks=%s",
            result["sent_count"],
            len(result["processed"]),
        )


def run_task_source_sync_job():
    if scheduler.app is None:
        return

    with scheduler.app.app_context():
        synced_source_ids = sync_due_task_sources()
        current_app.logger.info(
            "task_source_auto_sync completed: synced_sources=%s",
            len(synced_source_ids),
            extra={"request_id": "-"},
        )


def run_plan_delivery_job():
    if scheduler.app is None:
        return

    with scheduler.app.app_context():
        result = send_scheduled_plan_proposals()
        current_app.logger.info(
            "plan_delivery completed: proposals=%s",
            len(result["processed"]),
            extra={"request_id": "-"},
        )


def run_weekly_summary_job():
    if scheduler.app is None:
        return

    with scheduler.app.app_context():
        result = send_scheduled_weekly_summaries()
        current_app.logger.info(
            "weekly_summary_delivery completed: reports=%s window=%s->%s",
            len(result["processed"]),
            result["start_at"],
            result["end_at"],
            extra={"request_id": "-"},
        )


def register_scheduler_jobs(app):
    scheduler.add_job(
        id=app.config["SCHEDULER_TASK_STATUS_JOB_ID"],
        func="app.services.scheduler:run_task_status_refresh_job",
        trigger="interval",
        seconds=app.config["SCHEDULER_TASK_STATUS_INTERVAL_SECONDS"],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=app.config["SCHEDULER_MISFIRE_GRACE_TIME"],
        jobstore="default",
    )
    scheduler.add_job(
        id=app.config["SCHEDULER_NOTIFICATION_JOB_ID"],
        func="app.services.scheduler:run_notification_scan_job",
        trigger="interval",
        seconds=app.config["SCHEDULER_NOTIFICATION_INTERVAL_SECONDS"],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=app.config["SCHEDULER_MISFIRE_GRACE_TIME"],
        jobstore="default",
    )
    scheduler.add_job(
        id=app.config["SCHEDULER_TASK_SOURCE_SYNC_JOB_ID"],
        func="app.services.scheduler:run_task_source_sync_job",
        trigger="interval",
        seconds=app.config["SCHEDULER_TASK_SOURCE_SYNC_INTERVAL_SECONDS"],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=app.config["SCHEDULER_MISFIRE_GRACE_TIME"],
        jobstore="default",
    )
    scheduler.add_job(
        id=app.config["SCHEDULER_PLAN_JOB_ID"],
        func="app.services.scheduler:run_plan_delivery_job",
        trigger="cron",
        day_of_week="mon,tue,wed,thu,fri,sat,sun",
        hour=app.config["SCHEDULER_PLAN_DELIVERY_HOUR"],
        minute=app.config["SCHEDULER_PLAN_DELIVERY_MINUTE"],
        timezone=app.config["SCHEDULER_TIMEZONE"],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=app.config["SCHEDULER_MISFIRE_GRACE_TIME"],
        jobstore="default",
    )
    scheduler.add_job(
        id=app.config["SCHEDULER_WEEKLY_SUMMARY_JOB_ID"],
        func="app.services.scheduler:run_weekly_summary_job",
        trigger="cron",
        day_of_week="mon,tue,wed,thu,fri,sat,sun",
        hour=app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_HOUR"],
        minute=app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_MINUTE"],
        timezone=app.config["SCHEDULER_TIMEZONE"],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=app.config["SCHEDULER_MISFIRE_GRACE_TIME"],
        jobstore="default",
    )
    app.logger.info(
        (
            "Scheduler jobs registered status_job_id=%s status_interval=%s "
            "notification_job_id=%s notification_interval=%s "
            "task_source_job_id=%s task_source_interval=%s "
            "plan_job_id=%s plan_delivery_time=%s:%s "
            "weekly_summary_job_id=%s weekly_summary_delivery_time=%s:%s"
        ),
        app.config["SCHEDULER_TASK_STATUS_JOB_ID"],
        app.config["SCHEDULER_TASK_STATUS_INTERVAL_SECONDS"],
        app.config["SCHEDULER_NOTIFICATION_JOB_ID"],
        app.config["SCHEDULER_NOTIFICATION_INTERVAL_SECONDS"],
        app.config["SCHEDULER_TASK_SOURCE_SYNC_JOB_ID"],
        app.config["SCHEDULER_TASK_SOURCE_SYNC_INTERVAL_SECONDS"],
        app.config["SCHEDULER_PLAN_JOB_ID"],
        app.config["SCHEDULER_PLAN_DELIVERY_HOUR"],
        app.config["SCHEDULER_PLAN_DELIVERY_MINUTE"],
        app.config["SCHEDULER_WEEKLY_SUMMARY_JOB_ID"],
        app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_HOUR"],
        app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_MINUTE"],
        extra={"request_id": "-"},
    )


def init_scheduler(app):
    if not app.config["ENABLE_SCHEDULER"]:
        app.logger.info("Scheduler disabled by configuration",
                        extra={"request_id": "-"})
        return

    scheduler.init_app(app)

    if not scheduler.running:
        scheduler.start()
        app.logger.info("Scheduler started", extra={"request_id": "-"})

    register_scheduler_jobs(app)
