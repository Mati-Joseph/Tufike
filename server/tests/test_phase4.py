import pytest

from app import create_app
from extensions import db
from models import (
    Activity,
    Category,
    County,
    Destination,
    DestinationImage,
    Fee,
    Guide,
    Pitstop,
)
from seed import seed_all


@pytest.fixture
def test_app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(test_app):
    return test_app.test_client()


def test_not_found_returns_standard_error_json(client):
    res = client.get("/api/nonexistent-endpoint")
    assert res.status_code == 404
    payload = res.get_json()
    assert "error" in payload
    assert payload["error"]["code"] == 404
    assert "message" in payload["error"]


def test_seed_all_populates_tables_and_is_idempotent(test_app):
    with test_app.app_context():
        first_inserted = seed_all()
        assert first_inserted["counties"] > 0
        assert first_inserted["categories"] > 0
        assert first_inserted["destinations"] > 0
        assert first_inserted["activities"] > 0
        assert first_inserted["fees"] > 0
        assert first_inserted["destination_images"] > 0
        assert first_inserted["guides"] > 0
        assert first_inserted["pitstops"] > 0

        total_after_first = {
            "counties": db.session.scalar(
                db.select(db.func.count()).select_from(County)
            ),
            "categories": db.session.scalar(
                db.select(db.func.count()).select_from(Category)
            ),
            "destinations": db.session.scalar(
                db.select(db.func.count()).select_from(Destination)
            ),
            "activities": db.session.scalar(
                db.select(db.func.count()).select_from(Activity)
            ),
            "fees": db.session.scalar(db.select(db.func.count()).select_from(Fee)),
            "images": db.session.scalar(
                db.select(db.func.count()).select_from(DestinationImage)
            ),
            "guides": db.session.scalar(db.select(db.func.count()).select_from(Guide)),
            "pitstops": db.session.scalar(
                db.select(db.func.count()).select_from(Pitstop)
            ),
        }

        # Running seed_all a second time must not duplicate rows
        second_inserted = seed_all()
        for v in second_inserted.values():
            assert v == 0

        assert (
            db.session.scalar(db.select(db.func.count()).select_from(County))
            == total_after_first["counties"]
        )
        assert (
            db.session.scalar(db.select(db.func.count()).select_from(Destination))
            == total_after_first["destinations"]
        )
        assert (
            db.session.scalar(db.select(db.func.count()).select_from(Fee))
            == total_after_first["fees"]
        )


def test_relationships_and_nullable_fee_amount(test_app):
    with test_app.app_context():
        seed_all()
        dest = db.session.scalar(
            db.select(Destination).filter_by(slug="ngare-ndare-forest")
        )
        assert dest is not None
        assert dest.county.slug == "meru"
        assert len(dest.categories) >= 1
        assert len(dest.activities) >= 1
        assert len(dest.fees) >= 1
        assert len(dest.guides) >= 1
        assert len(dest.images) >= 1

        # Nullable amount in fees.csv should remain None without failing
        unpriced_fees = [f for f in dest.fees if f.amount is None]
        assert len(unpriced_fees) >= 1
