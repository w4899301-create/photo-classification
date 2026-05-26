import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import JSONResponse
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.analytics import admin_dashboard_stats
from app.query_helpers import ilike
from app.classifier_client import classify_image
from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import Submission
from app.safety import (
    enforce_no_duplicate_photo,
    enforce_rate_limit,
    enforce_submission_quota,
    get_rate_limit_remaining,
    get_user_quota,
    validate_photo_upload,
    validate_submission_metadata,
)
from app.schemas import (
    AdminStatsResponse,
    Gender,
    SubmissionCreateResponse,
    SubmissionListItem,
    UserSubmissionSummary,
)
from app.security import TokenUser
from app.storage import upload_photo

router = APIRouter()
user_router = APIRouter()
admin_router = APIRouter()


@user_router.post(
    "/submissions",
    response_model=SubmissionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_submission(
    response: Response,
    name: str = Form(..., min_length=1, max_length=255),
    age: int = Form(..., ge=1, le=150),
    place_of_living: str = Form(..., min_length=1, max_length=255),
    gender: Gender = Form(...),
    country_of_origin: str = Form(..., min_length=1, max_length=255),
    description: str | None = Form(None),
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: TokenUser = Depends(get_current_user),
):
    validate_submission_metadata(age)
    enforce_submission_quota(db, current_user.user_id)
    enforce_rate_limit(db, current_user.user_id)
    content, ext = await validate_photo_upload(photo)
    photo_hash = enforce_no_duplicate_photo(db, content)
    classification = await classify_image(content, photo.filename or f"upload.{ext}")
    object_key, photo_url = upload_photo(content, photo.content_type or f"image/{ext}", ext)
    submission = Submission(
        user_id=current_user.user_id,
        name=name,
        age=age,
        place_of_living=place_of_living,
        gender=gender.value,
        country_of_origin=country_of_origin,
        description=description,
        photo_object_key=object_key,
        photo_url=photo_url,
        photo_hash=photo_hash,
        classification_label=classification["label"],
        classification_confidence=float(classification["confidence"]),
        classification_details=classification.get("details"),
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    remaining, limit = get_rate_limit_remaining(db, current_user.user_id)
    response.headers["X-RateLimit-Limit"] = str(limit)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    quota = get_user_quota(db, current_user.user_id)
    response.headers["X-Submission-Quota-Remaining"] = str(quota["submissions_remaining"])
    return submission


@user_router.get("/submissions/me", response_model=list[SubmissionListItem])
def my_submissions(
    db: Session = Depends(get_db),
    current_user: TokenUser = Depends(get_current_user),
):
    rows = (
        db.query(Submission)
        .filter(Submission.user_id == current_user.user_id)
        .order_by(Submission.created_at.desc())
        .all()
    )
    return rows


@user_router.get("/submissions/me/summary", response_model=UserSubmissionSummary)
def my_submission_summary(
    db: Session = Depends(get_db),
    current_user: TokenUser = Depends(get_current_user),
):
    quota = get_user_quota(db, current_user.user_id)
    latest = (
        db.query(Submission)
        .filter(Submission.user_id == current_user.user_id)
        .order_by(Submission.created_at.desc())
        .first()
    )
    return UserSubmissionSummary(
        **quota,
        latest_classification=latest.classification_label if latest else None,
        latest_submitted_at=latest.created_at if latest else None,
    )


@admin_router.get("/admin/stats", response_model=AdminStatsResponse)
def admin_stats(db: Session = Depends(get_db), _: TokenUser = Depends(require_admin)):
    return admin_dashboard_stats(db)


@admin_router.get("/admin/submissions/export")
def export_submissions_csv(
    min_age: int | None = Query(None, ge=0),
    max_age: int | None = Query(None, ge=0),
    gender: str | None = Query(None),
    place_of_living: str | None = Query(None),
    country_of_origin: str | None = Query(None),
    db: Session = Depends(get_db),
    _: TokenUser = Depends(require_admin),
):
    q = db.query(Submission)
    if min_age is not None:
        q = q.filter(Submission.age >= min_age)
    if max_age is not None:
        q = q.filter(Submission.age <= max_age)
    if gender:
        q = q.filter(Submission.gender == gender.lower())
    if place_of_living:
        q = q.filter(ilike(Submission.place_of_living, place_of_living))
    if country_of_origin:
        q = q.filter(ilike(Submission.country_of_origin, country_of_origin))
    rows = q.order_by(Submission.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "user_id",
            "name",
            "age",
            "gender",
            "place_of_living",
            "country_of_origin",
            "description",
            "photo_url",
            "classification_label",
            "classification_confidence",
            "created_at",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.id,
                r.user_id,
                r.name,
                r.age,
                r.gender,
                r.place_of_living,
                r.country_of_origin,
                r.description or "",
                r.photo_url,
                r.classification_label,
                r.classification_confidence,
                r.created_at.isoformat() if r.created_at else "",
            ]
        )
    buffer.seek(0)
    from datetime import timezone

    filename = f"submissions_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@admin_router.get("/admin/submissions", response_model=list[SubmissionListItem])
def list_submissions_admin(
    min_age: int | None = Query(None, ge=0),
    max_age: int | None = Query(None, ge=0),
    gender: str | None = Query(None),
    place_of_living: str | None = Query(None),
    country_of_origin: str | None = Query(None),
    q: str | None = Query(None, description="Search name, location, country, or description"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: TokenUser = Depends(require_admin),
):
    query = db.query(Submission)
    if min_age is not None:
        query = query.filter(Submission.age >= min_age)
    if max_age is not None:
        query = query.filter(Submission.age <= max_age)
    if gender:
        query = query.filter(Submission.gender == gender.lower())
    if place_of_living:
        query = query.filter(ilike(Submission.place_of_living, place_of_living))
    if country_of_origin:
        query = query.filter(ilike(Submission.country_of_origin, country_of_origin))
    if q:
        query = query.filter(
            or_(
                ilike(Submission.name, q),
                ilike(Submission.place_of_living, q),
                ilike(Submission.country_of_origin, q),
                ilike(Submission.description, q),
                ilike(Submission.classification_label, q),
            )
        )
    return query.order_by(Submission.created_at.desc()).offset(skip).limit(limit).all()


@admin_router.get("/admin/submissions/{submission_id}", response_model=SubmissionCreateResponse)
def get_submission_admin(
    submission_id: int,
    db: Session = Depends(get_db),
    _: TokenUser = Depends(require_admin),
):
    row = db.query(Submission).filter(Submission.id == submission_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return row


router.include_router(user_router)
router.include_router(admin_router)
