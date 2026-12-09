import pytest

from app import create_app
from extensions import db
from models import Activity, County, Destination, Pitstop, User
from auth_utils import hash_password


@pytest.fixture
def trips_app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()

        county = County(
            code="012",
            slug="meru",
            name="Meru",
            region="Eastern",
            capital="Meru Town",
        )
        db.session.add(county)
        db.session.flush()

        dest = Destination(
            slug="ngare-ndare-forest",
            name="Ngare Ndare Forest",
            county_id=county.id,
            description="Canopy walk and azure pools.",
            status="published",
        )
        db.session.add(dest)
        db.session.flush()

        act1 = Activity(
            destination_id=dest.id,
            name="Canopy Walk",
            extra_fee_required=True,
        )
        act2 = Activity(
            destination_id=dest.id,
            name="Azure Pool Swim",
            extra_fee_required=False,
        )
        pitstop_kwargs = {
            "slug": "chuka-town-stop",
            "route_slug": "nairobi-meru",
            "name": "Chuka Town Stop",
            "pitstop_type": "town",
            "notes": "Fuel and refreshments",
        }
        if hasattr(Pitstop, "county_id"):
            pitstop_kwargs["county_id"] = county.id
        pitstop = Pitstop(**pitstop_kwargs)
        owner = User(
            email="owner@example.com",
            full_name="Trip Owner",
            password_hash=hash_password("OwnerPass123"),
            role="user",
            privacy_consent=True,
        )
        member = User(
            email="member@example.com",
            full_name="Trip Member",
            password_hash=hash_password("MemberPass123"),
            role="user",
            privacy_consent=True,
        )
        outsider = User(
            email="outsider@example.com",
            full_name="Outsider User",
            password_hash=hash_password("OutsiderPass123"),
            role="user",
            privacy_consent=True,
        )
        db.session.add_all([act1, act2, pitstop, owner, member, outsider])
        db.session.commit()

        yield flask_app, dest.id, pitstop.id

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(trips_app):
    flask_app, _, _ = trips_app
    return flask_app.test_client()


def _login(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["access_token"]


def test_e2e_create_invite_join_and_plan_trip(client, trips_app):
    _, dest_id, pitstop_id = trips_app
    owner_token = _login(client, "owner@example.com", "OwnerPass123")
    member_token = _login(client, "member@example.com", "MemberPass123")
    outsider_token = _login(client, "outsider@example.com", "OutsiderPass123")

    # 1. Create trip
    create_res = client.post(
        "/api/v1/trips",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Meru Weekend Escape",
            "destination_id": dest_id,
            "start_date": "2026-12-18",
            "end_date": "2026-12-20",
            "visitor_category": "citizen",
        },
    )
    assert create_res.status_code == 201
    trip = create_res.get_json()["data"]
    trip_id = trip["id"]
    assert trip["cost_summary"]["member_count"] == 1

    # Outsider cannot view trip
    outsider_view = client.get(
        f"/api/v1/trips/{trip_id}",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert outsider_view.status_code == 403

    # 2. Owner creates invite
    invite_res = client.post(
        f"/api/v1/trips/{trip_id}/invites",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"email": "member@example.com"},
    )
    assert invite_res.status_code == 201
    invite_token = invite_res.get_json()["data"]["token"]

    # 3. Invited member accepts and joins
    join_res = client.post(
        f"/api/v1/trips/invites/{invite_token}/accept",
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert join_res.status_code == 200
    joined_trip = join_res.get_json()["data"]
    assert joined_trip["cost_summary"]["member_count"] == 2

    # 4. Plan activities & cost snapshots + pitstop
    first_act = joined_trip["activities"][0]
    plan_res = client.patch(
        f"/api/v1/trips/{trip_id}/activities/{first_act['id']}",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"selected": True, "price_snapshot": "2500.00"},
    )
    assert plan_res.status_code == 200
    planned = plan_res.get_json()["data"]
    assert planned["cost_summary"]["total_cost"] == "2500.00"
    assert planned["cost_summary"]["cost_per_person"] == "1250.00"

    pit_res = client.post(
        f"/api/v1/trips/{trip_id}/pitstops",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"pitstop_id": pitstop_id, "selected": True},
    )
    assert pit_res.status_code == 201
    assert len(pit_res.get_json()["data"]["pitstops"]) == 1

    # Non-owner member cannot edit trip details or delete trip
    member_patch = client.patch(
        f"/api/v1/trips/{trip_id}",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"title": "Hacked Title"},
    )
    assert member_patch.status_code == 403

    member_delete = client.delete(
        f"/api/v1/trips/{trip_id}",
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert member_delete.status_code == 403

    # Owner can edit and delete trip
    owner_patch = client.patch(
        f"/api/v1/trips/{trip_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"title": "Meru Weekend Getaway"},
    )
    assert owner_patch.status_code == 200
    assert owner_patch.get_json()["data"]["title"] == "Meru Weekend Getaway"

    owner_delete = client.delete(
        f"/api/v1/trips/{trip_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_delete.status_code == 200
