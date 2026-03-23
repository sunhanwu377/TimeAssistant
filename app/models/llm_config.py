import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class LLMConfig(TimestampMixin, db.Model):
    """User-scoped configuration for one LLM provider."""

    __tablename__ = "llm_configs"
    __table_args__ = (
        db.UniqueConstraint("user_id", name="uq_llm_config_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(
        db.String(50), nullable=False, default="openai_compatible"
    )
    model_name = db.Column(db.String(120), nullable=False)
    api_base = db.Column(db.String(255), nullable=False)
    api_key = db.Column(db.String(255), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    config_raw = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    @property
    def config(self):
        try:
            parsed = json.loads(self.config_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_config(self, config):
        self.config_raw = json.dumps(config or {}, ensure_ascii=True)

    def to_dict(self):
        return {
            "id": self.id,
            "provider": self.provider,
            "model_name": self.model_name,
            "api_base": self.api_base,
            "enabled": self.enabled,
            "has_api_key": bool(self.api_key),
            "config": self.config,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
