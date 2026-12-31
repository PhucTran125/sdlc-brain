"""Giới hạn số yêu cầu cùng chờ Git, để Git chậm không chiếm hết kết nối cơ sở dữ liệu."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import Request
from sqlalchemy.orm import Session

from .problems import Problem

SLOTS = 5
WAIT_SECONDS = 10.0


@contextmanager
def git_turn(request: Request, session: Session) -> Iterator[None]:
    slots: threading.BoundedSemaphore = request.app.state.git_slots
    session.commit()
    if not slots.acquire(timeout=WAIT_SECONDS):
        raise Problem(503, "Đang có nhiều người chờ Git, thử lại sau ít giây")
    try:
        yield
    finally:
        slots.release()
