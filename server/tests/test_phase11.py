from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app import create_app
from auth_utils import hash_password
from extensions import db
from models import (
    Activity,
    County,
    Destination,
    DestinationRating,
    GuidePost,
    Invite,
    Pitstop,
    Trip,
    TripActivity,
    TripMember,
    TripPitstop,
    User,
)


@pytest.fixture
def phase11_app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()

        county = County(
            code="047",
            slug="nairobi",
            name="Nairobi",
            region="Nairobi",
            capital="Nairobi",
        )
        db.session.add(county)
        db.session.flush()

        destination = Destination(
            slug="karura-forest",
            name="Karura Forest",
            county_id=county.id,
            description="Urban forest trails.",
            status="published",
        )
        db.session.add(destination)
        db.session.flush()

        activity = Activity(
            destination_id=destination.id,
            name="Forest walk",
            extra_fee_required=False,
        )
        pitstop = Pitstop(
            slug="thika-stop",
            route_slug="nairobi-nyeri",
            name="Thika Stop",
            county_id=county.id,
            pitstop_type="town",
        )
        user = User(
            email="deleter@example.com",
            full_name="Deleter",
            password_hash=hash_password("DeletePass123"),
            role="user",
            privacy_consent=True,
        )
        other = User(
            email="other@example.com",
            full_name="Other",
            password_hash=hash_password("OtherPass123"),
            role="user",
            privacy_consent=True,
        )
        db.session.add_all([activity, pitstop, user, other])
        db.session.commit()

        owned_trip = Trip(
            title="Owned Trip",
            owner_id=user.id,
            destination_id=destination.id,
            start_date="2027-01-01",
            end_date="2027-01-02",
            visitor_category="citizen",
        )
        other_trip = Trip(
            title="Other Trip",
            owner_id=other.id,
            destination_id=destination.id,
            start_date="2027-02-01",
            end_date="2027-02-02",
            visitor_category="citizen",
        )
        db.session.add_all([owned_trip, other_trip])
        db.session.flush()

        expires = datetime.now(timezone.utc) + timedelta(days=7)
        db.session.add_all(
            [
                TripMember(
                    trip_id=owned_trip.id,
                    user_id=user.id,
                    member_role="owner",
                ),
                TripMember(
                    trip_id=owned_trip.id,
                    user_id=other.id,
                    member_role="member",
                ),
                TripMember(
                    trip_id=other_trip.id,
                    user_id=user.id,
                    member_role="member",
                ),
                Invite(
                    trip_id=other_trip.id,
                    email=user.email,
                    token="invite-user",
                    expires_at=expires,
                ),
                Invite(
                    trip_id=other_trip.id,
                    email="member@example.com",
                    token="invite-accepted",
                    expires_at=expires,
                    accepted_by_user_id=user.id,
                    accepted_at=datetime.now(timezone.utc),
                ),
                TripActivity(
                    trip_id=owned_trip.id,
                    activity_id=activity.id,
                    selected=True,
                    price_snapshot=Decimal("100.00"),
                ),
                TripPitstop(
                    trip_id=owned_trip.id,
                    pitstop_id=pitstop.id,
                    selected=True,
                ),
                GuidePost(
                    author_id=user.id,
                    destination_id=destination.id,
                    title="My guide",
                    guide_type="itinerary",
                    content="A guide.",
                    status="published",
                ),
                DestinationRating(
                    user_id=user.id,
                    destination_id=destination.id,
                    score=5,
                    comment="Great place.",
                ),
            ]
        )
        db.session.commit()

        yield flask_app

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(phase11_app):
    return phase11_app.test_client()


def _login(client, email, password):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200
    return res.get_json()["access_token"]


def test_delete_account_requires_auth_and_correct_password(client):
    token = _login(client, "deleter@example.com", "DeletePass123")

    missing_token = client.delete(
        "/api/v1/auth/account", json={"password": "DeletePass123"}
    )
    assert missing_token.status_code == 401

    wrong_password = client.delete(
        "/api/v1/auth/account",
        headers={"Authorization": f"Bearer {token}"},
        json={"password": "WrongPass123"},
    )
    assert wrong_password.status_code == 401

    missing_password = client.delete(
        "/api/v1/auth/account",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert missing_password.status_code == 401

    with client.application.app_context():
        user = db.session.scalar(
            select(User).where(User.email == "deleter@example.com")
        )
        assert user is not None


def test_delete_account_removes_user_and_related_data(client):
    token = _login(client, "deleter@example.com", "DeletePass123")

    with client.application.app_context():
        user_id = db.session.scalar(
            select(User.id).where(User.email == "deleter@example.com")
        )
        owned_trip_id = db.session.scalar(
            select(Trip.id).where(Trip.title == "Owned Trip")
        )

    res = client.delete(
        "/api/v1/auth/account",
        headers={"Authorization": f"Bearer {token}"},
        json={"password": "DeletePass123"},
    )
    assert res.status_code == 200

    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "deleter@example.com", "password": "DeletePass123"},
    )
    assert relogin.status_code == 401

    with client.application.app_context():
        assert db.session.get(User, user_id) is None
        assert db.session.get(Trip, owned_trip_id) is None
        assert db.session.scalar(
            select(Trip).where(Trip.title == "Other Trip")
        ) is not None
        assert db.session.scalar(
            select(TripMember).where(TripMember.user_id == user_id)
        ) is None
        assert db.session.scalar(
            select(TripMember).where(
                TripMember.trip_id == owned_trip_id
            )
        ) is None
        assert db.session.scalar(
            select(Invite).where(Invite.email == "deleter@example.com")
        ) is None
        accepted = db.session.scalar(
            select(Invite).where(Invite.token == "invite-accepted")
        )
        assert accepted is not None
        assert accepted.accepted_by_user_id is None
        assert db.session.scalar(
            select(GuidePost).where(GuidePost.author_id == user_id)
        ) is None
        assert db.session.scalar(
            select(DestinationRating).where(
                DestinationRating.user_id == user_id
            )
        ) is None
        assert db.session.scalar(select(TripActivity.id).limit(1)) is None
        assert db.session.scalar(select(TripPitstop.id).limit(1)) is None
