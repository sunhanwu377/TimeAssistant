from sqlalchemy import func

from app.extensions import db
from app.models import Tag, Task


def ensure_user_tags(user_id, tag_names):
    """Create missing user tags referenced by incoming task payloads."""
    if not tag_names:
        return

    existing_tags = {
        tag.name
        for tag in Tag.query.filter(
            Tag.user_id == user_id,
            Tag.name.in_(tag_names),
        ).all()
    }

    for tag_name in tag_names:
        if tag_name not in existing_tags:
            db.session.add(Tag(name=tag_name, user_id=user_id))


def next_sort_order(user_id, list_id):
    """Return the next list-local sort order value for a user task."""
    current_max = (
        db.session.query(func.max(Task.sort_order))
        .filter_by(user_id=user_id, list_id=list_id)
        .scalar()
    )
    return 0 if current_max is None else current_max + 1
