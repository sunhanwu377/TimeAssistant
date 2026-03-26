import json

from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class TaskSource(TimestampMixin, db.Model):
    __tablename__ = "task_sources"
    __table_args__ = (
        db.UniqueConstraint(
            "endpoint_token",
            name="uq_task_source_endpoint_token",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    provider = db.Column(db.String(50), nullable=False, index=True)
    source_type = db.Column(db.String(30), nullable=False, index=True)
    sync_mode = db.Column(db.String(30), nullable=False, default="import_only")
    enabled = db.Column(db.Boolean, nullable=False, default=True, index=True)
    endpoint_token = db.Column(db.String(128), nullable=True, index=True)
    list_id = db.Column(
        db.Integer,
        db.ForeignKey("task_lists.id"),
        nullable=False,
        index=True,
    )
    auth_config_raw = db.Column(db.Text, nullable=False, default="{}")
    sync_config_raw = db.Column(db.Text, nullable=False, default="{}")
    capabilities_raw = db.Column(db.Text, nullable=False, default="[]")
    last_synced_at = db.Column(db.DateTime, nullable=True)
    last_error = db.Column(db.Text, nullable=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    task_list = db.relationship("TaskList", backref="task_sources", lazy=True)

    @property
    def auth_config(self):
        try:
            parsed = json.loads(self.auth_config_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_auth_config(self, config):
        self.auth_config_raw = json.dumps(config or {}, ensure_ascii=True)

    @property
    def sync_config(self):
        try:
            parsed = json.loads(self.sync_config_raw or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def set_sync_config(self, config):
        self.sync_config_raw = json.dumps(config or {}, ensure_ascii=True)

    @property
    def capabilities(self):
        try:
            parsed = json.loads(self.capabilities_raw or "[]")
        except (TypeError, ValueError):
            return []
        return [item for item in parsed if isinstance(item, str)]

    def set_capabilities(self, capabilities):
        self.capabilities_raw = json.dumps(capabilities or [], ensure_ascii=True)

    @property
    def config(self):
        merged = dict(self.sync_config)
        for key, value in self.auth_config.items():
            if key not in merged:
                merged[key] = value
        return merged

    def to_dict(self, webhook_url=None):
        masked_auth_config = {}
        for key, value in self.auth_config.items():
            if key in {"token", "secret", "api_key", "password", "access_token"} and value:
                masked_auth_config[key] = "***" + str(value)[-4:]
            else:
                masked_auth_config[key] = value
        masked_config = dict(self.sync_config)
        for key, value in masked_auth_config.items():
            masked_config[key] = value

        masked_token = (
            "***" + self.endpoint_token[-6:]
            if self.endpoint_token
            else None
        )
        payload = {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "source_type": self.source_type,
            "sync_mode": self.sync_mode,
            "enabled": self.enabled,
            "endpoint_token": self.endpoint_token,
            "endpoint_token_masked": masked_token,
            "list_id": self.list_id,
            "auth_config": masked_auth_config,
            "sync_config": self.sync_config,
            "config": masked_config,
            "capabilities": self.capabilities,
            "last_synced_at": serialize_datetime(self.last_synced_at),
            "last_error": self.last_error,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
        if webhook_url is not None:
            payload["webhook_url"] = webhook_url
        return payload
