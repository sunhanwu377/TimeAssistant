from flask import current_app

from app.extensions import scheduler
from app.services.notifications import send_due_notifications_for_all_users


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


def register_scheduler_jobs(app):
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
    app.logger.info(
        "Scheduler job registered id=%s interval_seconds=%s",
        app.config["SCHEDULER_NOTIFICATION_JOB_ID"],
        app.config["SCHEDULER_NOTIFICATION_INTERVAL_SECONDS"],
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
