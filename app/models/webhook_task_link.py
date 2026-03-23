import json

from app.extensions import db
from app.models.mixins import TimestampMixin


class WebhookTaskLink(TimestampMixin, db.Model):
    __tablename__ = "webhook_task_links"
    __table_args__ = (db.UniqueConstraint(
        "webhook_config_id",
        "provider",
        "resource_type",
        "external_id",
        name="uq_webhook_task_link",
    ), )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False, index=True)
    resource_type = db.Column(db.String(50),
                              nullable=False,
                              default="task",
                              index=True)
    external_id = db.Column(db.String(120), nullable=False, index=True)
    last_event = db.Column(db.String(80), nullable=True)
    payload_raw = db.Column(db.Text, nullable=False, default="{}")
    webhook_config_id = db.Column(db.Integer,
                                  db.ForeignKey("webhook_configs.id"),
                                  nullable=False,
                                  index=True)
    task_id = db.Column(db.Integer,
                        db.ForeignKey("tasks.id"),
                        nullable=False,
                        index=True)

    webhook_config = db.relationship(
        "WebhookConfig",
        backref=db.backref("task_links",
                           lazy=True,
                           cascade="all, delete-orphan"),
        lazy=True,
    )
    task = db.relationship(
        "Task",
        backref=db.backref("webhook_links",
                           lazy=True,
                           cascade="all, delete-orphan"),
        lazy=True,
    )

    @property
    def payload(self):
        try:
            parsed = json.loads(self.payload_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_payload(self, payload):
        self.payload_raw = json.dumps(payload or {}, ensure_ascii=True)
