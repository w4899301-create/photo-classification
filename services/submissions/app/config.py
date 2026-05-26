import os

from pydantic_settings import BaseSettings, SettingsConfigDict

_SERVICE_DIR = os.path.dirname(os.path.dirname(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SERVICE_DIR, "..", ".."))
_DEFAULT_SUB_DB = os.path.join(_SERVICE_DIR, "dev_submissions.db")
_DEFAULT_UPLOADS = os.path.join(_PROJECT_ROOT, "dev_uploads")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Default to SQLite for local dev; use PostgreSQL in Docker via DATABASE_URL
    database_url: str = f"sqlite:///{_DEFAULT_SUB_DB.replace(chr(92), '/')}"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    auth_service_url: str = "http://auth-service:8001"
    classifier_service_url: str = "http://127.0.0.1:8003"

    s3_endpoint: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "photos"
    s3_region: str = "us-east-1"
    s3_public_base_url: str = "http://localhost:9000/photos"
    use_local_storage: bool = True
    local_storage_dir: str = _DEFAULT_UPLOADS

    max_submissions_per_user: int = 10
    max_photo_size_mb: int = 5
    allowed_image_extensions: str = "jpg,jpeg,png,webp"
    min_submission_age: int = 16
    max_submission_age: int = 120
    rate_limit_submissions_per_hour: int = 100
    block_duplicate_photos: bool = True
    duplicate_hash_threshold: int = 5

    service_name: str = "submission-service"


settings = Settings()
