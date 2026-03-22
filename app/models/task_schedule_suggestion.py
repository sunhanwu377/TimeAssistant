import json

from app.extensions import db
from app.models.mixins import TimestampMixin


class TaskScheduleSuggestion(TimestampMixin, db.Model):
    """Persisted LLM-generated scheduling suggestion for one task."""

    __tablename__ = "task_schedule_suggestions"

    id = db.Column(db.Integer, primary_key=True)
    suggestion_type = db.Column(
        db.String(50), nullable=False, default="three_day_plan"
    )
    status = db.Column(
        db.String(20), nullable=False, default="pending", index=True
    )
    proposed_start_at = db.Column(db.DateTime, nullable=True)
    proposed_due_date = db.Column(db.DateTime, nullable=True)
    reasoning = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(120), nullable=False)
    raw_response = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id"),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "task_schedule_suggestions",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )
    task = db.relationship(
        "Task",
        backref=db.backref(
            "schedule_suggestions",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )

    @property
    def parsed_raw_response(self):
        try:
            parsed = json.loads(self.raw_response or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_raw_response(self, payload):
        self.raw_response = json.dumps(payload or {}, ensure_ascii=True)

    def to_dict(self):
        return {
            "id": self.id,
            "suggestion_type": self.suggestion_type,
            "status": self.status,
            "proposed_start_at": self.proposed_start_at.isoformat() + "Z"
            if self.proposed_start_at
            else None,
            "proposed_due_date": self.proposed_due_date.isoformat() + "Z"
            if self.proposed_due_date
            else None,
            "reasoning": self.reasoning,
            "model_name": self.model_name,
            "raw_response": self.parsed_raw_response,
            "user_id": self.user_id,
            "task_id": self.task_id,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
        }
