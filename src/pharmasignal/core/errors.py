"""Application exception hierarchy."""


class PharmaSignalError(Exception):
    """Base class for all expected application errors."""

    code = "pharmasignal_error"


class ConfigurationError(PharmaSignalError):
    code = "configuration_error"


class DataValidationError(PharmaSignalError):
    code = "data_validation_error"


class ExternalServiceError(PharmaSignalError):
    code = "external_service_error"

    def __init__(self, service: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(f"{service}: {message}")
        self.service = service
        self.retryable = retryable


class NotFoundError(PharmaSignalError):
    code = "not_found"


class ConflictError(PharmaSignalError):
    code = "conflict"
