from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy import func, select

from auth_utils import get_current_user, hash_password, roles_required, verify_password
from extensions import db, limiter
from models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def register():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    full_name = (payload.get("full_name") or "").strip()
    password = payload.get("password") or ""
    privacy_consent = bool(payload.get("privacy_consent"))

    if not email or "@" not in email:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "A valid email address is required.",
                    }
                }
            ),
            400,
        )
    if not full_name:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "Full name is required.",
                    }
                }
            ),
            400,
        )
    if len(password) < 8:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "Password must be at least 8 characters.",
                    }
                }
            ),
            400,
        )
    if not privacy_consent:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "You must accept the privacy policy to register.",
                    }
                }
            ),
            400,
        )

    existing = db.session.scalar(select(User).where(func.lower(User.email) == email))
    if existing is not None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 409,
                        "name": "Conflict",
                        "message": "An account with that email already exists.",
                    }
                }
            ),
            409,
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
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "Email and password are required.",
                    }
                }
            ),
            400,
        )

    user = db.session.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(password, user.password_hash):
        return (
            jsonify(
                {
                    "error": {
                        "code": 401,
                        "name": "Unauthorized",
                        "message": "Invalid email or password.",
                    }
                }
            ),
            401,
        )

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
