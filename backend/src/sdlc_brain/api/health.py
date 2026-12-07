"""Kiểm tra sống và sẵn sàng."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import text

from .problems import Problem

router = APIRouter()


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
def readyz(request: Request) -> dict[str, str]:
    try:
        with request.app.state.sessions() as session:
            session.execute(text("select 1"))
    except Exception as exc:  # noqa: BLE001
        raise Problem(503, "Chưa kết nối được cơ sở dữ liệu") from exc
    return {"status": "ready"}
