from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend settings, read from environment variables (PRD 12.7)."""

    # An empty value counts as unset: Render and docker-compose pass one for what nobody filled in.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql+psycopg://lablint:lablint@localhost:5432/lablint"
    log_level: str = "INFO"

    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: SecretStr | None = None
    llm_models: str = ""  # comma-separated, tried in order
    # A second provider, optional. Its models are offered next to the first one's.
    llm2_base_url: str | None = None
    llm2_api_key: SecretStr | None = None
    llm2_models: str = ""

    # Reserved for login in the auth-courses feature, postponed by ADR-14; nothing reads it yet.
    session_secret: SecretStr | None = None
    upload_token_secret: SecretStr | None = None
    # Sent by the Vercel rewrite as x-origin-secret (frontend/vercel.json), the same value on both
    # sides. A request carrying it came through Vercel, which rate limiting relies on.
    origin_secret: SecretStr | None = None

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        # Neon and Render hand out postgres:// URLs; SQLAlchemy would pick psycopg2 for those.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
