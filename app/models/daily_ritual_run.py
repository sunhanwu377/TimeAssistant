import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class DailyRitualRun(TimestampMixin, db.Model):
    __tablename__ = "daily_ritual_runs"

    id = db.Column(db.Integer, primary_key=True)
    plan_date = db.Column(db.Date, nullable=False, index=True)
    mode = db.Column(db.String(20), nullable=False, default="morning", index=True)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    summary = db.Column(db.Text, nullable=True)
    top3_task_ids_raw = db.Column(db.Text, nullable=False, default="[]")
    committed_task_ids_raw = db.Column(db.Text, nullable=False, default="[]")
    candidate_task_ids_raw = db.Column(db.Text, nullable=False, default="[]")
    tomorrow_candidate_task_ids_raw = db.Column(db.Text, nullable=False, default="[]")
    tomorrow_top3_seed_task_ids_raw = db.Column(db.Text, nullable=False, default="[]")
    carryover_snapshot = db.Column(db.Text, nullable=False, default="[]")
    completion_snapshot = db.Column(db.Text, nullable=False, default="{}")
    capacity_snapshot = db.Column(db.Text, nullable=False, default="{}")
    drift_snapshot = db.Column(db.Text, nullable=False, default="{}")
    reschedule_suggestions = db.Column(db.Text, nullable=False, default="[]")
    last_drift_detected_at = db.Column(db.DateTime, nullable=True)
    drift_card_completed_at = db.Column(db.DateTime, nullable=True)
    reflection_note = db.Column(db.Text, nullable=True)
    risk_note = db.Column(db.Text, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "daily_ritual_runs",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )

    def _parse_json_array(self, value):
        try:
            parsed = json.loads(value or "[]")
        except (TypeError, ValueError):
            return []
        return parsed if isinstance(parsed, list) else []

    def _parse_json_object(self, value):
        try:
            parsed = json.loads(value or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @property
    def top3_task_ids(self):
        return [int(item) for item in self._parse_json_array(self.top3_task_ids_raw) if str(item).isdigit()]

    def set_top3_task_ids(self, task_ids):
        self.top3_task_ids_raw = json.dumps(task_ids or [], ensure_ascii=True)

    @property
    def committed_task_ids(self):
        return [int(item) for item in self._parse_json_array(self.committed_task_ids_raw) if str(item).isdigit()]

    def set_committed_task_ids(self, task_ids):
        self.committed_task_ids_raw = json.dumps(task_ids or [], ensure_ascii=True)

    @property
    def candidate_task_ids(self):
        return [int(item) for item in self._parse_json_array(self.candidate_task_ids_raw) if str(item).isdigit()]

    def set_candidate_task_ids(self, task_ids):
        self.candidate_task_ids_raw = json.dumps(task_ids or [], ensure_ascii=True)

    @property
    def tomorrow_candidate_task_ids(self):
        return [
            int(item) for item in self._parse_json_array(self.tomorrow_candidate_task_ids_raw) if str(item).isdigit()
        ]

    def set_tomorrow_candidate_task_ids(self, task_ids):
        self.tomorrow_candidate_task_ids_raw = json.dumps(task_ids or [], ensure_ascii=True)

    @property
    def tomorrow_top3_seed_task_ids(self):
        return [
            int(item) for item in self._parse_json_array(self.tomorrow_top3_seed_task_ids_raw) if str(item).isdigit()
        ]

    def set_tomorrow_top3_seed_task_ids(self, task_ids):
        self.tomorrow_top3_seed_task_ids_raw = json.dumps(task_ids or [], ensure_ascii=True)

    @property
    def parsed_carryover_snapshot(self):
        return self._parse_json_array(self.carryover_snapshot)

    def set_carryover_snapshot(self, payload):
        self.carryover_snapshot = json.dumps(payload or [], ensure_ascii=True)

    @property
    def parsed_completion_snapshot(self):
        return self._parse_json_object(self.completion_snapshot)

    def set_completion_snapshot(self, payload):
        self.completion_snapshot = json.dumps(payload or {}, ensure_ascii=True)

    @property
    def parsed_capacity_snapshot(self):
        return self._parse_json_object(self.capacity_snapshot)

    def set_capacity_snapshot(self, payload):
        self.capacity_snapshot = json.dumps(payload or {}, ensure_ascii=True)

    @property
    def parsed_drift_snapshot(self):
        return self._parse_json_object(self.drift_snapshot)

    def set_drift_snapshot(self, payload):
        self.drift_snapshot = json.dumps(payload or {}, ensure_ascii=True)

    @property
    def parsed_reschedule_suggestions(self):
        return self._parse_json_array(self.reschedule_suggestions)

    def set_reschedule_suggestions(self, payload):
        self.reschedule_suggestions = json.dumps(payload or [], ensure_ascii=True)

    def to_dict(self, include_decisions=False):
        payload = {
            "id": self.id,
            "plan_date": self.plan_date.isoformat() if self.plan_date else None,
            "mode": self.mode,
            "status": self.status,
            "summary": self.summary,
            "top3_task_ids": self.top3_task_ids,
            "committed_task_ids": self.committed_task_ids,
            "candidate_task_ids": self.candidate_task_ids,
            "tomorrow_candidate_task_ids": self.tomorrow_candidate_task_ids,
            "tomorrow_top3_seed_task_ids": self.tomorrow_top3_seed_task_ids,
            "carryover_snapshot": self.parsed_carryover_snapshot,
            "completion_snapshot": self.parsed_completion_snapshot,
            "capacity_snapshot": self.parsed_capacity_snapshot,
            "drift_snapshot": self.parsed_drift_snapshot,
            "reschedule_suggestions": self.parsed_reschedule_suggestions,
            "last_drift_detected_at": serialize_datetime(self.last_drift_detected_at),
            "drift_card_completed_at": serialize_datetime(self.drift_card_completed_at),
            "reflection_note": self.reflection_note,
            "risk_note": self.risk_note,
            "completed_at": serialize_datetime(self.completed_at),
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if include_decisions:
            payload["decisions"] = [item.to_dict() for item in self.decisions]
        return payload
