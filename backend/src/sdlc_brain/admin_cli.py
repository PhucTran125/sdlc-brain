"""Lệnh quản trị chạy trên máy chủ: tạo hoặc cứu quản trị hệ thống."""

from __future__ import annotations

import argparse
import sys
from typing import Any

from .db.session import get_engine, session_scope
from .services import accounts, audit


def create_admin(args: argparse.Namespace) -> int:
    try:
        with session_scope(get_engine()) as session:
            account, plain = accounts.rescue_admin(session, args.code, args.name)
            audit.record(session, None, "account.rescue_admin", "account", account.id)
            code = account.code
    except accounts.AccountError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(f"Quản trị hệ thống: {code}")
    print(f"Mật khẩu tạm: {plain}")
    print(f"Dùng được {accounts.TEMPORARY_DAYS} ngày, phải đổi ở lần đăng nhập đầu.")
    return 0


def link_user(args: argparse.Namespace) -> int:
    try:
        with session_scope(get_engine()) as session:
            linked = accounts.link_old_name(session, args.old, args.code)
    except accounts.AccountError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(f"Đã nối {sum(linked.values())} bản ghi của {args.old} về {args.code}")
    for table, count in linked.items():
        print(f"- {table}: {count}")
    return 0


def add_commands(sub: Any) -> None:
    admin = sub.add_parser(
        "create-admin", help="tạo quản trị hệ thống, hoặc mở khóa và cấp lại mật khẩu"
    )
    admin.add_argument("code", help="mã nhân viên")
    admin.add_argument("--name", default=None, help="họ tên, bắt buộc với tài khoản mới")
    admin.set_defaults(handler=create_admin)
    link = sub.add_parser("link-user", help="nối dữ liệu mang tên cũ về một tài khoản")
    link.add_argument("old", help="tên cũ, đúng như đã lưu")
    link.add_argument("code", help="mã nhân viên")
    link.set_defaults(handler=link_user)
