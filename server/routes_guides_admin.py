from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from auth_utils import get_current_user, roles_required
from extensions import db
from http_utils import (
    error_response,
    get_json_object,
    is_safe_http_url,
    parse_int_field,
)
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
    guide_type = (request.args.get("guide_type") or "").strip().lower()[:48]

    stmt = (
        select(GuidePost)
        .options(selectinload(GuidePost.author), selectinload(GuidePost.destination))
        .where(GuidePost.status == "published")
    )
    if dest_id_raw:
        dest_id, id_err = parse_int_field(dest_id_raw, "destination_id", min_value=1)
        if id_err is not None:
            return id_err
        stmt = stmt.where(GuidePost.destination_id == dest_id)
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
        return error_response(401, "Unauthorized", "User not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    raw_dest_id = payload.get("destination_id")
    raw_title = payload.get("title")
    raw_type = payload.get("guide_type")
    raw_content = payload.get("content")

    title = raw_title.strip() if isinstance(raw_title, str) else ""
    guide_type = (
        raw_type.strip().lower()
        if isinstance(raw_type, str) and raw_type.strip()
        else "itinerary"
    )
    content = raw_content.strip() if isinstance(raw_content, str) else ""

    if raw_dest_id is None or raw_dest_id == "" or not title or not content:
        return error_response(
            400, "Bad Request", "destination_id, title, and content are required."
        )
    if len(title) > 180:
        return error_response(400, "Bad Request", "title must be at most 180 characters.")
    if len(guide_type) > 48:
        return error_response(
            400, "Bad Request", "guide_type must be at most 48 characters."
        )
    if len(content) > 10000:
        return error_response(
            400, "Bad Request", "content must be at most 10000 characters."
        )

    destination_id, id_err = parse_int_field(raw_dest_id, "destination_id", min_value=1)
    if id_err is not None:
        return id_err

    dest = db.session.get(Destination, destination_id)
    if dest is None:
        return error_response(404, "Not Found", "Destination not found.")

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


@guides_admin_bp.get("/guides/mine")
@jwt_required()
def list_my_guides():
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    stmt = (
        select(GuidePost)
        .options(selectinload(GuidePost.author), selectinload(GuidePost.destination))
        .where(GuidePost.author_id == user.id)
        .order_by(GuidePost.id.desc())
    )
    posts = db.session.scalars(stmt).all()
    return (
        jsonify({"data": [_serialize_guide(p) for p in posts], "count": len(posts)}),
        200,
    )


@guides_admin_bp.patch("/guides/<int:guide_id>")
@jwt_required()
def update_guide(guide_id: int):
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    post = db.session.get(GuidePost, guide_id)
    if post is None:
        return error_response(404, "Not Found", "Guide post not found.")

    is_admin = user.role == "admin"
    if not is_admin and post.author_id != user.id:
        return error_response(
            403, "Forbidden", "Only the author or an admin can edit this guide."
        )

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    if "title" in payload and payload["title"] is not None:
        if not isinstance(payload["title"], str) or not payload["title"].strip():
            return error_response(400, "Bad Request", "title cannot be empty.")
        cleaned_title = payload["title"].strip()
        if len(cleaned_title) > 180:
            return error_response(
                400, "Bad Request", "title must be at most 180 characters."
            )
        post.title = cleaned_title
    if "guide_type" in payload and payload["guide_type"] is not None:
        if not isinstance(payload["guide_type"], str) or not payload["guide_type"].strip():
            return error_response(400, "Bad Request", "guide_type cannot be empty.")
        cleaned_type = payload["guide_type"].strip().lower()
        if len(cleaned_type) > 48:
            return error_response(
                400, "Bad Request", "guide_type must be at most 48 characters."
            )
        post.guide_type = cleaned_type
    if "content" in payload and payload["content"] is not None:
        if not isinstance(payload["content"], str) or not payload["content"].strip():
            return error_response(400, "Bad Request", "content cannot be empty.")
        cleaned_content = payload["content"].strip()
        if len(cleaned_content) > 10000:
            return error_response(
                400, "Bad Request", "content must be at most 10000 characters."
            )
        post.content = cleaned_content
    if "status" in payload and is_admin:
        if not isinstance(payload["status"], str):
            return error_response(400, "Bad Request", "Invalid guide status.")
        next_status = payload["status"].strip().lower()
        if next_status not in VALID_GUIDE_STATUSES:
            return error_response(400, "Bad Request", "Invalid guide status.")
        post.status = next_status

    db.session.commit()
    return jsonify({"data": _serialize_guide(post)}), 200


@guides_admin_bp.delete("/guides/<int:guide_id>")
@jwt_required()
def delete_guide(guide_id: int):
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    post = db.session.get(GuidePost, guide_id)
    if post is None:
        return error_response(404, "Not Found", "Guide post not found.")

    if user.role != "admin" and post.author_id != user.id:
        return error_response(
            403, "Forbidden", "Only the author or an admin can delete this guide."
        )

    db.session.delete(post)
    db.session.commit()
    return jsonify({"deleted": True, "id": guide_id}), 200


@guides_admin_bp.post("/destinations/<int:destination_id>/ratings")
@jwt_required()
def upsert_destination_rating(destination_id: int):
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    dest = db.session.get(Destination, destination_id)
    if dest is None:
        return error_response(404, "Not Found", "Destination not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    score, score_err = parse_int_field(
        payload.get("score"), "score", min_value=1, max_value=5
    )
    if score_err is not None:
        return score_err

    raw_comment = payload.get("comment")
    if raw_comment is not None and not isinstance(raw_comment, str):
        return error_response(400, "Bad Request", "comment must be a string.")
    comment = raw_comment.strip() if isinstance(raw_comment, str) else ""
    if len(comment) > 2000:
        return error_response(
            400, "Bad Request", "comment must be at most 2000 characters."
        )
    comment_val = comment or None

    existing = db.session.scalar(
        select(DestinationRating).where(
            DestinationRating.user_id == user.id,
            DestinationRating.destination_id == dest.id,
        )
    )
    if existing is not None:
        existing.score = score
        existing.comment = comment_val
        rating_obj = existing
        status_code = 200
    else:
        rating_obj = DestinationRating(
            user_id=user.id,
            destination_id=dest.id,
            score=score,
            comment=comment_val,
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


@guides_admin_bp.get("/destinations/<int:destination_id>/ratings")
def list_destination_ratings(destination_id: int):
    dest = db.session.get(Destination, destination_id)
    if dest is None:
        return error_response(404, "Not Found", "Destination not found.")

    ratings = db.session.scalars(
        select(DestinationRating)
        .options(selectinload(DestinationRating.user))
        .where(DestinationRating.destination_id == dest.id)
        .order_by(DestinationRating.id.desc())
        .limit(20)
    ).all()
    return (
        jsonify(
            {
                "data": [
                    {
                        "id": r.id,
                        "destination_id": r.destination_id,
                        "author_name": r.user.full_name if r.user else None,
                        "score": r.score,
                        "comment": r.comment,
                        "created_at": (
                            r.created_at.isoformat() if r.created_at else None
                        ),
                    }
                    for r in ratings
                ],
                "summary": _rating_summary(dest.id),
            }
        ),
        200,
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
        return error_response(404, "Not Found", "Guide post not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    raw_decision = payload.get("status")
    decision = raw_decision.strip().lower() if isinstance(raw_decision, str) else ""
    if decision not in VALID_GUIDE_STATUSES:
        return error_response(
            400,
            "Bad Request",
            "status must be 'published', 'rejected', or 'pending'.",
        )

    post.status = decision
    db.session.commit()
    return jsonify({"data": _serialize_guide(post)}), 200


@guides_admin_bp.get("/admin/fees")
@roles_required("admin")
def admin_list_fees():
    status_filter = (request.args.get("verification_status") or "").strip().lower()
    dest_id_raw = request.args.get("destination_id")

    stmt = select(Fee).options(selectinload(Fee.destination))
    if status_filter:
        stmt = stmt.where(func.lower(Fee.verification_status) == status_filter)
    if dest_id_raw:
        dest_id, id_err = parse_int_field(dest_id_raw, "destination_id", min_value=1)
        if id_err is not None:
            return id_err
        stmt = stmt.where(Fee.destination_id == dest_id)

    fees = db.session.scalars(
        stmt.order_by(Fee.verification_status.desc(), Fee.id.asc()).limit(100)
    ).all()
    return (
        jsonify(
            {
                "data": [
                    {
                        "id": f.id,
                        "destination_id": f.destination_id,
                        "destination_name": (
                            f.destination.name if f.destination else None
                        ),
                        "visitor_category": f.visitor_category,
                        "age_group": f.age_group,
                        "season_tier": f.season_tier,
                        "amount": str(f.amount) if f.amount is not None else None,
                        "currency": f.currency,
                        "verification_status": f.verification_status,
                        "source_url": f.source_url,
                        "verified_at": f.verified_at,
                    }
                    for f in fees
                ],
                "count": len(fees),
            }
        ),
        200,
    )


@guides_admin_bp.patch("/admin/fees/<int:fee_id>/verify")
@roles_required("admin")
def admin_verify_fee(fee_id: int):
    fee = db.session.get(Fee, fee_id)
    if fee is None:
        return error_response(404, "Not Found", "Fee not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    raw_status = payload.get("verification_status")
    if raw_status is None:
        status = "verified"
    elif isinstance(raw_status, str):
        status = raw_status.strip().lower()
    else:
        status = ""

    if status not in ("verified", "unverified"):
        return error_response(
            400,
            "Bad Request",
            "verification_status must be 'verified' or 'unverified'.",
        )

    if "source_url" in payload:
        raw_url = payload["source_url"]
        if raw_url is None or (isinstance(raw_url, str) and not raw_url.strip()):
            fee.source_url = None
        elif isinstance(raw_url, str):
            cleaned_url = raw_url.strip()
            if len(cleaned_url) > 500 or not is_safe_http_url(cleaned_url):
                return error_response(
                    400,
                    "Bad Request",
                    "source_url must be a valid http or https URL (max 500 chars).",
                )
            fee.source_url = cleaned_url
        else:
            return error_response(400, "Bad Request", "Invalid source_url.")

    fee.verification_status = status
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
