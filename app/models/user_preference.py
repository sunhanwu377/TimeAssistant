import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class UserPreference(TimestampMixin, db.Model):
    __tablename__ = "user_preferences"
    __table_args__ = (
        db.UniqueConstraint("user_id", name="uq_user_preference_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    learning_enabled = db.Column(db.Boolean, nullable=False, default=False)
    preference_raw = db.Column(db.Text, nullable=False, default="{}")
    last_learning_summary = db.Column(db.Text, nullable=True)
    last_learned_at = db.Column(db.DateTime, nullable=True)
    onboarding_completed = db.Column(db.Boolean, nullable=False, default=False)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    @property
    def preference(self):
        try:
            parsed = json.loads(self.preference_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_preference(self, payload):
        self.preference_raw = json.dumps(payload or {}, ensure_ascii=True)

    def to_dict(self):
        return {
            "id": self.id,
            "learning_enabled": self.learning_enabled,
            "preference": self.preference,
            "last_learning_summary": self.last_learning_summary,
            "last_learned_at": serialize_datetime(self.last_learned_at),
            "onboarding_completed": self.onboarding_completed,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
