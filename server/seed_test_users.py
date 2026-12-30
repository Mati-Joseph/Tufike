from datetime import datetime, timezone
from getpass import getpass

from app import app
from auth_utils import hash_password
from extensions import db
from models import User

USERS = [
    ("admin@example.com", "Test Admin", "admin"),
    ("owner@example.com", "Test Owner", "user"),
    ("member@example.com", "Test Member", "user"),
]

with app.app_context():
    print("Database host:", db.engine.url.host)
    if input("Type 'staging' if this is the staging host: ") != "staging":
        raise SystemExit("Aborted.")

    password = getpass("Password for test users (12+ chars): ")
    if len(password) < 12:
        raise SystemExit("Too short.")

    for email, name, role in USERS:
        if User.query.filter_by(email=email).first():
            print("exists:", email)
            continue
        db.session.add(
            User(
                email=email,
                full_name=name,
                role=role,
                password_hash=hash_password(password),
                privacy_consent=True,
                consent_timestamp=datetime.now(timezone.utc),
            )
        )
        print("added:", email, role)
    db.session.commit()
