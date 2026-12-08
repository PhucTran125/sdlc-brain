from __future__ import annotations

import threading
from abc import ABC, abstractmethod

from .errors import ConfigError
from .profile import Profile
from .types import Request, Response


class LLMProvider(ABC):
    def __init__(self, profile: Profile) -> None:
        self.profile = profile
        self._sem = threading.BoundedSemaphore(max(1, profile.limits.max_concurrency))

    def complete(self, request: Request) -> Response:
        self._check_sampling(request)
        with self._sem:
            return self._complete(request)

    def _check_sampling(self, request: Request) -> None:
        if request.images and not self.profile.capabilities.vision:
            raise ConfigError(f"profile {self.profile.name!r} không hỗ trợ ảnh (vision: false)")
        if request.temperature is not None and not self.profile.capabilities.sampling_params:
            raise ConfigError(
                f"profile {self.profile.name!r} không hỗ trợ tham số lấy mẫu "
                "(sampling_params: false) nhưng yêu cầu có temperature"
            )

    def ping(self) -> None:
        self.complete(Request(system="Kiểm tra kết nối.", user="ok", max_tokens=2048))

    @abstractmethod
    def _complete(self, request: Request) -> Response: ...
