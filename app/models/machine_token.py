import hashlib
import json
import secrets

from app.extensions import db
from app.models.mixins import TimestampMixin


class MachineToken(TimestampMixin, db.Model):
    __tablename__ = "machine_tokens"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    scopes_raw = db.Column(db.Text, nullable=False, default="[]")
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    last_used_at = db.Column(db.DateTime, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    @property
    def scopes(self):
        try:
            parsed = json.loads(self.scopes_raw or "[]")
        except (TypeError, ValueError):
            return []
        return [item for item in parsed if isinstance(item, str)]

    def set_scopes(self, scopes):
        cleaned = []
        seen = set()
        for item in scopes or []:
            if not isinstance(item, str):
                continue
            value = item.strip()
            if not value or value in seen:
                continue
            cleaned.append(value)
            seen.add(value)
        self.scopes_raw = json.dumps(cleaned, ensure_ascii=True)

    @staticmethod
    def hash_token(token_text):
        return hashlib.sha256(token_text.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, user_id, name, scopes, expires_at=None):
        token_text = secrets.token_urlsafe(32)
        token = cls(
            user_id=user_id,
            name=name,
            token_hash=cls.hash_token(token_text),
            expires_at=expires_at,
            status="active",
        )
        token.set_scopes(scopes)
        return token_text, token
