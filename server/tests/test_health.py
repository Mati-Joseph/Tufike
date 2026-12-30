from app import create_app


def test_health_endpoint():
    app = create_app("testing")
    client = app.test_client()
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_cors_allows_configured_origin_only():
    app = create_app("testing")
    client = app.test_client()
    allowed_origin = app.config["CORS_ORIGINS"][0]

    allowed = client.get("/health", headers={"Origin": allowed_origin})
    blocked = client.get("/health", headers={"Origin": "https://not-allowed.example"})

    assert allowed.headers["Access-Control-Allow-Origin"] == allowed_origin
    assert "Access-Control-Allow-Origin" not in blocked.headers
