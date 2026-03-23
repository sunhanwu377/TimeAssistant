from flask import Blueprint, g, jsonify, request

from app.common.auth import jwt_required
from app.extensions import db
from app.models import Tag
from app.services.tasks.helpers import get_tag_color

tags_bp = Blueprint("tags", __name__)


def normalize_tag_name(name):
    return name.strip().lower()


@tags_bp.route("/tags", methods=["GET"])
@jwt_required
def list_tags():
    keyword = request.args.get("q")
    query = Tag.query.filter_by(user_id=g.current_user.id)
    if keyword:
        like_pattern = "%" + keyword.strip().lower() + "%"
        query = query.filter(Tag.name.ilike(like_pattern))
    tags = query.order_by(Tag.name.asc()).all()
    updated = False
    for tag in tags:
        if not tag.color:
            tag.color = get_tag_color(tag.name)
            updated = True
    if updated:
        db.session.commit()
    return jsonify([tag.to_dict() for tag in tags])


@tags_bp.route("/tags", methods=["POST"])
@jwt_required
def create_tag():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    if not name or not name.strip():
        return jsonify({"message": "name is required"}), 400

    normalized_name = normalize_tag_name(name)
    tag = Tag.query.filter_by(user_id=g.current_user.id,
                              name=normalized_name).first()
    if tag is not None:
        return jsonify(tag.to_dict()), 200

    tag = Tag(
        name=normalized_name,
        color=payload.get("color") or get_tag_color(normalized_name),
        user_id=g.current_user.id,
    )
    db.session.add(tag)
    db.session.commit()
    return jsonify(tag.to_dict()), 201
