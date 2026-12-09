from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import secrets

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import select

from auth_utils import get_current_user
from extensions import db
from models import (
    Activity,
    Destination,
    Invite,
    Pitstop,
    Trip,
    TripActivity,
    TripMember,
    TripPitstop,
)

trips_bp = Blueprint("trips", __name__, url_prefix="/api/v1/trips")

MAX_TRIP_MEMBERS = 12


def _is_member(trip: Trip, user_id: int, role: str) -> bool:
    if role == "admin":
        return True
    if trip.owner_id == user_id:
        return True
    return any(m.user_id == user_id for m in trip.members)


def _is_owner(trip: Trip, user_id: int, role: str) -> bool:
    return role == "admin" or trip.owner_id == user_id


def _serialize_trip(trip: Trip) -> dict:
    member_count = max(len(trip.members), 1)
    selected_total = sum(
        (ta.price_snapshot for ta in trip.trip_activities if ta.selected),
        Decimal("0.00"),
    )
    per_person = (selected_total / Decimal(member_count)).quantize(Decimal("0.01"))
    total_quantized = selected_total.quantize(Decimal("0.01"))

    return {
        "id": trip.id,
        "title": trip.title,
        "owner_id": trip.owner_id,
        "destination_id": trip.destination_id,
        "destination_name": trip.destination.name if trip.destination else None,
        "start_date": trip.start_date,
        "end_date": trip.end_date,
        "visitor_category": trip.visitor_category,
        "members": [
            {
                "id": m.id,
                "user_id": m.user_id,
                "full_name": m.user.full_name if m.user else None,
                "member_role": m.member_role,
            }
            for m in trip.members
        ],
        "activities": [
            {
                "id": ta.id,
                "activity_id": ta.activity_id,
                "name": ta.activity.name if ta.activity else None,
                "selected": ta.selected,
                "price_snapshot": str(ta.price_snapshot),
                "currency": ta.currency,
            }
            for ta in trip.trip_activities
        ],
        "pitstops": [
            {
                "id": tp.id,
                "pitstop_id": tp.pitstop_id,
                "name": tp.pitstop.name if tp.pitstop else None,
                "route_slug": (
                    getattr(tp.pitstop, "route_slug", None)
                    or getattr(tp.pitstop, "route_key", None)
                )
                if tp.pitstop
                else None,
                "route_key": (
                    getattr(tp.pitstop, "route_slug", None)
                    or getattr(tp.pitstop, "route_key", None)
                )
                if tp.pitstop
                else None,
                "selected": tp.selected,
            }
            for tp in trip.trip_pitstops
        ],
        "cost_summary": {
            "member_count": member_count,
            "total_cost": str(total_quantized),
            "cost_per_person": str(per_person),
            "currency": "KES",
        },
    }


@trips_bp.get("")
@jwt_required()
def list_my_trips():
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

    stmt = select(Trip).order_by(Trip.id.desc())
    all_trips = db.session.scalars(stmt).all()
    visible = [t for t in all_trips if _is_member(t, user.id, user.role)]
    return (
        jsonify({"data": [_serialize_trip(t) for t in visible], "count": len(visible)}),
        200,
    )


@trips_bp.post("")
@jwt_required()
def create_trip():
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
    title = (payload.get("title") or "").strip()
    destination_id = payload.get("destination_id")
    start_date = (payload.get("start_date") or "").strip()
    end_date = (payload.get("end_date") or "").strip()
    visitor_category = (payload.get("visitor_category") or "citizen").strip().lower()

    if not title or not destination_id or not start_date or not end_date:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "title, destination_id, start_date, and end_date are required.",
                    }
                }
            ),
            400,
        )

    destination = db.session.get(Destination, int(destination_id))
    if destination is None:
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

    trip = Trip(
        title=title,
        owner_id=user.id,
        destination_id=destination.id,
        start_date=start_date,
        end_date=end_date,
        visitor_category=visitor_category,
    )
    db.session.add(trip)
    db.session.flush()

    owner_member = TripMember(trip_id=trip.id, user_id=user.id, member_role="owner")
    db.session.add(owner_member)

    # Seed trip activities from destination activities with price snapshot
    dest_activities = db.session.scalars(
        select(Activity).where(Activity.destination_id == destination.id)
    ).all()
    for act in dest_activities:
        db.session.add(
            TripActivity(
                trip_id=trip.id,
                activity_id=act.id,
                selected=True,
                price_snapshot=Decimal("0.00"),
                currency="KES",
            )
        )

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 201


@trips_bp.get("/<int:trip_id>")
@jwt_required()
def get_trip(trip_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_member(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only trip members can view this trip.",
                    }
                }
            ),
            403,
        )

    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.patch("/<int:trip_id>")
@jwt_required()
def update_trip(trip_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_owner(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only the trip owner can edit this trip.",
                    }
                }
            ),
            403,
        )

    payload = request.get_json(silent=True) or {}
    for field in ("title", "start_date", "end_date", "visitor_category"):
        if field in payload and payload[field] is not None:
            setattr(trip, field, str(payload[field]).strip())

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.delete("/<int:trip_id>")
@jwt_required()
def delete_trip(trip_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_owner(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only the trip owner can delete this trip.",
                    }
                }
            ),
            403,
        )

    db.session.delete(trip)
    db.session.commit()
    return jsonify({"deleted": True, "id": trip_id}), 200


@trips_bp.post("/<int:trip_id>/invites")
@jwt_required()
def create_invite(trip_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_owner(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only the trip owner can create invites.",
                    }
                }
            ),
            403,
        )

    if len(trip.members) >= MAX_TRIP_MEMBERS:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": f"Trip reached maximum member limit ({MAX_TRIP_MEMBERS}).",
                    }
                }
            ),
            400,
        )

    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower() or None
    expires_in_hours = int(payload.get("expires_in_hours") or 72)

    invite = Invite(
        trip_id=trip.id,
        email=email,
        token=secrets.token_urlsafe(24),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=expires_in_hours),
    )
    db.session.add(invite)
    db.session.commit()

    return (
        jsonify(
            {
                "data": {
                    "id": invite.id,
                    "trip_id": invite.trip_id,
                    "token": invite.token,
                    "email": invite.email,
                    "expires_at": invite.expires_at.isoformat(),
                }
            }
        ),
        201,
    )


@trips_bp.post("/invites/<string:token>/accept")
@jwt_required()
def accept_invite(token: str):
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

    invite = db.session.scalar(select(Invite).where(Invite.token == token))
    if invite is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Invite not found.",
                    }
                }
            ),
            404,
        )

    now = datetime.now(timezone.utc)
    expires_at = invite.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        return (
            jsonify(
                {
                    "error": {
                        "code": 400,
                        "name": "Bad Request",
                        "message": "Invite has expired.",
                    }
                }
            ),
            400,
        )

    trip = db.session.get(Trip, invite.trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    already_member = any(m.user_id == user.id for m in trip.members)
    if not already_member:
        if len(trip.members) >= MAX_TRIP_MEMBERS:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": f"Trip reached maximum member limit ({MAX_TRIP_MEMBERS}).",
                        }
                    }
                ),
                400,
            )
        db.session.add(
            TripMember(trip_id=trip.id, user_id=user.id, member_role="member")
        )

    invite.accepted_by_user_id = user.id
    invite.accepted_at = now
    db.session.commit()

    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.patch("/<int:trip_id>/activities/<int:trip_activity_id>")
@jwt_required()
def toggle_trip_activity(trip_id: int, trip_activity_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_member(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only trip members can update activities.",
                    }
                }
            ),
            403,
        )

    ta = db.session.scalar(
        select(TripActivity).where(
            TripActivity.id == trip_activity_id, TripActivity.trip_id == trip.id
        )
    )
    if ta is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip activity not found.",
                    }
                }
            ),
            404,
        )

    payload = request.get_json(silent=True) or {}
    if "selected" in payload:
        ta.selected = bool(payload["selected"])
    if "price_snapshot" in payload and payload["price_snapshot"] is not None:
        try:
            ta.price_snapshot = Decimal(str(payload["price_snapshot"]))
        except InvalidOperation:
            return (
                jsonify(
                    {
                        "error": {
                            "code": 400,
                            "name": "Bad Request",
                            "message": "Invalid price_snapshot.",
                        }
                    }
                ),
                400,
            )

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.get("/pitstops")
@jwt_required()
def list_pitstops():
    route_filter = (request.args.get("route") or "").strip().lower()
    stmt = select(Pitstop)
    if route_filter:
        route_col = getattr(Pitstop, "route_slug", None)
        if route_col is None:
            route_col = getattr(Pitstop, "route_key", None)
        if route_col is not None:
            stmt = stmt.where(route_col.ilike(f"%{route_filter}%"))
    pitstops = db.session.scalars(stmt.order_by(Pitstop.name.asc())).all()
    return (
        jsonify(
            {
                "data": [
                    {
                        "id": p.id,
                        "route_slug": (
                            getattr(p, "route_slug", None)
                            or getattr(p, "route_key", None)
                        ),
                        "route_key": (
                            getattr(p, "route_slug", None)
                            or getattr(p, "route_key", None)
                        ),
                        "name": p.name,
                        "pitstop_type": getattr(p, "pitstop_type", None),
                        "county_id": getattr(p, "county_id", None),
                        "lat": p.lat,
                        "lng": p.lng,
                        "notes": getattr(p, "notes", None),
                    }
                    for p in pitstops
                ],
                "count": len(pitstops),
            }
        ),
        200,
    )


@trips_bp.post("/<int:trip_id>/pitstops")
@jwt_required()
def add_trip_pitstop(trip_id: int):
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

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Trip not found.",
                    }
                }
            ),
            404,
        )

    if not _is_member(trip, user.id, user.role):
        return (
            jsonify(
                {
                    "error": {
                        "code": 403,
                        "name": "Forbidden",
                        "message": "Only trip members can add pitstops.",
                    }
                }
            ),
            403,
        )

    payload = request.get_json(silent=True) or {}
    pitstop_id = payload.get("pitstop_id")
    pitstop = db.session.get(Pitstop, int(pitstop_id)) if pitstop_id else None
    if pitstop is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": "Pitstop not found.",
                    }
                }
            ),
            404,
        )

    existing = db.session.scalar(
        select(TripPitstop).where(
            TripPitstop.trip_id == trip.id, TripPitstop.pitstop_id == pitstop.id
        )
    )
    if existing:
        existing.selected = bool(payload.get("selected", True))
    else:
        db.session.add(
            TripPitstop(
                trip_id=trip.id,
                pitstop_id=pitstop.id,
                selected=bool(payload.get("selected", True)),
            )
        )

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 201
