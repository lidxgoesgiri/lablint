"""Settings of the runs-api feature, read from environment variables."""

import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class RunSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    storage_dir: Path = Path(tempfile.gettempdir()) / "lablint-uploads"
    frontend_origin: str = "http://localhost:3000"  # origins that may PUT uploads, comma-separated
    file_retention_hours: float = 24.0
    # Days a submission is kept with its runs, and an extraction cache entry after its last read.
    # 0 or less keeps them.
    run_retention_days: int = 30
    cache_retention_days: int = 30
    upload_token_ttl_s: int = 300
    submissions_per_hour: int = 20  # per client IP
    uploads_per_hour: int = 60  # per client IP
    run_edits_per_hour: int = 120  # per client IP: claim saves, confirmations and deletions
    run_workers: int = 2
    cleanup_interval_s: float = 600.0


@lru_cache
def get_run_settings() -> RunSettings:
    return RunSettings()
