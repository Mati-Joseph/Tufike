import pytest

from app import create_app
from auth_utils import hash_password
from extensions import db
from models import Activity, County, Destination, Fee, Pitstop, User


@pytest.fixture
def security_app():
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
            slug="nairobi-national-park",
            name="Nairobi National Park",
            county_id=county.id,
            description="Savannah wildlife park bordering the capital.",
            status="published",
        )
        db.session.add(dest)
        db.session.flush()

        act = Activity(
            destination_id=dest.id,
            name="Morning Game Drive",
            extra_fee_required=True,
        )
        fee = Fee(
            destination_id=dest.id,
            visitor_category="citizen",
            age_group="adult",
            currency="KES",
            amount=430,
            verification_status="unverified",
        )
        pitstop = Pitstop(
            slug="langata-gate-stop",
            route_slug="nairobi-circuit",
            name="Langata Gate Stop",
            county_id=county.id,
            pitstop_type="gate",
        )
        alice = User(
            email="alice@example.com",
            full_name="Alice Wambui",
            password_hash=hash_password("AlicePass123"),
            role="user",
            privacy_consent=True,
        )
        bob = User(
            email="bob@example.com",
            full_name="Bob Otieno",
            password_hash=hash_password("BobPass123"),
            role="user",
            privacy_consent=True,
        )
        charlie = User(
            email="charlie@example.com",
            full_name="Charlie Kiprop",
            password_hash=hash_password("CharliePass123"),
            role="user",
            privacy_consent=True,
        )
        admin = User(
            email="admin@tufike.ke",
            full_name="Admin User",
            password_hash=hash_password("AdminPass123"),
            role="admin",
            privacy_consent=True,
        )
        db.session.add_all([act, fee, pitstop, alice, bob, charlie, admin])
        db.session.commit()

        yield flask_app, dest.id, fee.id, pitstop.id

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(security_app):
    flask_app, _, _, _ = security_app
    return flask_app.test_client()


def _login(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["access_token"]


def test_security_headers_and_request_size_limit(client, security_app):
    flask_app, _, _, _ = security_app

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.headers["X-Content-Type-Options"] == "nosniff"
    assert health_res.headers["X-Frame-Options"] == "DENY"
    assert health_res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in health_res.headers["Content-Security-Policy"]

    docs_res = client.get("/api/v1/docs")
    assert docs_res.status_code == 200
    assert "Content-Security-Policy" not in docs_res.headers

    auth_res = client.get("/api/v1/auth/me")
    assert auth_res.status_code == 401
    assert auth_res.headers["Cache-Control"] == "no-store"
    assert auth_res.get_json()["error"]["code"] == 401

    prev_limit = flask_app.config["MAX_CONTENT_LENGTH"]
    flask_app.config["MAX_CONTENT_LENGTH"] = 64
    try:
        oversized = client.post(
            "/api/v1/auth/login",
            data='{"email":"alice@example.com","password":"' + ("x" * 100) + '"}',
            content_type="application/json",
        )
        assert oversized.status_code == 413
        err = oversized.get_json()["error"]
        assert err["code"] == 413
        assert err["message"] == "Request payload is too large."
    finally:
        flask_app.config["MAX_CONTENT_LENGTH"] = prev_limit


def test_protected_routes_require_jwt_and_enforce_roles(client, security_app):
    _, dest_id, fee_id, _ = security_app

    unauthenticated_calls = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/auth/admin-check"),
        ("GET", "/api/v1/trips"),
        ("POST", "/api/v1/trips"),
        ("GET", "/api/v1/trips/1"),
        ("PATCH", "/api/v1/trips/1"),
        ("DELETE", "/api/v1/trips/1"),
        ("POST", "/api/v1/trips/1/invites"),
        ("POST", "/api/v1/trips/invites/some-token/accept"),
        ("PATCH", "/api/v1/trips/1/activities/1"),
        ("GET", "/api/v1/trips/pitstops"),
        ("POST", "/api/v1/trips/1/pitstops"),
        ("POST", "/api/v1/guides"),
        ("PATCH", "/api/v1/guides/1"),
        ("DELETE", "/api/v1/guides/1"),
        ("POST", f"/api/v1/destinations/{dest_id}/ratings"),
        ("GET", "/api/v1/admin/guides"),
        ("PATCH", "/api/v1/admin/guides/1/moderate"),
        ("PATCH", f"/api/v1/admin/fees/{fee_id}/verify"),
    ]
    for method, path in unauthenticated_calls:
        res = client.open(path, method=method)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}"
        assert res.get_json()["error"]["code"] == 401

    user_token = _login(client, "alice@example.com", "AlicePass123")
    headers = {"Authorization": f"Bearer {user_token}"}

    for method, path in [
        ("GET", "/api/v1/auth/admin-check"),
        ("GET", "/api/v1/admin/guides"),
        ("PATCH", "/api/v1/admin/guides/1/moderate"),
        ("PATCH", f"/api/v1/admin/fees/{fee_id}/verify"),
    ]:
        res = client.open(path, method=method, headers=headers)
        assert res.status_code == 403, f"{method} {path} returned {res.status_code}"


def test_invite_email_binding_and_single_use(client, security_app):
    _, dest_id, _, _ = security_app
    alice_token = _login(client, "alice@example.com", "AlicePass123")
    bob_token = _login(client, "bob@example.com", "BobPass123")
    charlie_token = _login(client, "charlie@example.com", "CharliePass123")

    trip_res = client.post(
        "/api/v1/trips",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={
            "title": "Nairobi Park Day",
            "destination_id": dest_id,
            "start_date": "2026-12-20",
            "end_date": "2026-12-21",
        },
    )
    assert trip_res.status_code == 201
    trip_id = trip_res.get_json()["data"]["id"]

    inv_res = client.post(
        f"/api/v1/trips/{trip_id}/invites",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"email": "bob@example.com"},
    )
    assert inv_res.status_code == 201
    token = inv_res.get_json()["data"]["token"]

    # Wrong user cannot accept an email-addressed invite
    wrong_user = client.post(
        f"/api/v1/trips/invites/{token}/accept",
        headers={"Authorization": f"Bearer {charlie_token}"},
    )
    assert wrong_user.status_code == 403

    # Intended recipient accepts once
    ok_accept = client.post(
        f"/api/v1/trips/invites/{token}/accept",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert ok_accept.status_code == 200
    assert ok_accept.get_json()["data"]["cost_summary"]["member_count"] == 2

    # Replay of same invite token is rejected
    replay = client.post(
        f"/api/v1/trips/invites/{token}/accept",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert replay.status_code == 409


def test_input_validation_prevents_500_leaks(client, security_app):
    _, dest_id, fee_id, _ = security_app
    user_token = _login(client, "alice@example.com", "AlicePass123")
    admin_token = _login(client, "admin@tufike.ke", "AdminPass123")
    user_headers = {"Authorization": f"Bearer {user_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Non-object JSON body returns 400 instead of 500
    list_body = client.post("/api/v1/auth/login", json=["not", "an", "object"])
    assert list_body.status_code == 400

    # Password > 72 bytes returns 400 on register and 401 on login (never 500)
    long_pw_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "longpw@example.com",
            "full_name": "Long Password",
            "password": "A" * 80,
            "privacy_consent": True,
        },
    )
    assert long_pw_reg.status_code == 400

    long_pw_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "A" * 80},
    )
    assert long_pw_login.status_code == 401

    # Invalid trip inputs return 400 cleanly
    bad_trip = client.post(
        "/api/v1/trips",
        headers=user_headers,
        json={
            "title": "Bad Dest Trip",
            "destination_id": "abc",
            "start_date": "2026-12-20",
            "end_date": "2026-12-21",
        },
    )
    assert bad_trip.status_code == 400

    bad_dates = client.post(
        "/api/v1/trips",
        headers=user_headers,
        json={
            "title": "Backwards Dates",
            "destination_id": dest_id,
            "start_date": "2026-12-22",
            "end_date": "2026-12-20",
        },
    )
    assert bad_dates.status_code == 400

    # Bool score rejected on rating
    bool_rating = client.post(
        f"/api/v1/destinations/{dest_id}/ratings",
        headers=user_headers,
        json={"score": True},
    )
    assert bool_rating.status_code == 400

    # Unsafe javascript: URL rejected on fee verification
    bad_url = client.patch(
        f"/api/v1/admin/fees/{fee_id}/verify",
        headers=admin_headers,
        json={
            "verification_status": "verified",
            "source_url": "javascript:alert(1)",
        },
    )
    assert bad_url.status_code == 400


def test_production_requires_non_default_secrets(monkeypatch):
    from config import ProductionConfig

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "dev-secret-change-me")
    with pytest.raises(RuntimeError):
        create_app("production")

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-strong-production-secret-value")
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "dev-secret-change-me")
    with pytest.raises(RuntimeError):
        create_app("production")


def test_e2e_full_user_and_admin_journey(client, security_app):
    _, dest_id, fee_id, pitstop_id = security_app

    # 1. Public catalog discovery
    dests_res = client.get("/api/v1/destinations?q=Nairobi")
    assert dests_res.status_code == 200
    assert dests_res.get_json()["pagination"]["total"] == 1

    detail_res = client.get(f"/api/v1/destinations/{dest_id}")
    assert detail_res.status_code == 200

    # 2. Register a new traveller
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newtraveller@example.com",
            "full_name": "New Traveller",
            "password": "TravellerPass123",
            "privacy_consent": True,
        },
    )
    assert reg_res.status_code == 201
    traveller_token = reg_res.get_json()["access_token"]
    traveller_headers = {"Authorization": f"Bearer {traveller_token}"}

    # 3. Create trip, plan activity, add pitstop, invite & join friend
    trip_res = client.post(
        "/api/v1/trips",
        headers=traveller_headers,
        json={
            "title": "Park Sunrise Tour",
            "destination_id": dest_id,
            "start_date": "2026-12-24",
            "end_date": "2026-12-25",
            "visitor_category": "citizen",
        },
    )
    assert trip_res.status_code == 201
    trip = trip_res.get_json()["data"]
    trip_id = trip["id"]
    act_id = trip["activities"][0]["id"]

    inv_res = client.post(
        f"/api/v1/trips/{trip_id}/invites",
        headers=traveller_headers,
        json={},
    )
    assert inv_res.status_code == 201
    invite_token = inv_res.get_json()["data"]["token"]

    bob_token = _login(client, "bob@example.com", "BobPass123")
    join_res = client.post(
        f"/api/v1/trips/invites/{invite_token}/accept",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert join_res.status_code == 200
    assert join_res.get_json()["data"]["cost_summary"]["member_count"] == 2

    patch_act = client.patch(
        f"/api/v1/trips/{trip_id}/activities/{act_id}",
        headers=traveller_headers,
        json={"selected": True, "price_snapshot": "3000.00"},
    )
    assert patch_act.status_code == 200
    assert patch_act.get_json()["data"]["cost_summary"]["cost_per_person"] == "1500.00"

    pit_res = client.post(
        f"/api/v1/trips/{trip_id}/pitstops",
        headers=traveller_headers,
        json={"pitstop_id": pitstop_id, "selected": True},
    )
    assert pit_res.status_code == 201

    # 4. Submit guide -> admin moderates -> public sees guide -> rate & verify fee
    guide_res = client.post(
        "/api/v1/guides",
        headers=traveller_headers,
        json={
            "destination_id": dest_id,
            "title": "Gate Timing Tips",
            "guide_type": "itinerary",
            "content": "Arrive at 6:00am for best lion sightings.",
        },
    )
    assert guide_res.status_code == 201
    guide_id = guide_res.get_json()["data"]["id"]

    admin_token = _login(client, "admin@tufike.ke", "AdminPass123")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    mod_res = client.patch(
        f"/api/v1/admin/guides/{guide_id}/moderate",
        headers=admin_headers,
        json={"status": "published"},
    )
    assert mod_res.status_code == 200

    pub_guides = client.get(f"/api/v1/guides?destination_id={dest_id}")
    assert pub_guides.status_code == 200
    assert pub_guides.get_json()["count"] == 1

    rate_res = client.post(
        f"/api/v1/destinations/{dest_id}/ratings",
        headers=traveller_headers,
        json={"score": 5, "comment": "Unforgettable sunrise"},
    )
    assert rate_res.status_code == 201
    assert rate_res.get_json()["summary"] == {"rating_avg": 5.0, "rating_count": 1}

    verify_res = client.patch(
        f"/api/v1/admin/fees/{fee_id}/verify",
        headers=admin_headers,
        json={
            "verification_status": "verified",
            "source_url": "https://www.kws.go.ke/parks/nairobi-national-park",
        },
    )
    assert verify_res.status_code == 200
    assert verify_res.get_json()["data"]["verification_status"] == "verified"

    # 5. Verify new read/toggle endpoints in the same flow
    my_guides = client.get("/api/v1/guides/mine", headers=traveller_headers)
    assert my_guides.status_code == 200
    assert my_guides.get_json()["count"] == 1

    dest_ratings = client.get(f"/api/v1/destinations/{dest_id}/ratings")
    assert dest_ratings.status_code == 200
    assert dest_ratings.get_json()["summary"] == {"rating_avg": 5.0, "rating_count": 1}

    detail_with_rating = client.get(f"/api/v1/destinations/{dest_id}")
    assert detail_with_rating.status_code == 200
    assert detail_with_rating.get_json()["data"]["rating_summary"] == {
        "rating_avg": 5.0,
        "rating_count": 1,
    }

    tp_id = pit_res.get_json()["data"]["pitstops"][0]["id"]
    toggle_pit = client.patch(
        f"/api/v1/trips/{trip_id}/pitstops/{tp_id}",
        headers=traveller_headers,
        json={"selected": False},
    )
    assert toggle_pit.status_code == 200
    assert toggle_pit.get_json()["data"]["pitstops"][0]["selected"] is False


def test_review_edge_cases_and_admin_fee_list(client, security_app):
    _, dest_id, _, _ = security_app
    alice_token = _login(client, "alice@example.com", "AlicePass123")
    bob_token = _login(client, "bob@example.com", "BobPass123")
    admin_token = _login(client, "admin@tufike.ke", "AdminPass123")
    alice_headers = {"Authorization": f"Bearer {alice_token}"}
    bob_headers = {"Authorization": f"Bearer {bob_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Catalog query validation: negative/NaN price rejected, huge page clamped
    assert client.get("/api/v1/destinations?min_price=NaN").status_code == 400
    assert client.get("/api/v1/destinations?min_price=-10").status_code == 400
    huge_page = client.get("/api/v1/destinations?page=99999999999999999999")
    assert huge_page.status_code == 200
    assert huge_page.get_json()["pagination"]["page"] == 10000

    # Admin fee queue requires admin role
    assert client.get("/api/v1/admin/fees").status_code == 401
    assert client.get("/api/v1/admin/fees", headers=alice_headers).status_code == 403
    fees_res = client.get("/api/v1/admin/fees", headers=admin_headers)
    assert fees_res.status_code == 200
    assert fees_res.get_json()["count"] >= 1

    # Owner cannot accidentally burn an open invite; non-member can still accept it
    trip_res = client.post(
        "/api/v1/trips",
        headers=alice_headers,
        json={
            "title": "Open Invite Trip",
            "destination_id": dest_id,
            "start_date": "2026-12-26",
            "end_date": "2026-12-27",
        },
    )
    trip = trip_res.get_json()["data"]
    trip_id = trip["id"]
    act_id = trip["activities"][0]["id"]

    inv_res = client.post(
        f"/api/v1/trips/{trip_id}/invites", headers=alice_headers, json={}
    )
    open_token = inv_res.get_json()["data"]["token"]

    self_accept = client.post(
        f"/api/v1/trips/invites/{open_token}/accept", headers=alice_headers
    )
    assert self_accept.status_code == 409

    bob_accept = client.post(
        f"/api/v1/trips/invites/{open_token}/accept", headers=bob_headers
    )
    assert bob_accept.status_code == 200

    # Overflow price_snapshot returns 400 cleanly
    overflow_price = client.patch(
        f"/api/v1/trips/{trip_id}/activities/{act_id}",
        headers=alice_headers,
        json={"price_snapshot": "999999999999999"},
    )
    assert overflow_price.status_code == 400


def test_seed_parses_comma_fees_and_non_resident_filter(security_app):
    from decimal import Decimal
    from seed import seed_all

    flask_app, _, _, _ = security_app
    with flask_app.app_context():
        seed_all()
        nnp = db.session.scalar(
            db.select(Destination).filter_by(slug="nairobi-national-park")
        )
        assert nnp is not None
        citizen_adult = [
            f
            for f in nnp.fees
            if f.visitor_category == "citizen" and f.age_group == "adult"
        ]
        assert any(f.amount == Decimal("1000.00") for f in citizen_adult)

    client = flask_app.test_client()
    hyphen = client.get("/api/v1/destinations?visitor_category=non-resident")
    underscore = client.get("/api/v1/destinations?visitor_category=non_resident")
    assert hyphen.status_code == 200
    assert underscore.status_code == 200
    assert hyphen.get_json()["pagination"]["total"] == underscore.get_json()["pagination"]["total"]
    assert hyphen.get_json()["pagination"]["total"] > 0
