from app.common.time import serialize_datetime
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.mixins import TimestampMixin


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80),
                         unique=True,
                         nullable=False,
                         index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    lists = db.relationship("TaskList",
                            backref="user",
                            lazy=True,
                            cascade="all, delete-orphan")
    tasks = db.relationship("Task",
                            backref="user",
                            lazy=True,
                            cascade="all, delete-orphan")
    notification_configs = db.relationship("NotificationConfig",
                                           backref="user",
                                           lazy=True,
                                           cascade="all, delete-orphan")
    llm_config = db.relationship("LLMConfig",
                                 backref="user",
                                 lazy=True,
                                 uselist=False,
                                 cascade="all, delete-orphan")
    task_sources = db.relationship("TaskSource",
                                   backref="user",
                                   lazy=True,
                                   cascade="all, delete-orphan")
    webhook_configs = db.relationship("WebhookConfig",
                                      backref="user",
                                      lazy=True,
                                      cascade="all, delete-orphan")
    tags = db.relationship("Tag",
                           backref="user",
                           lazy=True,
                           cascade="all, delete-orphan")
    list_groups = db.relationship("ListGroup",
                                  backref="user",
                                  lazy=True,
                                  cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": serialize_datetime(self.created_at),
        }
