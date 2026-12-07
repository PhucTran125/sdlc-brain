class LLMError(Exception):
    pass


class ConfigError(LLMError):
    pass


class InvalidOutputError(LLMError):
    def __init__(self, message: str, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw
