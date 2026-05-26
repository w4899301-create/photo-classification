import io

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def test_classify():
    img = Image.new("RGB", (400, 300), color=(200, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    r = client.post(
        "/api/v1/classify",
        files={"file": ("test.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r.status_code == 200
    data = r.json()
    assert "label" in data
    assert data["confidence"] > 0
