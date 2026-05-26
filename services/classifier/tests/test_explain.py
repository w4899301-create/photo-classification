from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_labels_and_explain():
    r = client.get("/api/v1/labels")
    assert r.status_code == 200
    assert "taxonomy" in r.json()
    r2 = client.get("/api/v1/explain/portrait_bright_high_detail")
    assert r2.status_code == 200
    assert "human_readable" in r2.json()
