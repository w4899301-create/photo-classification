import os

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_AUTH_DB = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "dev_auth.db"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Default to SQLite for local dev; use PostgreSQL in Docker via DATABASE_URL
    database_url: str = f"sqlite:///{_DEFAULT_AUTH_DB.replace(chr(92), '/')}"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    service_name: str = "auth-service"


settings = Settings()
