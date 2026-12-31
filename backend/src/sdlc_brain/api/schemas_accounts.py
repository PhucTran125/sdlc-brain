"""Mô hình dữ liệu của API quản trị tài khoản."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field, computed_field

from .schemas import Out


class AccountIn(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    is_admin: bool = False


class AccountPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_admin: bool | None = None
    is_active: bool | None = None


class AccountOut(Out):
    id: int
    code: str
    name: str
    is_admin: bool
    is_active: bool
    last_login_at: dt.datetime | None
    temp_password_until: dt.datetime | None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def must_change_password(self) -> bool:
        return self.temp_password_until is not None


class TemporaryPasswordOut(BaseModel):
    temporary_password: str


class NewAccountOut(TemporaryPasswordOut):
    account: AccountOut
