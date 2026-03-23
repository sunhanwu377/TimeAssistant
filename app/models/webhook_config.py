import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class WebhookConfig(TimestampMixin, db.Model):
    __tablename__ = "webhook_configs"
    __table_args__ = (
        db.UniqueConstraint("user_id", "provider", name="uq_webhook_config"),
        db.UniqueConstraint("endpoint_token",
                            name="uq_webhook_endpoint_token"),
    )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    endpoint_token = db.Column(db.String(128), nullable=False, index=True)
    list_id = db.Column(db.Integer,
                        db.ForeignKey("task_lists.id"),
                        nullable=False,
                        index=True)
    config_raw = db.Column(db.Text, nullable=False, default="{}")
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)

    task_list = db.relationship("TaskList",
                                backref="webhook_configs",
                                lazy=True)

    @property
    def config(self):
        try:
            parsed = json.loads(self.config_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_config(self, config):
        self.config_raw = json.dumps(config or {}, ensure_ascii=True)

    def to_dict(self, webhook_url=None):
        masked_config = {}
        for key, value in (self.config or {}).items():
            if key in {"token", "secret", "api_key"} and value:
                masked_config[key] = "***" + str(value)[-4:]
            else:
                masked_config[key] = value

        masked_token = "***" + self.endpoint_token[-6:] if self.endpoint_token else None
        payload = {
            "id": self.id,
            "provider": self.provider,
            "enabled": self.enabled,
            "endpoint_token": self.endpoint_token,
            "endpoint_token_masked": masked_token,
            "list_id": self.list_id,
            "config": masked_config,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if webhook_url is not None:
            payload["webhook_url"] = webhook_url
        return payload
