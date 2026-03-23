from app.extensions import db
from app.models.mixins import TimestampMixin


class SubTask(TimestampMixin, db.Model):
    __tablename__ = "subtasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20),
                       nullable=False,
                       default="pending",
                       index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0, index=True)
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)
    task_id = db.Column(db.Integer,
                        db.ForeignKey("tasks.id"),
                        nullable=False,
                        index=True)

    parent_task = db.relationship("Task", back_populates="subtasks")

    def to_dict(self):
        return {
            "id":
            self.id,
            "title":
            self.title,
            "status":
            self.status,
            "completed_at":
            self.completed_at.isoformat() + "Z" if self.completed_at else None,
            "sort_order":
            self.sort_order,
            "user_id":
            self.user_id,
            "task_id":
            self.task_id,
            "created_at":
            self.created_at.isoformat() + "Z",
            "updated_at":
            self.updated_at.isoformat() + "Z",
        }
