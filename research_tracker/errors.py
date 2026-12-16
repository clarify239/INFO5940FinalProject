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
    pass


class StepFailed(RuntimeError):
    pass


class ComparisonFailed(StepFailed):
    pass


class OutputLimitReached(ModelError):
    pass


class ExportUnavailable(RuntimeError):
    pass
