import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth.db")
os.environ.setdefault("JWT_SECRET", "test-secret")

from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app

Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_check_email_available():
    r = client.get("/api/v1/auth/check-email", params={"email": "new@example.com"})
    assert r.status_code == 200
    assert r.json()["available"] is True


def test_register_and_login():
    email = "user@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "securepass1", "full_name": "Test User"},
    )
    r = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "securepass1"},
    )
    assert r.status_code == 200
    assert "access_token" in r.json()
