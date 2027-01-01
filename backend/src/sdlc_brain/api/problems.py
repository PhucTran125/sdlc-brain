"""Lỗi theo RFC 9457 (application/problem+json)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .schemas import FieldError, ProblemDetails

log = logging.getLogger("sdlc_brain.api")
MEDIA = "application/problem+json"
TITLES = {
    503: "Chưa sẵn sàng",
    400: "Yêu cầu không hợp lệ",
    401: "Chưa đăng nhập",
    403: "Không có quyền",
    404: "Không tìm thấy",
    409: "Xung đột trạng thái",
    413: "Dữ liệu quá lớn",
    429: "Quá nhiều yêu cầu",
    422: "Dữ liệu không hợp lệ",
    500: "Lỗi máy chủ",
}


ERROR_STATUSES = (400, 401, 403, 404, 409, 413, 422, 429, 500, 503)


def declared_errors() -> dict[int | str, dict[str, Any]]:
    schema = {"$ref": "#/components/schemas/ProblemDetails"}
    return {
        status: {
            "description": TITLES.get(status, "Lỗi"),
            "content": {MEDIA: {"schema": schema}},
        }
        for status in ERROR_STATUSES
    }


class Problem(Exception):
    def __init__(self, status: int, detail: str, **extra: Any) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.extra = extra


def body(request: Request, status: int, detail: str, **extra: Any) -> JSONResponse:
    payload = {
        "type": "about:blank",
        "title": TITLES.get(status, "Lỗi"),
        "status": status,
        "detail": detail,
        "instance": request.url.path,
        **extra,
    }
    return JSONResponse(payload, status_code=status, media_type=MEDIA)


def with_problem_schema(app: FastAPI) -> None:
    original = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            spec = original()
            schemas = spec.setdefault("components", {}).setdefault("schemas", {})
            for model in (FieldError, ProblemDetails):
                schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
                schemas.update(schema.pop("$defs", {}))
                schemas[model.__name__] = schema
        return app.openapi_schema or {}

    app.openapi = openapi  # type: ignore[method-assign]


def install(app: FastAPI) -> None:
    with_problem_schema(app)

    @app.exception_handler(Problem)
    async def on_problem(request: Request, exc: Problem) -> JSONResponse:
        response = body(request, exc.status, exc.detail, **exc.extra)
        if exc.status == 429 and "retry_after" in exc.extra:
            response.headers["retry-after"] = str(exc.extra["retry_after"])
        return response

    @app.exception_handler(StarletteHTTPException)
    async def on_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return body(request, exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def on_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()
        ]
        return body(request, 422, "Dữ liệu gửi lên không hợp lệ", errors=errors)

    @app.exception_handler(DataError)
    async def on_bad_data(request: Request, exc: DataError) -> JSONResponse:
        return body(request, 422, "Dữ liệu gửi lên không hợp lệ")

    @app.exception_handler(Exception)
    async def on_error(request: Request, exc: Exception) -> JSONResponse:
        log.error("lỗi không xử lý", exc_info=exc, extra={"path": request.url.path})
        return body(request, 500, "Có lỗi nội bộ, đã ghi log")
