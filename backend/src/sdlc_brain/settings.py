"""Cấu hình theo 12-factor: mọi giá trị đọc từ biến môi trường (tiền tố KB_)."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KB_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc"
    raw_store_dir: str = "data/raw"
    guard_config: str | None = "config/guard.yaml"
    max_upload_bytes: int = 25 * 1024 * 1024
    max_files_per_submission: int = 20
    auth_mode: Literal["dev", "password"] = "dev"
    dev_user: str = "dev-ba"
    cookie_secure: bool = True
    rate_limit: bool = True
    secret_key: str | None = None
    budget_usd_per_submission: float = 5.0
    guard_needs_qualification: bool = True
    demo_replay: str | None = None
    allowed_origins: Annotated[list[str], NoDecode] = []
    git_host: Literal["gitlab", "github", "none"] = "none"
    git_base_url: str | None = None
    git_credential_env: str = "KB_GIT_TOKEN"
    git_project: str | None = None
    git_base_branch: str = "main"
    log_level: str = "INFO"
    otlp_endpoint: str | None = None
    worker_poll_seconds: float = 1.0
    job_visibility_seconds: int = 600

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def split_list(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if text.startswith("["):
            return json.loads(text)
        return [part.strip() for part in text.split(",") if part.strip()]

    def problems(self) -> list[str]:
        if self.auth_mode == "password" and len(self.secret_key or "") < 32:
            return ["KB_SECRET_KEY cần ít nhất 32 ký tự để mã hóa token lưu trong ứng dụng"]
        return []


@lru_cache
def get_settings() -> Settings:
    return Settings()
