import pytest

from app import create_app
from auth_utils import hash_password
from extensions import db
from models import County, Destination, Fee, User


@pytest.fixture
def phase9_app():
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

        dest = Destination(
            slug="karura-forest",
            name="Karura Forest",
            county_id=county.id,
            description="Urban forest trails and waterfalls.",
            status="published",
        )
        db.session.add(dest)
        db.session.flush()

        fee = Fee(
            destination_id=dest.id,
            visitor_category="citizen",
            age_group="adult",
            currency="KES",
            amount=100,
            verification_status="unverified",
        )
        regular_user = User(
            email="traveller@example.com",
            full_name="Wanjiku Mwangi",
            password_hash=hash_password("TravellerPass123"),
            role="user",
            privacy_consent=True,
        )
        admin_user = User(
            email="moderator@tufike.ke",
            full_name="Admin Moderator",
            password_hash=hash_password("AdminModPass123"),
            role="admin",
            privacy_consent=True,
        )
        other_user = User(
            email="other@example.com",
            full_name="Kamau Njoroge",
            password_hash=hash_password("OtherPass123"),
            role="user",
            privacy_consent=True,
        )
        db.session.add_all([fee, regular_user, other_user, admin_user])
        db.session.commit()

        yield flask_app, dest.id, fee.id

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(phase9_app):
    flask_app, _, _ = phase9_app
    return flask_app.test_client()


def _login(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["access_token"]


def test_guide_moderation_and_admin_fee_verification(client, phase9_app):
    _, dest_id, fee_id = phase9_app
    user_token = _login(client, "traveller@example.com", "TravellerPass123")
    admin_token = _login(client, "moderator@tufike.ke", "AdminModPass123")

    # User creates pending guide
    create_res = client.post(
        "/api/v1/guides",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "destination_id": dest_id,
            "title": "Morning Walk Route",
            "guide_type": "itinerary",
            "content": "Start at Gate A before 8am for quiet trails.",
        },
    )
    assert create_res.status_code == 201
    guide_id = create_res.get_json()["data"]["id"]
    assert create_res.get_json()["data"]["status"] == "pending"

    # Not visible in public /guides while pending
    pub_before = client.get("/api/v1/guides")
    assert pub_before.status_code == 200
    assert pub_before.get_json()["count"] == 0

    # Regular user cannot access admin guide queue
    forbidden_admin = client.get(
        "/api/v1/admin/guides",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert forbidden_admin.status_code == 403

    # Admin approves guide -> now visible in /guides
    mod_res = client.patch(
        f"/api/v1/admin/guides/{guide_id}/moderate",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "published"},
    )
    assert mod_res.status_code == 200
    assert mod_res.get_json()["data"]["status"] == "published"

    pub_after = client.get("/api/v1/guides")
    assert pub_after.status_code == 200
    assert pub_after.get_json()["count"] == 1

    # Admin verifies fee
    fee_res = client.patch(
        f"/api/v1/admin/fees/{fee_id}/verify",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "verification_status": "verified",
            "source_url": "https://example.org/karura-fees",
        },
    )
    assert fee_res.status_code == 200
    assert fee_res.get_json()["data"]["verification_status"] == "verified"


def test_destination_rating_validation_and_average(client, phase9_app):
    _, dest_id, _ = phase9_app
    user_token = _login(client, "traveller@example.com", "TravellerPass123")

    bad_score = client.post(
        f"/api/v1/destinations/{dest_id}/ratings",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"score": 7, "comment": "Out of range"},
    )
    assert bad_score.status_code == 400

    ok_rating = client.post(
        f"/api/v1/destinations/{dest_id}/ratings",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"score": 5, "comment": "Peaceful trails"},
    )
    assert ok_rating.status_code == 201
    assert ok_rating.get_json()["summary"] == {"rating_avg": 5.0, "rating_count": 1}

    updated_rating = client.post(
        f"/api/v1/destinations/{dest_id}/ratings",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"score": 3, "comment": "Crowded on weekend"},
    )
    assert updated_rating.status_code == 200
    assert updated_rating.get_json()["summary"] == {
        "rating_avg": 3.0,
        "rating_count": 1,
    }


def test_guide_validation_edit_and_delete_permissions(client, phase9_app):
    _, dest_id, _ = phase9_app
    author_token = _login(client, "traveller@example.com", "TravellerPass123")
    other_token = _login(client, "other@example.com", "OtherPass123")

    bad_dest = client.post(
        "/api/v1/guides",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "destination_id": "not-an-int",
            "title": "Bad Dest",
            "content": "Should return 400.",
        },
    )
    assert bad_dest.status_code == 400

    created = client.post(
        "/api/v1/guides",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "destination_id": dest_id,
            "title": "Initial Title",
            "content": "Initial content.",
        },
    )
    assert created.status_code == 201
    guide_id = created.get_json()["data"]["id"]

    # Non-author cannot edit or delete
    forbidden_patch = client.patch(
        f"/api/v1/guides/{guide_id}",
        headers={"Authorization": f"Bearer {other_token}"},
        json={"title": "Hijacked"},
    )
    assert forbidden_patch.status_code == 403

    forbidden_del = client.delete(
        f"/api/v1/guides/{guide_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert forbidden_del.status_code == 403

    # Empty title rejected
    empty_title = client.patch(
        f"/api/v1/guides/{guide_id}",
        headers={"Authorization": f"Bearer {author_token}"},
        json={"title": "   "},
    )
    assert empty_title.status_code == 400

    # Author can update and delete
    patched = client.patch(
        f"/api/v1/guides/{guide_id}",
        headers={"Authorization": f"Bearer {author_token}"},
        json={"title": "Updated Title"},
    )
    assert patched.status_code == 200
    assert patched.get_json()["data"]["title"] == "Updated Title"

    deleted = client.delete(
        f"/api/v1/guides/{guide_id}",
        headers={"Authorization": f"Bearer {author_token}"},
    )
    assert deleted.status_code == 200
    assert deleted.get_json() == {"deleted": True, "id": guide_id}
