from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class TaskList(TimestampMixin, db.Model):
    __tablename__ = "task_lists"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)
    group_id = db.Column(
        db.Integer,
        db.ForeignKey("list_groups.id"),
        nullable=True,
        index=True,
    )

    tasks = db.relationship("Task",
                            backref="task_list",
                            lazy=True,
                            cascade="all, delete-orphan")

    def to_dict(self, include_counts=False):
        payload = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "user_id": self.user_id,
            "group_id": self.group_id,
            "group_name": self.list_group.name if self.list_group else None,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if include_counts:
            task_count = len(self.tasks)
            completed_task_count = len(
                [task for task in self.tasks if task.status == "completed"])
            payload["task_count"] = task_count
            payload["completed_task_count"] = completed_task_count
            payload["pending_task_count"] = task_count - completed_task_count
            payload["completion_rate"] = (round(
                float(completed_task_count) /
                float(task_count), 4) if task_count else 0.0)
        return payload
