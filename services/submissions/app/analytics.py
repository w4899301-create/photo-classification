from datetime import datetime, timedelta, timezone

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.database import is_sqlite
from app.models import Submission


def _count_recent_submissions(db: Session) -> int:
    if is_sqlite():
        # SQLite: compare against stored UTC timestamps from server_default
        return (
            db.execute(
                text(
                    "SELECT COUNT(*) FROM submissions "
                    "WHERE created_at >= datetime('now', '-7 days')"
                )
            ).scalar()
            or 0
        )
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    return db.query(func.count(Submission.id)).filter(Submission.created_at >= week_ago).scalar() or 0


def admin_dashboard_stats(db: Session) -> dict:
    total = db.query(func.count(Submission.id)).scalar() or 0
    if total == 0:
        return {
            "total_submissions": 0,
            "average_age": None,
            "by_gender": [],
            "by_country": [],
            "by_classification": [],
            "submissions_last_7_days": 0,
        }

    avg_age = db.query(func.avg(Submission.age)).scalar()

    by_gender = (
        db.query(Submission.gender, func.count(Submission.id))
        .group_by(Submission.gender)
        .order_by(func.count(Submission.id).desc())
        .all()
    )
    by_country = (
        db.query(Submission.country_of_origin, func.count(Submission.id))
        .group_by(Submission.country_of_origin)
        .order_by(func.count(Submission.id).desc())
        .limit(10)
        .all()
    )
    by_classification = (
        db.query(Submission.classification_label, func.count(Submission.id))
        .group_by(Submission.classification_label)
        .order_by(func.count(Submission.id).desc())
        .limit(10)
        .all()
    )

    recent = _count_recent_submissions(db)

    return {
        "total_submissions": total,
        "average_age": round(float(avg_age), 1) if avg_age else None,
        "by_gender": [{"gender": g, "count": c} for g, c in by_gender],
        "by_country": [{"country": co, "count": c} for co, c in by_country],
        "by_classification": [{"label": lbl, "count": c} for lbl, c in by_classification],
        "submissions_last_7_days": recent,
    }
