class SettingsError(ValueError):
    pass


class ModelError(RuntimeError):
    pass


class InvalidToolCall(ValueError):
    pass


class ScriptExhausted(RuntimeError):
    pass


class NotImplementedFeature(RuntimeError):
    pass


class Busy(RuntimeError):
    pass


class ProcessingFailed(RuntimeError):
    def __init__(self, step: str, message: str) -> None:
        super().__init__(message)
        self.step = step
        self.message = message


class StepFailed(RuntimeError):
    pass


class ComparisonFailed(StepFailed):
    pass


class OutputLimitReached(ModelError):
    pass


class ExportUnavailable(RuntimeError):
    pass


class SchemaMismatch(RuntimeError):
    def __init__(
        self,
        message: str = "Data folder uses an older format; delete data/ to start over.",
    ) -> None:
        super().__init__(message)
        self.message = message


class OllamaUnavailable(RuntimeError):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
