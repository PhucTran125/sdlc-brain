"""Mô hình dữ liệu của API máy chủ Git và token cá nhân."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from .schemas import Out


class GitServerIn(BaseModel):
    kind: Literal["gitlab", "github"]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    base_url: str = Field(min_length=1, max_length=300)


class GitServerOut(Out):
    id: int
    kind: Literal["gitlab", "github"]
    name: str
    base_url: str


class GitTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=600)


class GitTokenOut(Out):
    server_id: int
    username: str
    hint: str
    expires_at: dt.date | None
    updated_at: dt.datetime
