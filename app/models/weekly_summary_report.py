from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class WeeklySummaryReport(TimestampMixin, db.Model):
    __tablename__ = "weekly_summary_reports"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "start_at",
            "end_at",
            name="uq_weekly_summary_report_user_window",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    start_at = db.Column(db.DateTime, nullable=False, index=True)
    end_at = db.Column(db.DateTime, nullable=False, index=True)
    summary = db.Column(db.Text, nullable=False)
    html_summary = db.Column(db.Text, nullable=False, default="")
    model_name = db.Column(db.String(120), nullable=False)
    task_count = db.Column(db.Integer, nullable=False, default=0)
    prompt_tokens = db.Column(db.Integer, nullable=False, default=0)
    completion_tokens = db.Column(db.Integer, nullable=False, default=0)
    total_tokens = db.Column(db.Integer, nullable=False, default=0)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "weekly_summary_reports",
            lazy=True,
            cascade="all, delete-orphan",
        ),
        lazy=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "start_at": serialize_datetime(self.start_at),
            "end_at": serialize_datetime(self.end_at),
            "summary": self.summary,
            "html_summary": self.html_summary,
            "model_name": self.model_name,
            "task_count": self.task_count,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
            "already_exists": True,
        }
