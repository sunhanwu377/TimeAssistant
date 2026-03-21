import json
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class TimestampMixin(object):
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    lists = db.relationship(
        "TaskList", backref="user", lazy=True, cascade="all, delete-orphan"
    )
    tasks = db.relationship(
        "Task", backref="user", lazy=True, cascade="all, delete-orphan"
    )
    notification_configs = db.relationship(
        "NotificationConfig", backref="user", lazy=True, cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at.isoformat() + "Z",
        }


class TaskList(TimestampMixin, db.Model):
    __tablename__ = "task_lists"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    tasks = db.relationship(
        "Task", backref="task_list", lazy=True, cascade="all, delete-orphan"
    )

    def to_dict(self, include_counts=False):
        payload = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
        }
        if include_counts:
            task_count = len(self.tasks)
            completed_task_count = len(
                [task for task in self.tasks if task.status == "completed"]
            )
            payload["task_count"] = task_count
            payload["completed_task_count"] = completed_task_count
            payload["pending_task_count"] = task_count - completed_task_count
            payload["completion_rate"] = (
                round(float(completed_task_count) / float(task_count), 4)
                if task_count
                else 0.0
            )
        return payload


class Task(TimestampMixin, db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    priority = db.Column(db.String(20), nullable=False, default="medium")
    start_at = db.Column(db.DateTime, nullable=True, index=True)
    due_date = db.Column(db.DateTime, nullable=True, index=True)
    reminder_at = db.Column(db.DateTime, nullable=True, index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    is_pinned = db.Column(db.Boolean, nullable=False, default=False, index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0, index=True)
    tags_raw = db.Column(db.Text, nullable=False, default="[]")
    notify_enabled = db.Column(db.Boolean, nullable=False, default=False, index=True)
    notify_offset_minutes = db.Column(db.Integer, nullable=False, default=30)
    notify_channels_raw = db.Column(db.Text, nullable=False, default="[]")
    notified_at = db.Column(db.DateTime, nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    list_id = db.Column(
        db.Integer, db.ForeignKey("task_lists.id"), nullable=False, index=True
    )

    @property
    def tags(self):
        try:
            parsed = json.loads(self.tags_raw or "[]")
        except (TypeError, ValueError):
            return []
        return [tag for tag in parsed if isinstance(tag, str)]

    def set_tags(self, tags):
        self.tags_raw = json.dumps(tags or [], ensure_ascii=True)

    @property
    def notify_channels(self):
        try:
            parsed = json.loads(self.notify_channels_raw or "[]")
        except (TypeError, ValueError):
            return []
        return [item for item in parsed if isinstance(item, str)]

    def set_notify_channels(self, channels):
        self.notify_channels_raw = json.dumps(channels or [], ensure_ascii=True)

    def get_notify_at(self):
        if self.reminder_at:
            return self.reminder_at

        reference_time = self.start_at or self.due_date
        if not reference_time or not self.notify_enabled:
            return None

        return reference_time - timedelta(minutes=self.notify_offset_minutes)

    def to_dict(self):
        notify_at = self.get_notify_at()
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "start_at": self.start_at.isoformat() + "Z" if self.start_at else None,
            "due_date": self.due_date.isoformat() + "Z" if self.due_date else None,
            "reminder_at": self.reminder_at.isoformat() + "Z"
            if self.reminder_at
            else None,
            "completed_at": self.completed_at.isoformat() + "Z"
            if self.completed_at
            else None,
            "is_pinned": self.is_pinned,
            "sort_order": self.sort_order,
            "tags": self.tags,
            "notify_enabled": self.notify_enabled,
            "notify_offset_minutes": self.notify_offset_minutes,
            "notify_channels": self.notify_channels,
            "notify_at": notify_at.isoformat() + "Z" if notify_at else None,
            "notified_at": self.notified_at.isoformat() + "Z"
            if self.notified_at
            else None,
            "user_id": self.user_id,
            "list_id": self.list_id,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
        }


class NotificationConfig(TimestampMixin, db.Model):
    __tablename__ = "notification_configs"
    __table_args__ = (
        db.UniqueConstraint("user_id", "provider", name="uq_notification_config"),
    )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    config_raw = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    @property
    def config(self):
        try:
            parsed = json.loads(self.config_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_config(self, config):
        self.config_raw = json.dumps(config or {}, ensure_ascii=True)

    def to_dict(self):
        return {
            "id": self.id,
            "provider": self.provider,
            "enabled": self.enabled,
            "config": self.config,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
        }
