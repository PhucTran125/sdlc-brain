"""Tài khoản của ứng dụng: mã nhân viên, mật khẩu, phiên đăng nhập và quyền quản trị."""

from __future__ import annotations

import datetime as dt
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Account
from ..passwords import hash_password, temporary_password

CODE_LENGTH = 50
NAME_LENGTH = 200
TEMPORARY_DAYS = 7


class AccountError(Exception):
    pass


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def clean_code(raw: str) -> str:
    code = unicodedata.normalize("NFKC", raw).strip()
    usable = all(c.isprintable() and not c.isspace() for c in code)
    if not code or len(code) > CODE_LENGTH or not usable:
        raise AccountError(
            f"Mã nhân viên dài 1 đến {CODE_LENGTH} ký tự, không có khoảng trắng ở giữa"
        )
    return code


def code_key(raw: str) -> str:
    return unicodedata.normalize("NFKC", raw).strip().casefold()


def clean_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not name or len(name) > NAME_LENGTH:
        raise AccountError(f"Tên dài 1 đến {NAME_LENGTH} ký tự")
    return name


def by_code(session: Session, code: str) -> Account | None:
    return session.execute(
        select(Account).where(Account.code_key == code_key(code))
    ).scalar_one_or_none()


def give_temporary_password(account: Account) -> str:
    plain = temporary_password()
    account.password_hash = hash_password(plain)
    account.temp_password_until = now() + dt.timedelta(days=TEMPORARY_DAYS)
    return plain


def create_account(
    session: Session, *, code: str, name: str, is_admin: bool = False
) -> tuple[Account, str]:
    clean = clean_code(code)
    if by_code(session, clean) is not None:
        raise AccountError(f"Mã nhân viên {clean} đã có tài khoản")
    account = Account(
        code=clean,
        code_key=code_key(clean),
        name=clean_name(name),
        is_admin=is_admin,
        is_active=True,
    )
    plain = give_temporary_password(account)
    session.add(account)
    session.flush()
    return account, plain
