"""Tài khoản của ứng dụng: mã nhân viên, mật khẩu, phiên đăng nhập và quyền quản trị."""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import unicodedata
from functools import lru_cache

from sqlalchemy import CursorResult, delete, exists, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..db.models import Account, AuditEvent, AuthSession, GitToken, RawItem, Submission
from ..passwords import hash_password, temporary_password, verify_password, weakness
from . import audit

CODE_LENGTH = 50
NAME_LENGTH = 200
TEMPORARY_DAYS = 7
SESSION_SECONDS = 8 * 3600


class AccountError(Exception):
    pass


class WrongPassword(AccountError):
    pass


class SignInRefused(Exception):
    def __init__(self, message: str, *, known: bool = False) -> None:
        super().__init__(message)
        self.known = known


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


def search_text(raw: str) -> str:
    plain = unicodedata.normalize("NFKD", raw).casefold().replace("đ", "d")
    return "".join(c for c in plain if not unicodedata.combining(c)).strip()


def _rename(account: Account, name: str) -> None:
    account.name = clean_name(name)
    account.search_key = search_text(f"{account.code} {account.name}")


def by_code(session: Session, code: str) -> Account | None:
    return session.execute(
        select(Account).where(Account.code_key == code_key(code))
    ).scalar_one_or_none()


def active_account(session: Session, account_id: int | None) -> Account | None:
    account = session.get(Account, account_id) if account_id is not None else None
    return account if account and account.is_active else None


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
        is_admin=is_admin,
        is_active=True,
    )
    _rename(account, name)
    plain = give_temporary_password(account)
    session.add(account)
    session.flush()
    return account, plain


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@lru_cache
def _decoy() -> str:
    return hash_password(secrets.token_hex())


def _open_session(session: Session, account: Account) -> str:
    token = secrets.token_urlsafe(32)
    session.execute(
        delete(AuthSession).where(
            AuthSession.account_id == account.id, AuthSession.expires_at <= now()
        )
    )
    session.add(
        AuthSession(
            token_hash=_digest(token),
            account_id=account.id,
            expires_at=now() + dt.timedelta(seconds=SESSION_SECONDS),
        )
    )
    session.flush()
    return token


def sign_in(session: Session, code: str, password: str) -> tuple[Account, str]:
    account = by_code(session, code)
    stored = account.password_hash if account else None
    matches = verify_password(password, stored or _decoy())
    if account is None or stored is None or not matches:
        raise SignInRefused("Mã nhân viên hoặc mật khẩu chưa đúng")
    if not account.is_active:
        raise SignInRefused("Tài khoản đã bị khóa, liên hệ quản trị hệ thống", known=True)
    if account.temp_password_until is not None and account.temp_password_until <= now():
        raise SignInRefused("Mật khẩu tạm đã hết hạn, nhờ quản trị cấp lại", known=True)
    account.last_login_at = now()
    return account, _open_session(session, account)


def account_of(session: Session, token: str | None) -> Account | None:
    if not token:
        return None
    return session.execute(
        select(Account)
        .join(AuthSession, AuthSession.account_id == Account.id)
        .where(
            AuthSession.token_hash == _digest(token),
            AuthSession.expires_at > now(),
            Account.is_active,
        )
    ).scalar_one_or_none()


def sign_out(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(AuthSession).where(AuthSession.token_hash == _digest(token)))


def end_sessions(session: Session, account_id: int) -> None:
    session.execute(delete(AuthSession).where(AuthSession.account_id == account_id))


def change_password(session: Session, account: Account, current: str, new: str) -> str:
    if account.password_hash is None or not verify_password(current, account.password_hash):
        raise WrongPassword("Mật khẩu hiện tại chưa đúng")
    if problem := weakness(new, account.code):
        raise AccountError(problem)
    if verify_password(new, account.password_hash):
        raise AccountError("Mật khẩu mới phải khác mật khẩu hiện tại")
    account.password_hash = hash_password(new)
    account.temp_password_until = None
    end_sessions(session, account.id)
    return _open_session(session, account)


def has_real_users(session: Session) -> bool:
    return bool(session.scalar(select(exists().where(Account.last_login_at.is_not(None)))))


def dev_account(session: Session, code: str) -> Account:
    found = by_code(session, code)
    if found is not None:
        return found
    session.execute(
        insert(Account)
        .values(
            code=code,
            code_key=code_key(code),
            name=code,
            search_key=search_text(code),
            is_admin=True,
            is_active=True,
        )
        .on_conflict_do_nothing(index_elements=[Account.code_key])
    )
    return session.execute(select(Account).where(Account.code_key == code_key(code))).scalar_one()


def _forget_git_tokens(session: Session, account: Account) -> None:
    session.execute(delete(GitToken).where(GitToken.account_id == account.id))


def reset_password(session: Session, account: Account) -> str:
    plain = give_temporary_password(account)
    end_sessions(session, account.id)
    _forget_git_tokens(session, account)
    return plain


def _keep_one_admin(session: Session, account: Account) -> None:
    working = session.scalars(
        select(Account.id)
        .where(Account.is_admin, Account.is_active, Account.password_hash.is_not(None))
        .order_by(Account.id)
        .with_for_update()
    ).all()
    if set(working) <= {account.id}:
        raise AccountError("Phải còn ít nhất một quản trị hệ thống đang hoạt động")


def update_account(
    session: Session,
    account: Account,
    *,
    name: str | None = None,
    is_admin: bool | None = None,
    is_active: bool | None = None,
) -> None:
    if is_admin is False or is_active is False:
        _keep_one_admin(session, account)
    if name is not None:
        _rename(account, name)
    if is_admin is not None:
        account.is_admin = is_admin
    if is_active is not None:
        account.is_active = is_active
    if is_active is False:
        end_sessions(session, account.id)
        _forget_git_tokens(session, account)
    session.flush()


def rescue_admin(session: Session, code: str, name: str | None) -> tuple[Account, str]:
    account = by_code(session, clean_code(code))
    if account is None:
        if name is None:
            raise AccountError("Tài khoản mới cần có tên, thêm --name")
        return create_account(session, code=code, name=name, is_admin=True)
    account.is_admin = account.is_active = True
    if name is not None:
        _rename(account, name)
    return account, reset_password(session, account)


def link_old_name(session: Session, old: str, code: str) -> dict[str, int]:
    account = by_code(session, code)
    if account is None:
        raise AccountError(f"Không có tài khoản {code}")
    if old == audit.SYSTEM:
        raise AccountError("Không nối được các việc do hệ thống tự làm")
    linked: dict[str, int] = {}
    for table, name, ident in (
        (Submission, "created_by", "created_by_id"),
        (RawItem, "uploaded_by", "uploaded_by_id"),
        (AuditEvent, "actor", "actor_id"),
    ):
        done = session.execute(
            update(table)
            .where(getattr(table, name) == old, getattr(table, ident).is_(None))
            .values({ident: account.id})
        )
        assert isinstance(done, CursorResult)
        linked[table.__tablename__] = done.rowcount
    audit.record(session, None, "account.link", "account", account.id, old=old, linked=linked)
    return linked
