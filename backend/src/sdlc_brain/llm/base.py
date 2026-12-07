from __future__ import annotations

import threading
from abc import ABC, abstractmethod

from .errors import ConfigError
from .profile import Profile
from .types import Request, Response


class LLMProvider(ABC):
    """Giao diện một adapter LLM. Đồng bộ; gọi song song bằng luồng ở tầng trên."""

    def __init__(self, profile: Profile) -> None:
        self.profile = profile
        self._sem = threading.BoundedSemaphore(max(1, profile.limits.max_concurrency))

    def complete(self, request: Request) -> Response:
        self._check_request(request)
        with self._sem:
            return self._complete(request)

    def _check_request(self, request: Request) -> None:
        # Tham số không được hỗ trợ thì báo lỗi cấu hình, không âm thầm bỏ.
        if request.temperature is not None and not self.profile.capabilities.sampling_params:
            raise ConfigError(
                f"profile {self.profile.name!r} không hỗ trợ tham số lấy mẫu "
                "(sampling_params: false) nhưng yêu cầu có temperature"
            )
        if request.schema_ is not None and self.profile.capabilities.structured_output == "none":
            # không lỗi: adapter sẽ đưa schema vào prompt. Chỉ để tài liệu hóa hành vi.
            pass

    @abstractmethod
    def _complete(self, request: Request) -> Response: ...
