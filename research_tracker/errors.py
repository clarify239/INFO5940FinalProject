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
