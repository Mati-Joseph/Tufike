from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from auth_utils import get_current_user, roles_required
from extensions import db
from models import VALID_GUIDE_STATUSES, Destination, DestinationRating, Fee, GuidePost

guides_admin_bp = Blueprint("guides_admin", __name__, url_prefix="/api/v1")


def _serialize_guide(post: GuidePost) -> dict:
    return {
        "id": post.id,
        "author_id": post.author_id,
        "author_name": post.author.full_name if post.author else None,
        "destination_id": post.destination_id,
        "destination_name": post.destination.name if post.destination else None,
        "title": post.title,
        "guide_type": post.guide_type,
        "content": post.content,
        "status": post.status,
        "created_at": post.created_at.isoformat() if post.created_at else None,
        "updated_at": post.updated_at.isoformat() if post.updated_at else None,
    }


def _rating_summary(destination_id: int) -> dict:
    avg_val, count_val = db.session.execute(
        select(
            func.avg(DestinationRating.score), func.count(DestinationRating.id)
        ).where(DestinationRating.destination_id == destination_id)
    ).one()
    count = int(count_val or 0)
    avg = round(float(avg_val), 2) if avg_val is not None and count > 0 else None
    return {"rating_avg": avg, "rating_count": count}


@guides_admin_bp.get("/guides")
def list_published_guides():
    dest_id_raw = request.args.get("destination_id")
    guide_type = (request.args.get("guide_type") or "").strip().lower()

    stmt = (
        select(GuidePost)
        .options(selectinload(GuidePost.author), selectinload(GuidePost.destination))
        .where(GuidePost.status == "published")
    )
    if dest_id_raw:
        try:
            stmt = stmt.where(GuidePost.destination_id == int(dest_id_raw))
        except ValueError:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": "Invalid destination_id.",
                        }
                    }
                ),
                400,
            )
    if guide_type:
        stmt = stmt.where(func.lower(GuidePost.guide_type) == guide_type)

    posts = db.session.scalars(stmt.order_by(GuidePost.id.desc())).all()
    return (
        jsonify({"data": [_serialize_guide(p) for p in posts], "count": len(posts)}),
        200,
    )


@guides_admin_bp.post("/guides")
@jwt_required()
def create_guide():
    user = get_current_user()
    if user is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 401,
                        "name": "Unauthorized",
                        "message": "User not found.",
                    }
                }
            ),
            401,
        )

    payload = request.get_json(silent=True) or {}
    raw_dest_id = payload.get("destination_id")
    title = (payload.get("title") or "").strip()
    guide_type = (payload.get("guide_type") or "itinerary").strip().lower()
    content = (payload.get("content") or "").strip()

    if raw_dest_id is None or raw_dest_id == "" or not title or not content:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "destination_id, title, and content are required.",
                    }
                }
            ),
            400,
        )

    try:
        destination_id = int(raw_dest_id)
    except (TypeError, ValueError):
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "Invalid destination_id.",
                    }
                }
            ),
            400,
        )

    dest = db.session.get(Destination, destination_id)
    if dest is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Destination not found.",
                    }
                }
            ),
            404,
        )

    post = GuidePost(
        author_id=user.id,
        destination_id=dest.id,
        title=title,
        guide_type=guide_type,
        content=content,
        status="pending",
    )
    db.session.add(post)
    db.session.commit()
    return jsonify({"data": _serialize_guide(post)}), 201


@guides_admin_bp.patch("/guides/<int:guide_id>")
@jwt_required()
def update_guide(guide_id: int):
    user = get_current_user()
    if user is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 401,
                        "name": "Unauthorized",
                        "message": "User not found.",
                    }
                }
            ),
            401,
        )

    post = db.session.get(GuidePost, guide_id)
    if post is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Guide post not found.",
                    }
                }
            ),
            404,
        )

    is_admin = user.role == "admin"
    if not is_admin and post.author_id != user.id:
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only the author or an admin can edit this guide.",
                    }
                }
            ),
            403,
        )

    payload = request.get_json(silent=True) or {}
    if "title" in payload and payload["title"] is not None:
        cleaned_title = str(payload["title"]).strip()
        if not cleaned_title:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": "title cannot be empty.",
                        }
                    }
                ),
                400,
            )
        post.title = cleaned_title
    if "guide_type" in payload and payload["guide_type"] is not None:
        post.guide_type = str(payload["guide_type"]).strip().lower()
    if "content" in payload and payload["content"] is not None:
        cleaned_content = str(payload["content"]).strip()
        if not cleaned_content:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": "content cannot be empty.",
                        }
                    }
                ),
                400,
            )
        post.content = cleaned_content
    if "status" in payload and is_admin:
        next_status = str(payload["status"]).strip().lower()
        if next_status not in VALID_GUIDE_STATUSES:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": "Invalid guide status.",
                        }
                    }
                ),
                400,
            )
        post.status = next_status

    db.session.commit()
    return jsonify({"data": _serialize_guide(post)}), 200


@guides_admin_bp.delete("/guides/<int:guide_id>")
@jwt_required()
def delete_guide(guide_id: int):
    user = get_current_user()
    if user is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 401,
                        "name": "Unauthorized",
                        "message": "User not found.",
                    }
                }
            ),
            401,
        )

    post = db.session.get(GuidePost, guide_id)
    if post is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Guide post not found.",
                    }
                }
            ),
            404,
        )

    if user.role != "admin" and post.author_id != user.id:
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only the author or an admin can delete this guide.",
                    }
                }
            ),
            403,
        )

    db.session.delete(post)
    db.session.commit()
    return jsonify({"deleted": True, "id": guide_id}), 200


@guides_admin_bp.post("/destinations/<int:destination_id>/ratings")
@jwt_required()
def upsert_destination_rating(destination_id: int):
    user = get_current_user()
    if user is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 401,
                        "name": "Unauthorized",
                        "message": "User not found.",
                    }
                }
            ),
            401,
        )

    dest = db.session.get(Destination, destination_id)
    if dest is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Destination not found.",
                    }
                }
            ),
            404,
        )

    payload = request.get_json(silent=True) or {}
    try:
        score = int(payload.get("score"))
    except (TypeError, ValueError):
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "score must be an integer between 1 and 5.",
                    }
                }
            ),
            400,
        )

    if score < 1 or score > 5:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "score must be between 1 and 5.",
                    }
                }
            ),
            400,
        )

    comment = (payload.get("comment") or "").strip() or None

    existing = db.session.scalar(
        select(DestinationRating).where(
            DestinationRating.user_id == user.id,
            DestinationRating.destination_id == dest.id,
        )
    )
    if existing is not None:
        existing.score = score
        existing.comment = comment
        rating_obj = existing
        status_code = 200
    else:
        rating_obj = DestinationRating(
            user_id=user.id,
            destination_id=dest.id,
            score=score,
            comment=comment,
        )
        db.session.add(rating_obj)
        status_code = 201

    db.session.commit()
    summary = _rating_summary(dest.id)

    return (
        jsonify(
            {
                "data": {
                    "id": rating_obj.id,
                    "destination_id": dest.id,
                    "user_id": user.id,
                    "score": rating_obj.score,
                    "comment": rating_obj.comment,
                },
                "summary": summary,
            }
        ),
        status_code,
    )


@guides_admin_bp.get("/admin/guides")
@roles_required("admin")
def admin_list_guides():
    status_filter = (request.args.get("status") or "").strip().lower()
    stmt = select(GuidePost).options(
        selectinload(GuidePost.author), selectinload(GuidePost.destination)
    )
    if status_filter:
        stmt = stmt.where(func.lower(GuidePost.status) == status_filter)
    posts = db.session.scalars(stmt.order_by(GuidePost.id.desc())).all()
    return (
        jsonify({"data": [_serialize_guide(p) for p in posts], "count": len(posts)}),
        200,
    )


@guides_admin_bp.patch("/admin/guides/<int:guide_id>/moderate")
@roles_required("admin")
def admin_moderate_guide(guide_id: int):
    post = db.session.get(GuidePost, guide_id)
    if post is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Guide post not found.",
                    }
                }
            ),
            404,
        )

    payload = request.get_json(silent=True) or {}
    decision = (payload.get("status") or "").strip().lower()
    if decision not in ("published", "rejected", "pending"):
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "status must be 'published', 'rejected', or 'pending'.",
                    }
                }
            ),
            400,
        )

    post.status = decision
    db.session.commit()
    return jsonify({"data": _serialize_guide(post)}), 200


@guides_admin_bp.patch("/admin/fees/<int:fee_id>/verify")
@roles_required("admin")
def admin_verify_fee(fee_id: int):
    fee = db.session.get(Fee, fee_id)
    if fee is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Fee not found.",
                    }
                }
            ),
            404,
        )

    payload = request.get_json(silent=True) or {}
    status = (payload.get("verification_status") or "verified").strip().lower()
    if status not in ("verified", "unverified"):
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "verification_status must be 'verified' or 'unverified'.",
                    }
                }
            ),
            400,
        )

    fee.verification_status = status
    if "source_url" in payload and payload["source_url"] is not None:
        fee.source_url = str(payload["source_url"]).strip() or None
    if hasattr(fee, "verified_at"):
        fee.verified_at = (
            datetime.now(timezone.utc).isoformat() if status == "verified" else None
        )

    db.session.commit()
    raw_verified = getattr(fee, "verified_at", None)
    formatted_verified = (
        raw_verified.isoformat()
        if hasattr(raw_verified, "isoformat")
        else raw_verified
    )
    return (
        jsonify(
            {
                "data": {
                    "id": fee.id,
                    "destination_id": fee.destination_id,
                    "verification_status": fee.verification_status,
                    "source_url": fee.source_url,
                    "verified_at": formatted_verified,
                }
            }
        ),
        200,
    )
