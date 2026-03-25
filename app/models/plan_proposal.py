import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class PlanProposal(TimestampMixin, db.Model):
    __tablename__ = "plan_proposals"

    id = db.Column(db.Integer, primary_key=True)
    proposal_type = db.Column(
        db.String(50), nullable=False, default="plan_window_batch"
    )
    status = db.Column(
        db.String(20), nullable=False, default="pending", index=True
    )
    delivery_kind = db.Column(
        db.String(20), nullable=False, default="manual", index=True
    )
    window_start_at = db.Column(db.DateTime, nullable=False, index=True)
    window_end_at = db.Column(db.DateTime, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(120), nullable=False)
    prompt_tokens = db.Column(db.Integer, nullable=False, default=0)
    completion_tokens = db.Column(db.Integer, nullable=False, default=0)
    total_tokens = db.Column(db.Integer, nullable=False, default=0)
    raw_response = db.Column(db.Text, nullable=False, default="{}")
    delivered_at = db.Column(db.DateTime, nullable=True)
    responded_at = db.Column(db.DateTime, nullable=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "plan_proposals",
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

    def to_dict(self, include_suggestions=False):
        payload = {
            "id": self.id,
            "proposal_type": self.proposal_type,
            "status": self.status,
            "delivery_kind": self.delivery_kind,
            "window_start_at": serialize_datetime(self.window_start_at),
            "window_end_at": serialize_datetime(self.window_end_at),
            "title": self.title,
            "summary": self.summary,
            "model_name": self.model_name,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "raw_response": self.parsed_raw_response,
            "delivered_at": serialize_datetime(self.delivered_at),
            "responded_at": serialize_datetime(self.responded_at),
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if include_suggestions:
            payload["suggestions"] = [
                item.to_dict() for item in self.suggestions
            ]
        return payload
