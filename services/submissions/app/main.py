from contextlib import asynccontextmanager

import logging

from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = logging.getLogger(__name__)

from app.config import settings
from app.database import engine, init_db, is_sqlite
from app.routes import router
from app.storage import ensure_bucket


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    try:
        ensure_bucket()
    except Exception:
        pass
    yield


app = FastAPI(
    title="Submission Service",
    description="Profile submissions with photo storage, classification, and admin APIs.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1", tags=["submissions"])


@app.exception_handler(OperationalError)
async def db_schema_error(_request: Request, exc: OperationalError):
    logger.exception("Database error")
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "Database schema error. Stop the service, delete dev_submissions.db "
                "or run init_db, then restart (python scripts/start_dev.py)."
            ),
            "error": str(exc.orig) if exc.orig else str(exc),
        },
    )


@app.exception_handler(Exception)
async def unhandled_error(_request: Request, exc: Exception):
    if isinstance(exc, StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    logger.exception("Unhandled error")
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "type": type(exc).__name__},
    )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": settings.service_name,
        "database": "sqlite" if is_sqlite() else "postgresql",
    }


@app.get("/api/v1/safety-rules")
def safety_rules():
    """Document active safety configuration for operators and reviewers."""
    return {
        "max_submissions_per_user": settings.max_submissions_per_user,
        "max_photo_size_mb": settings.max_photo_size_mb,
        "allowed_image_extensions": settings.allowed_image_extensions,
        "min_submission_age": settings.min_submission_age,
        "max_submission_age": settings.max_submission_age,
        "rate_limit_submissions_per_hour": settings.rate_limit_submissions_per_hour,
        "block_duplicate_photos": settings.block_duplicate_photos,
        "duplicate_hash_threshold": settings.duplicate_hash_threshold,
    }
