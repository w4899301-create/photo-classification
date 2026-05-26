"""Create default admin user. Run after auth-service database is ready."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "auth"))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import User
from app.security import hash_password

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://platform:platform@localhost:5432/auth_db"
)
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "adminpass123")
ADMIN_NAME = os.environ.get("ADMIN_NAME", "Platform Admin")

engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
db = Session()

existing = db.query(User).filter(User.email == ADMIN_EMAIL.lower()).first()
if existing:
    existing.is_admin = True
    db.commit()
    print(f"Admin flag set for {ADMIN_EMAIL}")
else:
    user = User(
        email=ADMIN_EMAIL.lower(),
        hashed_password=hash_password(ADMIN_PASSWORD),
        full_name=ADMIN_NAME,
        is_admin=True,
    )
    db.add(user)
    db.commit()
    print(f"Admin user created: {ADMIN_EMAIL}")
