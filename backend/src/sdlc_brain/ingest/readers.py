from __future__ import annotations

from ..core.segment import Segment, segment_text
from ..llm import LLMProvider
from .docx import docx_to_markdown
from .image import image_segments
from .pdf import pdf_segments
from .structured import structured_segments
from .validate import MEDIA_TYPES


class UnsupportedFile(ValueError):
    pass


class NeedsVision(UnsupportedFile):
    pass


def read_bytes(
    kind: str,
    name: str,
    data: bytes,
    *,
    start: int = 1,
    vision: LLMProvider | None = None,
) -> list[Segment]:
    if kind in ("md", "txt", "note", "ba-answer"):
        return segment_text(name, data.decode("utf-8-sig"), start=start)
    if kind in ("json", "yaml"):
        return structured_segments(name, data.decode("utf-8-sig"), start)
    if kind == "docx":
        return segment_text(name, docx_to_markdown(data), start=start)
    if kind == "pdf":
        return pdf_segments(name, data, start)
    if kind == "image":
        if vision is None:
            raise NeedsVision("ảnh cần AI để đọc, máy chủ chưa có")
        media = MEDIA_TYPES.get("." + name.rsplit(".", 1)[-1].lower(), "image/png")
        return image_segments(vision, name, data, media, start)
    raise UnsupportedFile(f"chưa hỗ trợ loại {kind}")
