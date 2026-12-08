import pytest
from sqlalchemy import event

from app import create_app
from extensions import db
from models import Destination
from seed import seed_all


@pytest.fixture
def seeded_app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()
        seed_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(seeded_app):
    return seeded_app.test_client()


def test_counties_and_categories_endpoints(client):
    counties_res = client.get("/api/v1/counties")
    assert counties_res.status_code == 200
    counties_data = counties_res.get_json()
    assert counties_data["count"] == 47
    assert len(counties_data["data"]) == 47

    cats_res = client.get("/api/v1/categories")
    assert cats_res.status_code == 200
    cats_data = cats_res.get_json()
    assert cats_data["count"] >= 1
    assert len(cats_data["data"]) >= 1


def test_destinations_pagination_and_max_per_page(client):
    res = client.get("/api/v1/destinations?page=1&per_page=500")
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["pagination"]["per_page"] == 50
    assert payload["pagination"]["max_per_page"] == 50
    assert len(payload["data"]) <= 50


def test_destinations_filters_county_category_search_and_price(client):
    by_county = client.get("/api/v1/destinations?county=meru")
    assert by_county.status_code == 200
    for item in by_county.get_json()["data"]:
        assert item["county"]["slug"] == "meru"

    by_cat = client.get("/api/v1/destinations?category=waterfalls")
    assert by_cat.status_code == 200
    for item in by_cat.get_json()["data"]:
        slugs = [c["slug"] for c in item["categories"]]
        assert "waterfalls" in slugs

    by_search = client.get("/api/v1/destinations?q=Ngare")
    assert by_search.status_code == 200
    assert any("Ngare" in item["name"] for item in by_search.get_json()["data"])

    by_price = client.get(
        "/api/v1/destinations?visitor_category=citizen&min_price=100&max_price=5000"
    )
    assert by_price.status_code == 200
    assert isinstance(by_price.get_json()["data"], list)


def test_destinations_sorting_and_detail_endpoint(client, seeded_app):
    asc_dist = client.get("/api/v1/destinations?sort=distance")
    assert asc_dist.status_code == 200
    distances = [
        d["distance_from_nairobi_km"]
        for d in asc_dist.get_json()["data"]
        if d["distance_from_nairobi_km"] is not None
    ]
    assert distances == sorted(distances)

    with seeded_app.app_context():
        dest = db.session.scalar(
            db.select(Destination).filter_by(slug="ngare-ndare-forest")
        )
        assert dest is not None
        dest_id = dest.id

    detail_res = client.get(f"/api/v1/destinations/{dest_id}")
    assert detail_res.status_code == 200
    detail = detail_res.get_json()["data"]
    assert detail["slug"] == "ngare-ndare-forest"
    assert "fees" in detail
    assert "activities" in detail
    assert "guides" in detail
    assert "images" in detail

    missing_res = client.get("/api/v1/destinations/999999")
    assert missing_res.status_code == 404
    assert "error" in missing_res.get_json()


def test_list_destinations_avoids_n_plus_one_queries(client, seeded_app):
    query_count = {"count": 0}
    engine = db.engine

    def before_cursor_execute(
        conn, cursor, statement, parameters, context, executemany
    ):
        query_count["count"] += 1

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        res = client.get("/api/v1/destinations?page=1&per_page=20")
        assert res.status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)

    # Bounded query count regardless of returning 20 destinations
    assert query_count["count"] <= 10


def test_openapi_and_swagger_docs_routes(client):
    spec_res = client.get("/api/v1/openapi.json")
    assert spec_res.status_code == 200
    assert "/api/v1/destinations" in spec_res.get_json()["paths"]

    docs_res = client.get("/api/v1/docs")
    assert docs_res.status_code == 200
    assert (
        "swagger-ui" in docs_res.get_json()
        if docs_res.content_type == "application/json"
        else "swagger-ui" in docs_res.get_data(as_text=True)
    )
