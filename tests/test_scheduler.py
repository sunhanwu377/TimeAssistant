from app.common.time import parse_timezone
import app.services.scheduler as scheduler_module


class FakeScheduler(object):
    def __init__(self):
        self.running = False
        self.init_app_calls = []
        self.start_calls = 0
        self.add_job_calls = []
        self.app = None

    def init_app(self, app):
        self.app = app
        self.init_app_calls.append(app)

    def start(self):
        self.running = True
        self.start_calls += 1

    def add_job(self, **kwargs):
        self.add_job_calls.append(kwargs)


def test_init_scheduler_registers_persistent_notification_job(
        monkeypatch, app):
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler_module, "scheduler", fake_scheduler)

    app.config["ENABLE_SCHEDULER"] = True
    app.config["SCHEDULER_TASK_STATUS_JOB_ID"] = "task_status_refresh"
    app.config["SCHEDULER_TASK_STATUS_INTERVAL_SECONDS"] = 60
    app.config["SCHEDULER_NOTIFICATION_JOB_ID"] = "notification_scan"
    app.config["SCHEDULER_NOTIFICATION_INTERVAL_SECONDS"] = 60
    app.config["SCHEDULER_TASK_SOURCE_SYNC_JOB_ID"] = "task_source_auto_sync"
    app.config["SCHEDULER_TASK_SOURCE_SYNC_INTERVAL_SECONDS"] = 60
    app.config["SCHEDULER_PLAN_JOB_ID"] = "plan_delivery"
    app.config["SCHEDULER_PLAN_DELIVERY_HOUR"] = 21
    app.config["SCHEDULER_PLAN_DELIVERY_MINUTE"] = 0
    app.config["SCHEDULER_WEEKLY_SUMMARY_JOB_ID"] = "weekly_summary_delivery"
    app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_HOUR"] = 20
    app.config["SCHEDULER_WEEKLY_SUMMARY_DELIVERY_MINUTE"] = 55
    app.config["SCHEDULER_MISFIRE_GRACE_TIME"] = 300
    app.config["APP_TIMEZONE"] = "+1"
    app.config["SCHEDULER_TIMEZONE"] = parse_timezone("+1")

    scheduler_module.init_scheduler(app)

    assert fake_scheduler.start_calls == 1
    assert len(fake_scheduler.add_job_calls) == 5

    jobs_by_id = {
        job["id"]: job for job in fake_scheduler.add_job_calls
    }

    status_job = jobs_by_id["task_status_refresh"]
    assert (
        status_job["func"]
        == "app.services.scheduler:run_task_status_refresh_job"
    )
    assert status_job["trigger"] == "interval"
    assert status_job["seconds"] == 60
    assert status_job["jobstore"] == "default"
    assert status_job["replace_existing"] is True

    notification_job = jobs_by_id["notification_scan"]
    assert (
        notification_job["func"]
        == "app.services.scheduler:run_notification_scan_job"
    )
    assert notification_job["trigger"] == "interval"
    assert notification_job["seconds"] == 60
    assert notification_job["jobstore"] == "default"
    assert notification_job["replace_existing"] is True

    task_source_job = jobs_by_id["task_source_auto_sync"]
    assert (
        task_source_job["func"]
        == "app.services.scheduler:run_task_source_sync_job"
    )
    assert task_source_job["trigger"] == "interval"
    assert task_source_job["seconds"] == 60
    assert task_source_job["jobstore"] == "default"
    assert task_source_job["replace_existing"] is True

    plan_job = jobs_by_id["plan_delivery"]
    assert (
        plan_job["func"]
        == "app.services.scheduler:run_plan_delivery_job"
    )
    assert plan_job["trigger"] == "cron"
    assert plan_job["day_of_week"] == "mon,tue,wed,thu,fri,sat,sun"
    assert plan_job["hour"] == 21
    assert plan_job["minute"] == 0
    assert plan_job["timezone"] == app.config["SCHEDULER_TIMEZONE"]

    weekly_job = jobs_by_id["weekly_summary_delivery"]
    assert (
        weekly_job["func"]
        == "app.services.scheduler:run_weekly_summary_job"
    )
    assert weekly_job["trigger"] == "cron"
    assert weekly_job["day_of_week"] == "mon,tue,wed,thu,fri,sat,sun"
    assert weekly_job["hour"] == 20
    assert weekly_job["minute"] == 55
    assert weekly_job["timezone"] == app.config["SCHEDULER_TIMEZONE"]


def test_init_scheduler_can_be_disabled(monkeypatch, app):
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler_module, "scheduler", fake_scheduler)

    app.config["ENABLE_SCHEDULER"] = False
    scheduler_module.init_scheduler(app)

    assert fake_scheduler.start_calls == 0
    assert fake_scheduler.add_job_calls == []
