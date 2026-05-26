from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        Index("ix_submissions_user_id", "user_id"),
        Index("ix_submissions_age", "age"),
        Index("ix_submissions_gender", "gender"),
        Index("ix_submissions_place_of_living", "place_of_living"),
        Index("ix_submissions_country_of_origin", "country_of_origin"),
        Index("ix_submissions_created_at", "created_at"),
        Index("ix_submissions_photo_hash", "photo_hash"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    place_of_living: Mapped[str] = mapped_column(String(255), nullable=False)
    gender: Mapped[str] = mapped_column(String(50), nullable=False)
    country_of_origin: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    photo_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    photo_hash: Mapped[str | None] = mapped_column(String(16), nullable=True)
    classification_label: Mapped[str] = mapped_column(String(128), nullable=False)
    classification_confidence: Mapped[float] = mapped_column(nullable=False)
    classification_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SubmissionRateLimit(Base):
    """Tracks hourly submission counts per user for rate limiting."""

    __tablename__ = "submission_rate_limits"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
