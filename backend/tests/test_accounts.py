import datetime as dt
import unicodedata

import pytest
from sqlalchemy import select

from sdlc_brain.db.models import Account
from sdlc_brain.passwords import hash_password, temporary_password, verify_password, weakness
from sdlc_brain.services.accounts import AccountError, clean_code, create_account


def test_codes_keep_zeros_and_ignore_case(db):
    create_account(db, code="00123", name="A")
    create_account(db, code="123", name="B")
    create_account(db, code=" nv01 ", name="C")
    with pytest.raises(AccountError, match="đã có"):
        create_account(db, code="NV01", name="D")
    assert db.scalar(select(Account.code).where(Account.code_key == "nv01")) == "nv01"
    assert len(db.scalars(select(Account)).all()) == 3


def test_full_width_digits_are_the_same_code(db):
    create_account(db, code="NV０１", name="A")
    with pytest.raises(AccountError, match="đã có"):
        create_account(db, code="nv01", name="B")


@pytest.mark.parametrize("code", ["", "   ", "nv 01", "nv\t01", "nv\x0001", "a" * 51, "nv\u200b01"])
def test_unusable_codes_are_refused(code):
    with pytest.raises(AccountError, match="Mã nhân viên"):
        clean_code(code)


def test_password_is_hashed_and_same_across_unicode_forms():
    hashed = hash_password("Mật khẩu của tôi")
    assert hashed.startswith("$argon2id$") and "Mật" not in hashed
    assert verify_password(unicodedata.normalize("NFD", "Mật khẩu của tôi"), hashed)
    assert not verify_password("Mật khẩu của toi", hashed)
    assert hash_password("Mật khẩu của tôi") != hashed


def test_broken_hash_is_never_accepted():
    assert not verify_password("gì cũng được", "không phải hash")


@pytest.mark.parametrize("plain", ["ngan", "a" * 129, "matkhau-NV01-dai", "aaaaaaaaaaaaaa"])
def test_weak_passwords_are_explained(plain):
    assert weakness(plain, "nv01")


def test_long_phrase_is_accepted():
    assert weakness("con mèo trèo cây cau", "nv01") is None


def test_temporary_passwords_are_long_readable_and_different():
    made = {temporary_password() for _ in range(50)}
    assert len(made) == 50
    assert all(len(p) == 16 and not set(p) & set("0O1lI") for p in made)


def test_new_account_gets_a_temporary_password_for_seven_days(db):
    account, plain = create_account(db, code="nv01", name=" An ")
    db.commit()
    assert account.name == "An" and account.is_active and not account.is_admin
    assert verify_password(plain, account.password_hash)
    left = account.temp_password_until - dt.datetime.now(dt.UTC)
    assert abs(left - dt.timedelta(days=7)) < dt.timedelta(minutes=1)
