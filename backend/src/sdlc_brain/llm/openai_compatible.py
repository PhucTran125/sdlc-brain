"""Adapter cho mọi server có endpoint kiểu OpenAI chat completions
(Ollama, vLLM, LM Studio, gateway của khách)."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from .base import LLMProvider
from .errors import ConfigError, LLMError
from .profile import Profile
from .types import Request, Response, Usage

PING_TIMEOUT_S = 8.0
_SCHEMA_HINT = (
    "\n\nChỉ trả về MỘT đối tượng JSON hợp lệ theo JSON schema sau, không thêm chữ nào khác:\n"
)


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, profile: Profile, *, transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(profile)
        headers = {"Content-Type": "application/json"}
        key = profile.api_key
        if not key and profile.api_key_env:
            key = os.environ.get(profile.api_key_env)
            if not key:
                raise ConfigError(f"biến môi trường {profile.api_key_env} chưa được đặt")
        if key:
            headers["Authorization"] = f"Bearer {key}"
        assert profile.base_url
        self._client = httpx.Client(
            base_url=profile.base_url.rstrip("/"),
            headers=headers,
            timeout=profile.limits.timeout_s,
            transport=transport,
        )

    @staticmethod
    def _user_content(text: str, request: Request) -> Any:
        if not request.images:
            return text
        parts: list[dict[str, Any]] = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:{img.media_type};base64,{img.data_b64}"},
            }
            for img in request.images
        ]
        return [*parts, {"type": "text", "text": text}]

    def _build_body(self, request: Request) -> dict[str, Any]:
        caps = self.profile.capabilities
        system = request.system
        if request.cache_prefix:
            system = f"{system}\n\n{request.cache_prefix}"
        messages: list[dict[str, str]] = [{"role": "system", "content": system}]
        user = request.user
        body: dict[str, Any] = {"model": self.profile.model, "max_tokens": request.max_tokens}
        if request.schema_ is not None:
            if caps.structured_output == "native_schema":
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "output", "schema": request.schema_, "strict": True},
                }
            else:
                if caps.structured_output == "json_mode":
                    body["response_format"] = {"type": "json_object"}
                user += _SCHEMA_HINT + json.dumps(request.schema_, ensure_ascii=False)
        messages.append({"role": "user", "content": self._user_content(user, request)})
        messages.extend({"role": m.role, "content": m.text} for m in request.followups)
        body["messages"] = messages
        if request.temperature is not None:
            body["temperature"] = request.temperature
        return body

    def ping(self) -> None:
        try:
            r = self._client.get("/models", timeout=PING_TIMEOUT_S)
        except httpx.HTTPError as e:
            raise LLMError(f"lỗi kết nối tới {self.profile.base_url}: {e}") from e
        if r.status_code in {401, 403}:
            raise LLMError(f"HTTP {r.status_code}: khóa API bị từ chối")
        if r.status_code == 404:
            super().ping()
        elif r.status_code >= 400:
            raise LLMError(f"HTTP {r.status_code} từ {self.profile.base_url}")

    def _complete(self, request: Request) -> Response:
        try:
            r = self._client.post("/chat/completions", json=self._build_body(request))
        except httpx.HTTPError as e:
            raise LLMError(f"lỗi kết nối tới {self.profile.base_url}: {e}") from e
        if r.status_code >= 400:
            raise LLMError(f"HTTP {r.status_code} từ {self.profile.base_url}: {r.text[:500]}")
        try:
            data = r.json()
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise LLMError(f"phản hồi không đúng dạng chat completions: {r.text[:500]}") from e
        if choice.get("finish_reason") == "length":
            raise LLMError("đầu ra bị cắt do hết max_tokens; tăng max_tokens hoặc chia nhỏ đầu vào")
        u = data.get("usage") or {}
        return Response(
            text=text,
            usage=Usage(
                input_tokens=u.get("prompt_tokens", 0),
                output_tokens=u.get("completion_tokens", 0),
            ),
            model=data.get("model", self.profile.model),
            stop_reason=choice.get("finish_reason"),
        )
