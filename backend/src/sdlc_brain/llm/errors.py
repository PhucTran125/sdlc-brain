class LLMError(Exception):
    """Lỗi gọi LLM (mạng, trạng thái HTTP, từ chối, bị cắt)."""


class ConfigError(LLMError):
    """Cấu hình profile/vai trò sai hoặc vi phạm chính sách (ví dụ local_only)."""


class InvalidOutputError(LLMError):
    """Đầu ra không parse được hoặc không hợp lệ theo schema sau khi đã thử sửa."""

    def __init__(self, message: str, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw
