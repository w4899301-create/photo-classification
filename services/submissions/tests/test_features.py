import os

os.environ["JWT_SECRET"] = "test-secret"
os.environ["DATABASE_URL"] = "sqlite:///./test_features.db"
os.environ["BLOCK_DUPLICATE_PHOTOS"] = "false"

from fastapi.testclient import TestClient
from jose import jwt

from app.config import settings
from app.database import Base, engine
from app.image_hash import compute_image_hash, hamming_distance
from app.main import app

settings.jwt_secret = "test-secret"
Base.metadata.create_all(bind=engine)
client = TestClient(app)


def _admin_token():
    return jwt.encode(
        {"sub": "a@t.com", "user_id": 1, "is_admin": True, "exp": 9999999999},
        "test-secret",
        algorithm="HS256",
    )


def test_image_hash_distance():
    h1 = "0000000000000000"
    h2 = "0000000000000001"
    assert hamming_distance(h1, h2) == 1


def test_admin_stats_requires_admin():
    user = jwt.encode(
        {"sub": "u@t.com", "user_id": 2, "is_admin": False, "exp": 9999999999},
        "test-secret",
        algorithm="HS256",
    )
    r = client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {user}"})
    assert r.status_code == 403


def test_admin_stats_ok():
    r = client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {_admin_token()}"})
    assert r.status_code == 200
    assert "total_submissions" in r.json()


def test_user_summary():
    token = jwt.encode(
        {"sub": "u@t.com", "user_id": 2, "is_admin": False, "exp": 9999999999},
        "test-secret",
        algorithm="HS256",
    )
    r = client.get("/api/v1/submissions/me/summary", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert "submissions_max" in r.json()
