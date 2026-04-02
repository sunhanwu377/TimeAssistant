import json
from datetime import date, datetime

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class TaskSourceLink(TimestampMixin, db.Model):
    __tablename__ = "task_source_links"
    __table_args__ = (
        db.UniqueConstraint(
            "task_source_id",
            "resource_type",
            "external_id",
            name="uq_task_source_link",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    resource_type = db.Column(
        db.String(50),
        nullable=False,
        default="task",
        index=True,
    )
    external_id = db.Column(db.String(120), nullable=False, index=True)
    external_parent_id = db.Column(db.String(120), nullable=True, index=True)
    external_etag = db.Column(db.String(120), nullable=True)
    external_updated_at = db.Column(db.DateTime, nullable=True, index=True)
    last_event = db.Column(db.String(80), nullable=True)
    last_pulled_at = db.Column(db.DateTime, nullable=True)
    last_pushed_at = db.Column(db.DateTime, nullable=True)
    last_sync_direction = db.Column(db.String(20), nullable=True)
    last_hash = db.Column(db.String(80), nullable=True)
    payload_raw = db.Column(db.Text, nullable=False, default="{}")
    task_source_id = db.Column(
        db.Integer,
        db.ForeignKey("task_sources.id"),
        nullable=False,
        index=True,
    )
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id"),
        nullable=False,
        index=True,
    )

    task_source = db.relationship(
        "TaskSource",
        backref=db.backref(
            "task_links",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )
    task = db.relationship(
        "Task",
        backref=db.backref(
            "task_source_links",
            lazy=True,
            cascade="all, delete-orphan",
        ),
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
        self.payload_raw = json.dumps(
            payload or {},
            ensure_ascii=True,
            default=_serialize_payload_value,
        )

    def to_dict(self):
        return {
            "id": self.id,
            "resource_type": self.resource_type,
            "external_id": self.external_id,
            "external_parent_id": self.external_parent_id,
            "external_etag": self.external_etag,
            "last_event": self.last_event,
            "last_pulled_at": serialize_datetime(self.last_pulled_at),
            "last_pushed_at": serialize_datetime(self.last_pushed_at),
            "last_sync_direction": self.last_sync_direction,
            "task_source_id": self.task_source_id,
            "task_id": self.task_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }


def _serialize_payload_value(value):
    if isinstance(value, datetime):
        return serialize_datetime(value)
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(
        "Object of type {0} is not JSON serializable".format(
            value.__class__.__name__
        )
    )
