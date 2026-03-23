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
    app.config["SCHEDULER_NOTIFICATION_JOB_ID"] = "notification_scan"
    app.config["SCHEDULER_NOTIFICATION_INTERVAL_SECONDS"] = 60
    app.config["SCHEDULER_MISFIRE_GRACE_TIME"] = 300

    scheduler_module.init_scheduler(app)

    assert fake_scheduler.start_calls == 1
    assert len(fake_scheduler.add_job_calls) == 1

    job = fake_scheduler.add_job_calls[0]
    assert job["id"] == "notification_scan"
    assert job["func"] == "app.services.scheduler:run_notification_scan_job"
    assert job["trigger"] == "interval"
    assert job["seconds"] == 60
    assert job["jobstore"] == "default"
    assert job["replace_existing"] is True


def test_init_scheduler_can_be_disabled(monkeypatch, app):
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler_module, "scheduler", fake_scheduler)

    app.config["ENABLE_SCHEDULER"] = False
    scheduler_module.init_scheduler(app)

    assert fake_scheduler.start_calls == 0
    assert fake_scheduler.add_job_calls == []
