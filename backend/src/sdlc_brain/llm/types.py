from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: Literal["user", "assistant"]
    text: str


class ImageInput(BaseModel):
    media_type: str
    data_b64: str


class Request(BaseModel):
    system: str
    user: str
    cache_prefix: str = ""
    schema_: dict[str, Any] | None = Field(default=None, alias="schema")
    max_tokens: int = 16000
    followups: list[Message] = []
    temperature: float | None = None
    images: list[ImageInput] = []

    model_config = {"populate_by_name": True}


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
        )


class Response(BaseModel):
    text: str
    usage: Usage = Usage()
    model: str = ""
    stop_reason: str | None = None
    cached: bool = False
