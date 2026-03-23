from app.extensions import db
from app.common.time import utc_now


class TimestampMixin(object):
    created_at = db.Column(db.DateTime,
                           default=utc_now,
                           nullable=False)
    updated_at = db.Column(db.DateTime,
                           default=utc_now,
                           onupdate=utc_now,
                           nullable=False)
