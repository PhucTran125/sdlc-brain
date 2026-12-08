"""Adapter Anthropic (SDK chính thức).

Ràng buộc riêng của Claude nằm hoàn toàn ở đây:
- Không gửi temperature/top_p/top_k (Sonnet 5.5 trả 400 nếu có).
- Structured outputs qua output_config.format, schema phẳng.
- Citations API không dùng chung với structured outputs, nên app tự kiểm quote ở lớp core.
- Cache prefix tường minh (cache_control) cho system và phần ổn định.
- Không đặt thinking: model tự chạy adaptive.
"""

from __future__ import annotations

import os
from typing import Any

import anthropic

from .base import LLMProvider
from .errors import ConfigError, LLMError
from .profile import Profile
from .types import Request, Response, Usage

PING_TIMEOUT_S = 10.0


class AnthropicProvider(LLMProvider):
    def __init__(self, profile: Profile, *, client: Any | None = None) -> None:
        super().__init__(profile)
        if client is not None:
            self._client = client
            return

        kwargs: dict[str, Any] = {"timeout": profile.limits.timeout_s}
        if profile.api_key:
            kwargs["api_key"] = profile.api_key
        elif profile.api_key_env:
            key = os.environ.get(profile.api_key_env)
            if not key:
                raise ConfigError(f"biến môi trường {profile.api_key_env} chưa được đặt")
            kwargs["api_key"] = key
        if profile.base_url:
            kwargs["base_url"] = profile.base_url
        self._client = anthropic.Anthropic(**kwargs)

    def build_params(self, request: Request) -> dict[str, Any]:
        system_blocks: list[dict[str, Any]] = [
            {"type": "text", "text": request.system, "cache_control": {"type": "ephemeral"}}
        ]
        content: list[dict[str, Any]] = []
        if request.cache_prefix:
            content.append(
                {
                    "type": "text",
                    "text": request.cache_prefix,
                    "cache_control": {"type": "ephemeral"},
                }
            )
        content.extend(
            {
                "type": "image",
                "source": {"type": "base64", "media_type": img.media_type, "data": img.data_b64},
            }
            for img in request.images
        )
        content.append({"type": "text", "text": request.user})
        messages: list[dict[str, Any]] = [{"role": "user", "content": content}]
        messages.extend({"role": m.role, "content": m.text} for m in request.followups)
        params: dict[str, Any] = {
            "model": self.profile.model,
            "max_tokens": request.max_tokens,
            "system": system_blocks,
            "messages": messages,
        }
        if request.schema_ is not None:
            params["output_config"] = {"format": {"type": "json_schema", "schema": request.schema_}}
        if self.profile.refusal_fallback:
            params["betas"] = ["server-side-fallback-2026-07-01"]
            params["fallbacks"] = "default"
        return params

    def ping(self) -> None:
        try:
            self._client.with_options(timeout=PING_TIMEOUT_S).models.list(limit=1)
        except Exception as e:  # noqa: BLE001 - SDK có nhiều lớp lỗi; gói lại thành LLMError
            raise LLMError(f"lỗi gọi Anthropic: {type(e).__name__}: {e}") from e

    def _complete(self, request: Request) -> Response:
        params = self.build_params(request)
        try:
            if self.profile.refusal_fallback:
                msg = self._client.beta.messages.create(**params)
            else:
                msg = self._client.messages.create(**params)
        except Exception as e:  # noqa: BLE001 - SDK có nhiều lớp lỗi; gói lại thành LLMError
            raise LLMError(f"lỗi gọi Anthropic: {type(e).__name__}: {e}") from e
        if msg.stop_reason == "refusal":
            cat = getattr(getattr(msg, "stop_details", None), "category", None)
            raise LLMError(f"Claude từ chối yêu cầu (category={cat})")
        if msg.stop_reason == "max_tokens":
            raise LLMError("đầu ra bị cắt do hết max_tokens; tăng max_tokens hoặc chia nhỏ đầu vào")
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        u = msg.usage
        return Response(
            text=text,
            usage=Usage(
                input_tokens=getattr(u, "input_tokens", 0) or 0,
                output_tokens=getattr(u, "output_tokens", 0) or 0,
                cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            ),
            model=getattr(msg, "model", self.profile.model),
            stop_reason=msg.stop_reason,
        )
