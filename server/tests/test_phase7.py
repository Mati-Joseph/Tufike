from datetime import timedelta
import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import User
from auth_utils import hash_password


@pytest.fixture
def auth_app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()
        regular = User(
            email="mwangi@example.com",
            full_name="Mwangi Kariuki",
            password_hash=hash_password("StrongPass123"),
            role="user",
            privacy_consent=True,
        )
        admin = User(
            email="admin@tufike.ke",
            full_name="Tufike Admin",
            password_hash=hash_password("AdminPass123"),
            role="admin",
            privacy_consent=True,
        )
        db.session.add_all([regular, admin])
        db.session.commit()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(auth_app):
    return auth_app.test_client()


def test_register_requires_privacy_consent_and_hides_password_hash(client):
    no_consent = client.post(
        "/api/v1/auth/register",
        json={
            "email": "njeri@example.com",
            "full_name": "Njeri Kamau",
            "password": "Password123",
            "privacy_consent": False,
        },
    )
    assert no_consent.status_code == 400

    ok_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "njeri@example.com",
            "full_name": "Njeri Kamau",
            "password": "Password123",
            "privacy_consent": True,
        },
    )
    assert ok_res.status_code == 201
    body = ok_res.get_json()
    assert "access_token" in body
    assert "password_hash" not in body["user"]
    assert body["user"]["role"] == "user"
    assert body["user"]["privacy_consent"] is True


def test_login_wrong_password_returns_401(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "mwangi@example.com", "password": "WrongPassword!"},
    )
    assert res.status_code == 401
    assert "error" in res.get_json()


def test_expired_token_returns_401(client, auth_app):
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).filter_by(email="mwangi@example.com"))
        expired_token = create_access_token(
            identity=str(user.id), expires_delta=timedelta(seconds=-10)
        )

    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401


def test_wrong_role_returns_403_and_admin_passes(client, auth_app):
    login_user = client.post(
        "/api/v1/auth/login",
        json={"email": "mwangi@example.com", "password": "StrongPass123"},
    )
    user_token = login_user.get_json()["access_token"]

    forbidden = client.get(
        "/api/v1/auth/admin-check",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert forbidden.status_code == 403

    login_admin = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@tufike.ke", "password": "AdminPass123"},
    )
    admin_token = login_admin.get_json()["access_token"]

    allowed = client.get(
        "/api/v1/auth/admin-check",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 200
