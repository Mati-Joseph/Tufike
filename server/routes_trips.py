from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import secrets

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from auth_utils import get_current_user
from extensions import db
from http_utils import error_response, get_json_object, parse_int_field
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
VALID_VISITOR_CATEGORIES = ("citizen", "resident", "non_resident")


def _is_member(trip: Trip, user_id: int, role: str) -> bool:
    if role == "admin":
        return True
    if trip.owner_id == user_id:
        return True
    return any(m.user_id == user_id for m in trip.members)


def _is_owner(trip: Trip, user_id: int, role: str) -> bool:
    return role == "admin" or trip.owner_id == user_id


def _parse_iso_date(raw_value: str) -> date | None:
    try:
        return date.fromisoformat(raw_value)
    except ValueError:
        return None


def _require_trip_access(
    trip_id: int, *, require_owner: bool = False, forbidden_message: str | None = None
):
    """Load current user and trip, enforcing membership or ownership."""
    user = get_current_user()
    if user is None:
        return None, None, error_response(401, "Unauthorized", "User not found.")

    trip = db.session.get(Trip, trip_id)
    if trip is None:
        return None, None, error_response(404, "Not Found", "Trip not found.")

    allowed = (
        _is_owner(trip, user.id, user.role)
        if require_owner
        else _is_member(trip, user.id, user.role)
    )
    if not allowed:
        msg = forbidden_message or (
            "Only the trip owner can perform this action."
            if require_owner
            else "Only trip members can view this trip."
        )
        return None, None, error_response(403, "Forbidden", msg)

    return user, trip, None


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
        return error_response(401, "Unauthorized", "User not found.")

    stmt = (
        select(Trip)
        .options(
            selectinload(Trip.destination),
            selectinload(Trip.members).selectinload(TripMember.user),
            selectinload(Trip.trip_activities).selectinload(TripActivity.activity),
            selectinload(Trip.trip_pitstops).selectinload(TripPitstop.pitstop),
        )
        .order_by(Trip.id.desc())
    )
    if user.role != "admin":
        member_trip_ids = select(TripMember.trip_id).where(TripMember.user_id == user.id)
        stmt = stmt.where(
            or_(Trip.owner_id == user.id, Trip.id.in_(member_trip_ids))
        )
    visible = db.session.scalars(stmt).all()
    return (
        jsonify({"data": [_serialize_trip(t) for t in visible], "count": len(visible)}),
        200,
    )


@trips_bp.post("")
@jwt_required()
def create_trip():
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    payload, err = get_json_object()
    if err is not None:
        return err

    raw_title = payload.get("title")
    raw_dest_id = payload.get("destination_id")
    raw_start = payload.get("start_date")
    raw_end = payload.get("end_date")
    raw_visitor = payload.get("visitor_category")

    title = raw_title.strip() if isinstance(raw_title, str) else ""
    start_date = raw_start.strip() if isinstance(raw_start, str) else ""
    end_date = raw_end.strip() if isinstance(raw_end, str) else ""
    visitor_category = (
        raw_visitor.strip().lower().replace("-", "_")
        if isinstance(raw_visitor, str) and raw_visitor.strip()
        else "citizen"
    )

    if not title or raw_dest_id is None or not start_date or not end_date:
        return error_response(
            400,
            "Bad Request",
            "title, destination_id, start_date, and end_date are required.",
        )
    if len(title) > 160:
        return error_response(400, "Bad Request", "title must be at most 160 characters.")
    if visitor_category not in VALID_VISITOR_CATEGORIES:
        return error_response(400, "Bad Request", "Invalid visitor_category.")

    parsed_start = _parse_iso_date(start_date)
    parsed_end = _parse_iso_date(end_date)
    if parsed_start is None or parsed_end is None:
        return error_response(
            400, "Bad Request", "start_date and end_date must be YYYY-MM-DD dates."
        )
    if parsed_end < parsed_start:
        return error_response(
            400, "Bad Request", "end_date cannot be earlier than start_date."
        )

    destination_id, id_err = parse_int_field(raw_dest_id, "destination_id", min_value=1)
    if id_err is not None:
        return id_err

    destination = db.session.get(Destination, destination_id)
    if destination is None:
        return error_response(404, "Not Found", "Destination not found.")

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
    _, trip, err = _require_trip_access(
        trip_id, forbidden_message="Only trip members can view this trip."
    )
    if err is not None:
        return err
    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.patch("/<int:trip_id>")
@jwt_required()
def update_trip(trip_id: int):
    _, trip, err = _require_trip_access(
        trip_id,
        require_owner=True,
        forbidden_message="Only the trip owner can edit this trip.",
    )
    if err is not None:
        return err

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    next_title = trip.title
    next_start = trip.start_date
    next_end = trip.end_date
    next_visitor = trip.visitor_category

    if "title" in payload and payload["title"] is not None:
        if not isinstance(payload["title"], str) or not payload["title"].strip():
            return error_response(400, "Bad Request", "title cannot be empty.")
        next_title = payload["title"].strip()
        if len(next_title) > 160:
            return error_response(
                400, "Bad Request", "title must be at most 160 characters."
            )

    if "visitor_category" in payload and payload["visitor_category"] is not None:
        if not isinstance(payload["visitor_category"], str):
            return error_response(400, "Bad Request", "Invalid visitor_category.")
        next_visitor = payload["visitor_category"].strip().lower().replace("-", "_")
        if next_visitor not in VALID_VISITOR_CATEGORIES:
            return error_response(400, "Bad Request", "Invalid visitor_category.")

    if "start_date" in payload and payload["start_date"] is not None:
        if not isinstance(payload["start_date"], str):
            return error_response(400, "Bad Request", "Invalid start_date.")
        next_start = payload["start_date"].strip()
    if "end_date" in payload and payload["end_date"] is not None:
        if not isinstance(payload["end_date"], str):
            return error_response(400, "Bad Request", "Invalid end_date.")
        next_end = payload["end_date"].strip()

    parsed_start = _parse_iso_date(next_start)
    parsed_end = _parse_iso_date(next_end)
    if parsed_start is None or parsed_end is None:
        return error_response(
            400, "Bad Request", "start_date and end_date must be YYYY-MM-DD dates."
        )
    if parsed_end < parsed_start:
        return error_response(
            400, "Bad Request", "end_date cannot be earlier than start_date."
        )

    trip.title = next_title
    trip.start_date = next_start
    trip.end_date = next_end
    trip.visitor_category = next_visitor

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.delete("/<int:trip_id>")
@jwt_required()
def delete_trip(trip_id: int):
    _, trip, err = _require_trip_access(
        trip_id,
        require_owner=True,
        forbidden_message="Only the trip owner can delete this trip.",
    )
    if err is not None:
        return err

    db.session.delete(trip)
    db.session.commit()
    return jsonify({"deleted": True, "id": trip_id}), 200


@trips_bp.post("/<int:trip_id>/invites")
@jwt_required()
def create_invite(trip_id: int):
    _, trip, err = _require_trip_access(
        trip_id,
        require_owner=True,
        forbidden_message="Only the trip owner can create invites.",
    )
    if err is not None:
        return err

    if len(trip.members) >= MAX_TRIP_MEMBERS:
        return error_response(
            400,
            "Bad Request",
            f"Trip reached maximum member limit ({MAX_TRIP_MEMBERS}).",
        )

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    raw_email = payload.get("email")
    email = None
    if raw_email is not None:
        if not isinstance(raw_email, str):
            return error_response(400, "Bad Request", "Invalid email.")
        cleaned = raw_email.strip().lower()
        if cleaned:
            if len(cleaned) > 180 or "@" not in cleaned or any(c.isspace() for c in cleaned):
                return error_response(400, "Bad Request", "Invalid invite email.")
            email = cleaned

    raw_hours = payload.get("expires_in_hours")
    if raw_hours is None or raw_hours == "":
        expires_in_hours = 72
    else:
        expires_in_hours, hours_err = parse_int_field(
            raw_hours, "expires_in_hours", min_value=1, max_value=720
        )
        if hours_err is not None:
            return hours_err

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
        return error_response(401, "Unauthorized", "User not found.")

    invite = db.session.scalar(select(Invite).where(Invite.token == token))
    if invite is None:
        return error_response(404, "Not Found", "Invite not found.")

    if invite.accepted_at is not None:
        return error_response(409, "Conflict", "Invite has already been used.")

    if invite.email and invite.email.strip().lower() != user.email.strip().lower():
        return error_response(
            403, "Forbidden", "This invite was issued for a different email address."
        )

    now = datetime.now(timezone.utc)
    expires_at = invite.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        return error_response(400, "Bad Request", "Invite has expired.")

    trip = db.session.get(Trip, invite.trip_id)
    if trip is None:
        return error_response(404, "Not Found", "Trip not found.")

    already_member = any(m.user_id == user.id for m in trip.members)
    if already_member:
        return error_response(
            409, "Conflict", "You are already a member of this trip."
        )
    if len(trip.members) >= MAX_TRIP_MEMBERS:
        return error_response(
            400,
            "Bad Request",
            f"Trip reached maximum member limit ({MAX_TRIP_MEMBERS}).",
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
    _, trip, err = _require_trip_access(
        trip_id, forbidden_message="Only trip members can update activities."
    )
    if err is not None:
        return err

    ta = db.session.scalar(
        select(TripActivity).where(
            TripActivity.id == trip_activity_id, TripActivity.trip_id == trip.id
        )
    )
    if ta is None:
        return error_response(404, "Not Found", "Trip activity not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    if "selected" in payload:
        if not isinstance(payload["selected"], bool):
            return error_response(400, "Bad Request", "selected must be a boolean.")
        ta.selected = payload["selected"]
    if "price_snapshot" in payload and payload["price_snapshot"] is not None:
        try:
            price = Decimal(str(payload["price_snapshot"]))
        except InvalidOperation:
            return error_response(400, "Bad Request", "Invalid price_snapshot.")
        if not price.is_finite() or price < 0 or price > Decimal("9999999999.99"):
            return error_response(
                400,
                "Bad Request",
                "price_snapshot must be between 0 and 9999999999.99.",
            )
        ta.price_snapshot = price.quantize(Decimal("0.01"))

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 200


@trips_bp.get("/pitstops")
@jwt_required()
def list_pitstops():
    user = get_current_user()
    if user is None:
        return error_response(401, "Unauthorized", "User not found.")

    route_filter = (request.args.get("route") or "").strip().lower()[:120]
    stmt = select(Pitstop)
    if route_filter:
        route_col = getattr(Pitstop, "route_slug", None)
        if route_col is None:
            route_col = getattr(Pitstop, "route_key", None)
        if route_col is not None:
            escaped = (
                route_filter.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            stmt = stmt.where(route_col.ilike(f"%{escaped}%", escape="\\"))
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
    _, trip, err = _require_trip_access(
        trip_id, forbidden_message="Only trip members can add pitstops."
    )
    if err is not None:
        return err

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    pitstop_id, id_err = parse_int_field(
        payload.get("pitstop_id"), "pitstop_id", min_value=1
    )
    if id_err is not None:
        return id_err

    pitstop = db.session.get(Pitstop, pitstop_id)
    if pitstop is None:
        return error_response(404, "Not Found", "Pitstop not found.")

    selected = payload.get("selected", True)
    if not isinstance(selected, bool):
        return error_response(400, "Bad Request", "selected must be a boolean.")

    existing = db.session.scalar(
        select(TripPitstop).where(
            TripPitstop.trip_id == trip.id, TripPitstop.pitstop_id == pitstop.id
        )
    )
    if existing:
        existing.selected = selected
    else:
        db.session.add(
            TripPitstop(
                trip_id=trip.id,
                pitstop_id=pitstop.id,
                selected=selected,
            )
        )

    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 201


@trips_bp.patch("/<int:trip_id>/pitstops/<int:trip_pitstop_id>")
@jwt_required()
def toggle_trip_pitstop(trip_id: int, trip_pitstop_id: int):
    _, trip, err = _require_trip_access(
        trip_id, forbidden_message="Only trip members can update pitstops."
    )
    if err is not None:
        return err

    tp = db.session.scalar(
        select(TripPitstop).where(
            TripPitstop.id == trip_pitstop_id, TripPitstop.trip_id == trip.id
        )
    )
    if tp is None:
        return error_response(404, "Not Found", "Trip pitstop not found.")

    payload, json_err = get_json_object()
    if json_err is not None:
        return json_err

    if "selected" not in payload or not isinstance(payload["selected"], bool):
        return error_response(400, "Bad Request", "selected must be a boolean.")

    tp.selected = payload["selected"]
    db.session.commit()
    return jsonify({"data": _serialize_trip(trip)}), 200
