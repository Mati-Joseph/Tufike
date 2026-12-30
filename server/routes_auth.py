from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy import delete, func, select, update

from auth_utils import get_current_user, hash_password, roles_required, verify_password
from extensions import db, limiter
from http_utils import error_response, get_json_object
from models import (
    DestinationRating,
    GuidePost,
    Invite,
    Trip,
    TripActivity,
    TripMember,
    TripPitstop,
    User,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


def _is_valid_email(email: str) -> bool:
    if not email or len(email) > 180 or any(ch.isspace() for ch in email):
        return False
    if email.count("@") != 1:
        return False
    local, domain = email.split("@", 1)
    return bool(local and domain and "." in domain and not domain.startswith("."))


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def register():
    payload, err = get_json_object()
    if err is not None:
        return err

    raw_email = payload.get("email")
    raw_name = payload.get("full_name")
    raw_password = payload.get("password")
    raw_consent = payload.get("privacy_consent")

    email = raw_email.strip().lower() if isinstance(raw_email, str) else ""
    full_name = raw_name.strip() if isinstance(raw_name, str) else ""
    password = raw_password if isinstance(raw_password, str) else ""
    privacy_consent = raw_consent is True

    if not _is_valid_email(email):
        return error_response(400, "Bad Request", "A valid email address is required.")
    if not full_name or len(full_name) > 140:
        return error_response(
            400, "Bad Request", "Full name is required (max 140 characters)."
        )
    if len(password) < 8:
        return error_response(
            400, "Bad Request", "Password must be at least 8 characters."
        )
    if len(password.encode("utf-8")) > 72:
        return error_response(
            400, "Bad Request", "Password must be at most 72 bytes."
        )
    if not privacy_consent:
        return error_response(
            400, "Bad Request", "You must accept the privacy policy to register."
        )

    existing = db.session.scalar(select(User).where(func.lower(User.email) == email))
    if existing is not None:
        return error_response(
            409, "Conflict", "An account with that email already exists."
        )

    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role="user",
        privacy_consent=True,
        consent_timestamp=datetime.now(timezone.utc),
    )
    db.session.add(user)
    db.session.commit()

    # JWT identity is always a string user.id
    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )

    return (
        jsonify(
            {
                "access_token": access_token,
                "user": user.to_safe_dict(),
            }
        ),
        201,
    )


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():
    payload, err = get_json_object()
    if err is not None:
        return err

    raw_email = payload.get("email")
    raw_password = payload.get("password")
    email = raw_email.strip().lower() if isinstance(raw_email, str) else ""
    password = raw_password if isinstance(raw_password, str) else ""

    if not email or not password:
        return error_response(400, "Bad Request", "Email and password are required.")

    user = db.session.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(password, user.password_hash):
        return error_response(401, "Unauthorized", "Invalid email or password.")

    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )

    return (
        jsonify(
            {
                "access_token": access_token,
                "user": user.to_safe_dict(),
            }
        ),
        200,
    )


@auth_bp.get("/me")
@jwt_required()
def me():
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
    return (
        jsonify({"user": user.to_safe_dict(), "identity": str(get_jwt_identity())}),
        200,
    )


@auth_bp.get("/admin-check")
@roles_required("admin")
def admin_check():
    user = get_current_user()
    return jsonify({"ok": True, "role": user.role, "user": user.to_safe_dict()}), 200


@auth_bp.delete("/account")
@jwt_required()
@limiter.limit("5 per minute")
def delete_account():
    payload, err = get_json_object()
    if err is not None:
        return err

    raw_password = payload.get("password")
    password = raw_password if isinstance(raw_password, str) else ""

    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")
    if not verify_password(password, user.password_hash):
        return error_response(401, "Unauthorized", "Incorrect password.")

    owned_trip_ids = list(
        db.session.scalars(select(Trip.id).where(Trip.owner_id == user.id))
    )
    if owned_trip_ids:
        db.session.execute(
            delete(TripPitstop).where(TripPitstop.trip_id.in_(owned_trip_ids))
        )
        db.session.execute(
            delete(TripActivity).where(TripActivity.trip_id.in_(owned_trip_ids))
        )
        db.session.execute(
            delete(Invite).where(Invite.trip_id.in_(owned_trip_ids))
        )
        db.session.execute(
            delete(TripMember).where(TripMember.trip_id.in_(owned_trip_ids))
        )
        db.session.execute(delete(Trip).where(Trip.id.in_(owned_trip_ids)))

    db.session.execute(delete(TripMember).where(TripMember.user_id == user.id))
    db.session.execute(
        delete(Invite).where(
            func.lower(Invite.email) == func.lower(user.email)
        )
    )
    db.session.execute(
        update(Invite)
        .where(Invite.accepted_by_user_id == user.id)
        .values(accepted_by_user_id=None)
    )
    db.session.execute(
        delete(GuidePost).where(GuidePost.author_id == user.id)
    )
    db.session.execute(
        delete(DestinationRating).where(DestinationRating.user_id == user.id)
    )
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Account deleted."}), 200
