from app import create_app


def test_health_endpoint():
    app = create_app("testing")
    client = app.test_client()
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"
