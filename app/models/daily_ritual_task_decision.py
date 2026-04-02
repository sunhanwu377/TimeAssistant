from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class DailyRitualTaskDecision(TimestampMixin, db.Model):
    __tablename__ = "daily_ritual_task_decisions"

    id = db.Column(db.Integer, primary_key=True)
    decision_type = db.Column(db.String(20), nullable=False, index=True)
    target_date = db.Column(db.Date, nullable=True, index=True)
    note = db.Column(db.Text, nullable=True)
    ritual_run_id = db.Column(
        db.Integer,
        db.ForeignKey("daily_ritual_runs.id"),
        nullable=False,
        index=True,
    )
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id"),
        nullable=False,
        index=True,
    )

    ritual_run = db.relationship(
        "DailyRitualRun",
        backref=db.backref(
            "decisions",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )
    task = db.relationship("Task", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "decision_type": self.decision_type,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "note": self.note,
            "ritual_run_id": self.ritual_run_id,
            "task_id": self.task_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
