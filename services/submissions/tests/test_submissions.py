import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_submissions.db")
os.environ["JWT_SECRET"] = "test-secret"

from fastapi.testclient import TestClient
from jose import jwt

from app.config import settings
from app.database import Base, engine
from app.main import app

settings.jwt_secret = "test-secret"

Base.metadata.create_all(bind=engine)
client = TestClient(app)


def _token(is_admin: bool = False) -> str:
    return jwt.encode(
        {"sub": "u@test.com", "user_id": 1, "is_admin": is_admin, "exp": 9999999999},
        "test-secret",
        algorithm="HS256",
    )


def test_health_and_safety_rules():
    assert client.get("/health").json()["status"] == "ok"
    rules = client.get("/api/v1/safety-rules").json()
    assert "max_submissions_per_user" in rules


def test_admin_requires_role():
    r = client.get(
        "/api/v1/admin/submissions",
        headers={"Authorization": f"Bearer {_token(False)}"},
    )
    assert r.status_code == 403
