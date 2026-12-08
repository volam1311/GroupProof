from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GROUPPROOF_", extra="ignore")

    database_url: str = "postgresql+psycopg://groupproof:groupproof@localhost:5432/groupproof"
    secret_key: str = "change-me-in-production"
    # Fernet key for encrypting GitHub tokens at rest. Generated from secret_key when empty.
    encryption_key: str = ""
    # Render sets RENDER_EXTERNAL_URL, which is the right value for both when the backend serves the frontend.
    public_base_url: str = Field(
        "http://localhost:8000",
        validation_alias=AliasChoices("GROUPPROOF_PUBLIC_BASE_URL", "RENDER_EXTERNAL_URL"),
    )
    frontend_origin: str = Field(
        "http://localhost:5173",
        validation_alias=AliasChoices("GROUPPROOF_FRONTEND_ORIGIN", "RENDER_EXTERNAL_URL"),
    )
    # Built frontend to serve from the backend, for single-service hosting. Empty means Vite serves it.
    frontend_dist: str = ""
    cookie_secure: bool = False
    session_hours: int = 24 * 14
    invite_days: int = 14
    github_api_url: str = "https://api.github.com"
    # On serverless hosts work cannot continue after the response, so webhooks are applied
    # before replying and connections are not pooled between invocations.
    serverless: bool = False

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
