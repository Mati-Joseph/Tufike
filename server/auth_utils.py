from functools import wraps
from typing import Callable

import bcrypt
from flask import jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from extensions import db
from models import User


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    encoded = plain_password.encode("utf-8")
    if len(encoded) > 72:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except ValueError:
        return False


def get_current_user() -> User | None:
    raw_id = get_jwt_identity()
    if raw_id is None:
        return None
    try:
        user_id = int(str(raw_id))
    except ValueError:
        return None
    return db.session.get(User, user_id)


def roles_required(*allowed_roles: str) -> Callable:
    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if user is None:
                return (
                    jsonify(
                        {
                            "error": {
                                "code": 401,
                                "name": "Unauthorized",
                                "message": "User account not found.",
                            }
                        }
                    ),
                    401,
                )
            if user.role not in allowed_roles:
                return (
                    jsonify(
                        {
                            "error": {
                                "code": 403,
                                "name": "Forbidden",
                                "message": "Insufficient role permissions.",
                            }
                        }
                    ),
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def owner_or_roles_required(
    owner_id_getter: Callable[..., int | None], *allowed_roles: str
) -> Callable:
    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if user is None:
                return (
                    jsonify(
                        {
                            "error": {
                                "code": 401,
                                "name": "Unauthorized",
                                "message": "User account not found.",
                            }
                        }
                    ),
                    401,
                )
            owner_id = owner_id_getter(*args, **kwargs)
            if owner_id is not None and user.id == owner_id:
                return fn(*args, **kwargs)
            if user.role in allowed_roles:
                return fn(*args, **kwargs)
            return (
                jsonify(
                    {
                        "error": {
                            "code": 403,
                            "name": "Forbidden",
                            "message": "You do not own this resource.",
                        }
                    }
                ),
                403,
            )

        return wrapper

    return decorator
