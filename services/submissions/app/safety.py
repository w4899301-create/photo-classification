from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.image_hash import compute_image_hash, hamming_distance
from app.models import Submission, SubmissionRateLimit


def allowed_extensions() -> set[str]:
    return {e.strip().lower() for e in settings.allowed_image_extensions.split(",") if e.strip()}


def validate_submission_metadata(age: int) -> None:
    if age < settings.min_submission_age or age > settings.max_submission_age:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Age must be between {settings.min_submission_age} and {settings.max_submission_age}",
        )


async def validate_photo_upload(file: UploadFile) -> tuple[bytes, str]:
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename required")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_extensions():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Allowed image types: {settings.allowed_image_extensions}",
        )
    content = await file.read()
    max_bytes = settings.max_photo_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Photo exceeds {settings.max_photo_size_mb} MB limit",
        )
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
    content_type = file.content_type or f"image/{ext}"
    return content, ext if ext else "jpg"


def enforce_no_duplicate_photo(db: Session, content: bytes) -> str:
    """Return perceptual hash; reject if a visually similar image already exists."""
    photo_hash = compute_image_hash(content)
    if not settings.block_duplicate_photos:
        return photo_hash

    existing = (
        db.query(Submission.photo_hash)
        .filter(Submission.photo_hash.isnot(None))
        .all()
    )
    for (stored,) in existing:
        if stored and hamming_distance(photo_hash, stored) <= settings.duplicate_hash_threshold:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This photo appears to be a duplicate of an existing submission",
            )
    return photo_hash


def get_rate_limit_remaining(db: Session, user_id: int) -> tuple[int, int]:
    """Return (remaining_this_hour, hourly_limit) after a successful submission."""
    now = _now_utc()
    window_start = now.replace(minute=0, second=0, microsecond=0)
    row = (
        db.query(SubmissionRateLimit)
        .filter(
            SubmissionRateLimit.user_id == user_id,
            SubmissionRateLimit.window_start == window_start,
        )
        .first()
    )
    used = row.count if row else 0
    limit = settings.rate_limit_submissions_per_hour
    return max(0, limit - used), limit


def get_user_quota(db: Session, user_id: int) -> dict:
    used = db.query(Submission).filter(Submission.user_id == user_id).count()
    max_sub = settings.max_submissions_per_user
    remaining_hour, hour_limit = get_rate_limit_remaining(db, user_id)
    return {
        "submissions_used": used,
        "submissions_max": max_sub,
        "submissions_remaining": max(0, max_sub - used),
        "hourly_limit": hour_limit,
        "hourly_remaining": remaining_hour,
    }


def enforce_submission_quota(db: Session, user_id: int) -> None:
    count = db.query(Submission).filter(Submission.user_id == user_id).count()
    if count >= settings.max_submissions_per_user:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Maximum {settings.max_submissions_per_user} submissions per user reached",
        )


def _now_utc() -> datetime:
    """Naive UTC for SQLite; aware UTC for PostgreSQL."""
    from app.database import is_sqlite

    now = datetime.now(timezone.utc)
    if is_sqlite():
        return now.replace(tzinfo=None)
    return now


def enforce_rate_limit(db: Session, user_id: int) -> None:
    now = _now_utc()
    window_start = now.replace(minute=0, second=0, microsecond=0)
    row = (
        db.query(SubmissionRateLimit)
        .filter(
            SubmissionRateLimit.user_id == user_id,
            SubmissionRateLimit.window_start == window_start,
        )
        .first()
    )
    if row is None:
        row = SubmissionRateLimit(user_id=user_id, window_start=window_start, count=0)
        db.add(row)
        db.flush()
    if row.count >= settings.rate_limit_submissions_per_hour:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit: {settings.rate_limit_submissions_per_hour} submissions per hour",
        )
    row.count += 1
    db.commit()

    cutoff = _now_utc() - timedelta(hours=48)
    db.query(SubmissionRateLimit).filter(SubmissionRateLimit.window_start < cutoff).delete()
    db.commit()
