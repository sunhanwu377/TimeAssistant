import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class NotificationConfig(TimestampMixin, db.Model):
    __tablename__ = "notification_configs"
    __table_args__ = (db.UniqueConstraint("user_id",
                                          "provider",
                                          name="uq_notification_config"), )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    config_raw = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)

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
        def _mask_value(key, value):
            if value is None:
                return value
            if key in {"password", "token", "webhook_url", "device_key", "api_key", "app_secret", "client_secret"}:
                return "***" + str(value)[-4:]
            return value

        masked_config = {}
        for key, value in (self.config or {}).items():
            masked_config[key] = _mask_value(key, value)

        return {
            "id": self.id,
            "provider": self.provider,
            "enabled": self.enabled,
            "config": masked_config,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
