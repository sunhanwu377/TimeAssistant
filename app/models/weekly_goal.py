from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class WeeklyGoal(TimestampMixin, db.Model):
    __tablename__ = "weekly_goals"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0, index=True)
    week_start_date = db.Column(db.Date, nullable=False, index=True)
    week_end_date = db.Column(db.Date, nullable=False, index=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    tasks = db.relationship(
        "Task",
        backref="weekly_goal",
        lazy=True,
    )

    def to_dict(self, include_counts=False, include_tasks=False):
        payload = {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "sort_order": self.sort_order,
            "week_start_date": self.week_start_date.isoformat(),
            "week_end_date": self.week_end_date.isoformat(),
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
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
        if include_tasks:
            payload["tasks"] = [task.to_dict() for task in self.tasks]
        return payload
