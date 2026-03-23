from app.common.time import serialize_datetime
from app.extensions import db
from app.models.mixins import TimestampMixin


class Tag(TimestampMixin, db.Model):
    __tablename__ = "tags"
    __table_args__ = (db.UniqueConstraint("user_id",
                                          "name",
                                          name="uq_user_tag"), )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, index=True)
    color = db.Column(db.String(20), nullable=True)
    user_id = db.Column(db.Integer,
                        db.ForeignKey("users.id"),
                        nullable=False,
                        index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "user_id": self.user_id,
            "created_at": serialize_datetime(self.created_at),
            "updated_at": serialize_datetime(self.updated_at),
        }
