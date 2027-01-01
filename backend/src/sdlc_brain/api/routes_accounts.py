"""Quản trị tài khoản, chỉ dành cho quản trị hệ thống."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Account
from ..services import accounts as svc
from ..services import audit
from .deps import AdminDep, GuardDep, SessionDep
from .problems import Problem
from .ratelimit import WriteLimit
from .schemas_accounts import (
    AccountIn,
    AccountOut,
    AccountPatch,
    NewAccountOut,
    TemporaryPasswordOut,
)

router = APIRouter(prefix="/api/accounts", dependencies=[GuardDep, WriteLimit])


def _account_or_404(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise Problem(404, "Không có tài khoản")
    return account


@router.get("", response_model=list[AccountOut])
def list_accounts(session: SessionDep, admin: AdminDep) -> list[Account]:
    return list(session.scalars(select(Account).order_by(Account.code_key)))


@router.post("", status_code=201, response_model=NewAccountOut)
def create_account(body: AccountIn, session: SessionDep, admin: AdminDep) -> NewAccountOut:
    try:
        svc.clean_code(body.code)
        svc.clean_name(body.name)
    except svc.AccountError as exc:
        raise Problem(422, str(exc)) from exc
    try:
        account, plain = svc.create_account(
            session, code=body.code, name=body.name, is_admin=body.is_admin
        )
    except svc.AccountError as exc:
        raise Problem(409, str(exc)) from exc
    audit.record(session, admin, "account.create", "account", account.id, is_admin=account.is_admin)
    return NewAccountOut(account=AccountOut.model_validate(account), temporary_password=plain)


@router.patch("/{account_id}", response_model=AccountOut)
def update_account(
    account_id: int, body: AccountPatch, session: SessionDep, admin: AdminDep
) -> Account:
    account = _account_or_404(session, account_id)
    if body.name is not None and not body.name.strip():
        raise Problem(422, "Tên không được để trống")
    try:
        svc.update_account(session, account, **body.model_dump())
    except svc.AccountError as exc:
        raise Problem(409, str(exc)) from exc
    changed = body.model_dump(exclude_none=True)
    audit.record(session, admin, "account.update", "account", account.id, **changed)
    return account


@router.post("/{account_id}/reset-password", response_model=TemporaryPasswordOut)
def reset_password(account_id: int, session: SessionDep, admin: AdminDep) -> TemporaryPasswordOut:
    account = _account_or_404(session, account_id)
    plain = svc.reset_password(session, account)
    audit.record(session, admin, "account.reset_password", "account", account.id)
    return TemporaryPasswordOut(temporary_password=plain)
