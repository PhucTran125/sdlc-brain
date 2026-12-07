"""Lấy JSON từ văn bản LLM và kiểm theo Pydantic, có gửi lại kèm lỗi.

Dùng chung cho mọi adapter: adapter lo vận chuyển và cơ chế structured output,
còn parse + kiểm + sửa nằm ở đây để kết quả giống nhau giữa các provider.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

from .base import LLMProvider
from .errors import InvalidOutputError
from .schema import strict_schema
from .types import Message, Request, Response, Usage

_THINK = re.compile(r"<think(?:ing)?>.*?</think(?:ing)?>", re.S | re.I)
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.S | re.I)


def extract_json(text: str) -> Any:
    """Bóc khối suy nghĩ, hàng rào ```json, rồi parse. Lỗi thì ném ValueError."""
    t = _THINK.sub("", text).strip()
    m = _FENCE.match(t)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start >= 0 and end > start:
            return json.loads(t[start : end + 1])
        raise


def complete_model[T: BaseModel](
    provider: LLMProvider,
    request: Request,
    model_cls: type[T],
    *,
    max_repairs: int = 2,
) -> tuple[T, Usage, int]:
    """Gọi provider, parse và kiểm theo `model_cls`. Sai thì gửi lại kèm lỗi tối đa
    `max_repairs` lần. Trả về (đối tượng, tổng usage, số lần sửa)."""
    req = request.model_copy(update={"schema_": request.schema_ or strict_schema(model_cls)})
    total = Usage()
    last_raw = ""
    last_err = ""
    for attempt in range(max_repairs + 1):
        resp: Response = provider.complete(req)
        total = total + resp.usage
        last_raw = resp.text
        try:
            return model_cls.model_validate(extract_json(resp.text)), total, attempt
        except (ValueError, ValidationError) as e:
            last_err = str(e)[:1500]
            req = req.model_copy(
                update={
                    "followups": [
                        *request.followups,
                        Message(role="assistant", text=resp.text),
                        Message(
                            role="user",
                            text="Đầu ra trước không hợp lệ. Lỗi:\n"
                            f"{last_err}\nTrả lại đúng một đối tượng JSON hợp lệ theo schema, "
                            "không thêm chữ nào khác.",
                        ),
                    ]
                }
            )
    raise InvalidOutputError(
        f"đầu ra không hợp lệ sau {max_repairs} lần sửa: {last_err}", raw=last_raw
    )
