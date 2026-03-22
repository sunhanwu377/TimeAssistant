from sqlalchemy import func

from app.extensions import db
from app.models import Tag, Task

TAG_COLOR_PALETTE = (
    "#e63946",
    "#ff7f11",
    "#ffb703",
    "#06d6a0",
    "#118ab2",
    "#4361ee",
    "#8338ec",
    "#ef476f",
    "#2a9d8f",
    "#f72585",
    "#d62828",
    "#f77f00",
    "#fcbf49",
    "#80ed99",
    "#00b4d8",
    "#3a86ff",
    "#6a4c93",
    "#ff4d6d",
    "#43aa8b",
    "#b5179e",
    "#e76f51",
    "#fb8500",
    "#ffd166",
    "#52b788",
    "#48cae4",
    "#577590",
    "#7b2cbf",
    "#ff006e",
    "#38a3a5",
    "#c77dff",
)


def get_tag_color(name):
    """Return a deterministic bright color for a tag name."""
    if not name:
        return TAG_COLOR_PALETTE[0]
    index = sum(ord(char) for char in name) % len(TAG_COLOR_PALETTE)
    return TAG_COLOR_PALETTE[index]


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
            db.session.add(
                Tag(
                    name=tag_name,
                    color=get_tag_color(tag_name),
                    user_id=user_id,
                ))


def next_sort_order(user_id, list_id):
    """Return the next list-local sort order value for a user task."""
    current_max = (
        db.session.query(func.max(Task.sort_order))
        .filter_by(user_id=user_id, list_id=list_id)
        .scalar()
    )
    return 0 if current_max is None else current_max + 1
