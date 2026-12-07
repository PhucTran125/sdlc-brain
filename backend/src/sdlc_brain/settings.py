"""Cấu hình theo 12-factor: mọi giá trị đọc từ biến môi trường (tiền tố KB_)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KB_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc"
    raw_store_dir: str = "data/raw"
    llm_config: str = "config/llm.yaml"
    guard_config: str | None = "config/guard.yaml"
    llm_cache_dir: str | None = None
    max_upload_bytes: int = 25 * 1024 * 1024
    max_files_per_submission: int = 20
    auth_mode: Literal["dev", "oauth"] = "dev"
    dev_user: str = "dev-ba"
    oauth_client_id: str | None = None
    oauth_client_secret: str | None = None
    session_key: str | None = None
    secret_key: str | None = None
    admins: list[str] = []
    budget_usd_per_submission: float = 5.0
    guard_needs_qualification: bool = True
    demo_replay: str | None = None
    allowed_origins: list[str] = []
    git_host: Literal["gitlab", "github", "none"] = "none"
    git_base_url: str | None = None
    git_credential_env: str = "KB_GIT_TOKEN"
    git_project: str | None = None
    git_base_branch: str = "main"
    log_level: str = "INFO"
    otlp_endpoint: str | None = None
    worker_poll_seconds: float = 1.0
    job_visibility_seconds: int = 600


@lru_cache
def get_settings() -> Settings:
    return Settings()
