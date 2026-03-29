import json
from datetime import timedelta

from app.common.priority import coerce_priority_for_display
from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class Task(TimestampMixin, db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20),
                       nullable=False,
                       default="pending",
                       index=True)
    priority = db.Column(db.String(20), nullable=False, default="medium")
    estimated_duration_minutes = db.Column(
        db.Integer,
        nullable=False,
        default=30,
    )
    start_at_inferred = db.Column(db.Boolean, nullable=False, default=False)
    due_date_inferred = db.Column(db.Boolean, nullable=False, default=False)
    start_at = db.Column(db.DateTime, nullable=True, index=True)
    due_date = db.Column(db.DateTime, nullable=True, index=True)
    reminder_at = db.Column(db.DateTime, nullable=True, index=True)
    recurrence_rule = db.Column(db.String(20),
                                nullable=True,
                                index=True)
    recurrence_interval = db.Column(db.Integer,
                                    nullable=False,
                                    default=1)
    recurrence_days_raw = db.Column(db.Text, nullable=False, default="[]")
    recurrence_end_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    reschedule_count = db.Column(db.Integer, nullable=False, default=0)
    auto_complete_on_overdue = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )
    is_pinned = db.Column(db.Boolean,
                          nullable=False,
                          default=False,
                          index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0, index=True)
    tags_raw = db.Column(db.Text, nullable=False, default="[]")
    notify_enabled = db.Column(db.Boolean,
                               nullable=False,
                               default=False,
                               index=True)
    notify_offset_minutes = db.Column(db.Integer, nullable=False, default=30)
    notify_channels_raw = db.Column(db.Text, nullable=False, default="[]")
    notified_at = db.Column(db.DateTime, nullable=True, index=True)
    source_kind = db.Column(db.String(30), nullable=True, index=True)
    source_provider = db.Column(db.String(50), nullable=True, index=True)
    source_label = db.Column(db.String(120), nullable=True)
    source_external_id = db.Column(db.String(120), nullable=True, index=True)
    source_sync_mode = db.Column(db.String(30), nullable=True)
    source_task_source_id = db.Column(
        db.Integer,
        db.ForeignKey("task_sources.id"),
        nullable=True,
        index=True,
    )
    weekly_goal_id = db.Column(
        db.Integer,
        db.ForeignKey("weekly_goals.id"),
        nullable=True,
        index=True,
    )
    created_via = db.Column(
        db.String(30),
        nullable=False,
        default="manual",
        index=True,
    )
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)
    list_id = db.Column(db.Integer,
                        db.ForeignKey("task_lists.id"),
                        nullable=False,
                        index=True)
    subtasks = db.relationship(
        "SubTask",
        back_populates="parent_task",
        cascade="all, delete-orphan",
        order_by="SubTask.sort_order.asc(), SubTask.id.asc()",
        lazy="select",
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
        self.notify_channels_raw = json.dumps(channels or [],
                                              ensure_ascii=True)

    @property
    def recurrence_days(self):
        try:
            parsed = json.loads(self.recurrence_days_raw or "[]")
        except (TypeError, ValueError):
            return []
        return [day for day in parsed if isinstance(day, int)]

    def set_recurrence_days(self, days):
        self.recurrence_days_raw = json.dumps(days or [], ensure_ascii=True)

    def get_notify_at(self):
        if self.reminder_at:
            return self.reminder_at

        reference_time = self._get_notify_reference_time()
        if not reference_time or not self.notify_enabled:
            return None

        return reference_time - timedelta(minutes=self.notify_offset_minutes)

    def _get_notify_reference_time(self):
        if self.due_date is None:
            return self.start_at
        if self.start_at is None:
            return self.due_date
        if self.due_date_inferred and not self.start_at_inferred:
            return self.start_at
        return self.due_date

    def build_source_payload(self):
        kind = self.source_kind or "manual"
        provider = self.source_provider or "timeassistant"
        label = self.source_label or "TimeAssistant"
        payload = {
            "kind": kind,
            "provider": provider,
            "label": label,
            "external_id": self.source_external_id,
            "sync_mode": self.source_sync_mode,
            "task_source_id": self.source_task_source_id,
            "created_via": self.created_via or "manual",
        }
        return payload

    def get_completion_timing(self):
        if self.completed_at is None:
            return "not_completed"
        if self.due_date is None:
            return "completed_unscheduled"
        if self.completed_at > self.due_date:
            return "completed_late"
        if self.start_at is not None and self.completed_at < self.start_at:
            return "completed_early"
        return "completed_on_time"

    def get_completion_delay_seconds(self):
        if self.completed_at is None or self.due_date is None:
            return None
        return int((self.completed_at - self.due_date).total_seconds())

    def to_dict(self, include_subtasks=False):
        notify_at = self.get_notify_at()
        completed_subtask_count = len(
            [item for item in self.subtasks if item.status == "completed"]
        )
        completion_timing = self.get_completion_timing()
        completion_delay_seconds = self.get_completion_delay_seconds()
        payload = {
            "id":
            self.id,
            "title":
            self.title,
            "description":
            self.description,
            "status":
            self.status,
            "priority":
            coerce_priority_for_display(self.priority),
            "estimated_duration_minutes":
            self.estimated_duration_minutes,
            "start_at_inferred":
            self.start_at_inferred,
            "due_date_inferred":
            self.due_date_inferred,
            "start_at":
            serialize_datetime(self.start_at),
            "due_date":
            serialize_datetime(self.due_date),
            "reminder_at":
            serialize_datetime(self.reminder_at),
            "recurrence_rule":
            self.recurrence_rule,
            "recurrence_interval":
            self.recurrence_interval,
            "recurrence_days":
            self.recurrence_days,
            "recurrence_end_at":
            serialize_datetime(self.recurrence_end_at),
            "completed_at":
            serialize_datetime(self.completed_at),
            "reschedule_count":
            self.reschedule_count,
            "completion_timing":
            completion_timing,
            "completed_on_time":
            completion_timing in ("completed_on_time", "completed_early"),
            "completed_late":
            completion_timing == "completed_late",
            "completion_delay_seconds":
            completion_delay_seconds,
            "auto_complete_on_overdue":
            self.auto_complete_on_overdue,
            "is_pinned":
            self.is_pinned,
            "sort_order":
            self.sort_order,
            "tags":
            self.tags,
            "notify_enabled":
            self.notify_enabled,
            "notify_offset_minutes":
            self.notify_offset_minutes,
            "notify_channels":
            self.notify_channels,
            "notify_at":
            serialize_datetime(notify_at),
            "notified_at":
            serialize_datetime(self.notified_at),
            "source":
            self.build_source_payload(),
            "created_via":
            self.created_via,
            "user_id":
            self.user_id,
            "list_id":
            self.list_id,
            "weekly_goal_id":
            self.weekly_goal_id,
            "weekly_goal":
            (
                {
                    "id": self.weekly_goal.id,
                    "title": self.weekly_goal.title,
                    "status": self.weekly_goal.status,
                    "week_start_date": self.weekly_goal.week_start_date.isoformat(),
                    "week_end_date": self.weekly_goal.week_end_date.isoformat(),
                }
                if self.weekly_goal is not None
                else None
            ),
            "subtask_count":
            len(self.subtasks),
            "completed_subtask_count":
            completed_subtask_count,
            "created_at":
            serialize_datetime(self.created_at),
            "updated_at":
            serialize_datetime(self.updated_at),
        }
        if include_subtasks:
            payload["subtasks"] = [item.to_dict() for item in self.subtasks]
        return payload
