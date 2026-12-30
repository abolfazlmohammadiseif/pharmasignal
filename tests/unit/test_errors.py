import pytest

from pharmasignal.core.errors import (
    ConfigurationError,
    DataValidationError,
    ExternalServiceError,
    PharmaSignalError,
)


@pytest.mark.parametrize(
    ("error_type", "code"),
    [
        (ConfigurationError, "configuration_error"),
        (DataValidationError, "data_validation_error"),
    ],
)
def test_errors_share_base_and_have_code(error_type: type[PharmaSignalError], code: str) -> None:
    assert issubclass(error_type, PharmaSignalError)
    assert error_type.code == code


def test_external_service_error_keeps_context() -> None:
    error = ExternalServiceError("openfda", "timeout", retryable=True)

    assert str(error) == "openfda: timeout"
    assert error.service == "openfda"
    assert error.retryable
