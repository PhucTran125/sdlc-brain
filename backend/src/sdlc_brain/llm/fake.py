from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .base import LLMProvider
from .errors import LLMError
from .profile import Profile
from .types import Request, Response, Usage

Responder = Callable[[Request], str]


class FakeProvider(LLMProvider):
    """Provider cho test và demo offline.

    `responses`: danh sách chuỗi trả lần lượt, hoặc hàm nhận Request và trả chuỗi.
    Ghi lại mọi Request vào `calls`.
    """

    def __init__(
        self,
        responses: list[str] | Responder,
        profile: Profile | None = None,
    ) -> None:
        super().__init__(
            profile
            or Profile(name="fake", adapter="fake", model="fake-1", data_leaves_premises=False)
        )
        self._responses: Any = responses
        self.calls: list[Request] = []

    def _complete(self, request: Request) -> Response:
        self.calls.append(request)
        if callable(self._responses):
            text = self._responses(request)
        elif self._responses:
            text = self._responses.pop(0)
        else:
            raise LLMError("FakeProvider hết phản hồi ghi sẵn")
        return Response(text=text, usage=Usage(input_tokens=1, output_tokens=1), model="fake-1")
