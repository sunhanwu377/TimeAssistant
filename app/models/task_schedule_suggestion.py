import json

from app.common.priority import coerce_priority_for_display
from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class TaskScheduleSuggestion(TimestampMixin, db.Model):
    """Persisted LLM-generated scheduling suggestion for one task."""

    __tablename__ = "task_schedule_suggestions"

    id = db.Column(db.Integer, primary_key=True)
    suggestion_type = db.Column(
        db.String(50), nullable=False, default="plan_window"
    )
    status = db.Column(
        db.String(20), nullable=False, default="pending", index=True
    )
    proposed_start_at = db.Column(db.DateTime, nullable=True)
    proposed_due_date = db.Column(db.DateTime, nullable=True)
    proposed_list_id = db.Column(db.Integer, nullable=True, index=True)
    proposed_priority = db.Column(db.String(20), nullable=True)
    proposed_notify_enabled = db.Column(
        db.Boolean, nullable=False, default=False
    )
    reasoning = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(120), nullable=False)
    raw_response = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    proposal_id = db.Column(
        db.Integer,
        db.ForeignKey("plan_proposals.id"),
        nullable=True,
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
    proposal = db.relationship(
        "PlanProposal",
        backref=db.backref(
            "suggestions",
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
            "proposed_start_at": serialize_datetime(self.proposed_start_at),
            "proposed_due_date": serialize_datetime(self.proposed_due_date),
            "proposed_list_id": self.proposed_list_id,
            "proposed_priority": (
                coerce_priority_for_display(self.proposed_priority)
                if self.proposed_priority is not None
                else None
            ),
            "proposed_notify_enabled": self.proposed_notify_enabled,
            "reasoning": self.reasoning,
            "model_name": self.model_name,
            "raw_response": self.parsed_raw_response,
            "user_id": self.user_id,
            "proposal_id": self.proposal_id,
            "task_id": self.task_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
