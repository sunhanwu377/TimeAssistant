from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class ListGroup(TimestampMixin, db.Model):
    __tablename__ = "list_groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    is_pinned = db.Column(db.Boolean, nullable=False, default=False)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    lists = db.relationship(
        "TaskList",
        backref="list_group",
        lazy=True,
    )

    def to_dict(self, include_counts=False):
        payload = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "is_pinned": self.is_pinned,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if include_counts:
            task_count = sum(len(task_list.tasks) for task_list in self.lists)
            completed_task_count = sum(
                len([task for task in task_list.tasks if task.status == "completed"])
                for task_list in self.lists
            )
            payload["list_count"] = len(self.lists)
            payload["task_count"] = task_count
            payload["completed_task_count"] = completed_task_count
            payload["pending_task_count"] = task_count - completed_task_count
            payload["completion_rate"] = (
                round(float(completed_task_count) / float(task_count), 4)
                if task_count
                else 0.0
            )
        return payload
