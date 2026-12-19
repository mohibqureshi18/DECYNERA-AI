from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "DECYNERA AI"
    environment: str = "development"
    api_prefix: str = "/api"
    version: str = "0.3.0"

    database_url: str = "postgresql+psycopg://decynera:decynera@localhost:5432/decynera"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:5173"
    secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8
    max_upload_mb: int = 200  # the Kaggle file is ~86 MB
    # Files wait here until the worker processes them; trained models are saved here.
    upload_dir: str = "var/uploads"
    model_dir: str = "var/models"
    # true = run background jobs inline (tests, or local runs without a Celery worker).
    celery_eager: bool = False

    # When true, endpoints return clearly-labelled simulated data (spec section 16).
    mock_mode: bool = True
    openai_api_key: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
