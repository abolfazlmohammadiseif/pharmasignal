import io
import json
import logging

from pharmasignal.core.logging import configure_logging, correlation_context

def test_secrets_are_redacted() -> None:
    stream = io.StringIO()
    configure_logging(stream=stream)

    logging.getLogger("test").info(
        "Authorization: Bearer abc123", extra={"config": {"api_key": "xyz789"}}
    )

    assert "abc123" not in stream.getvalue()
    assert "xyz789" not in stream.getvalue()

def test_correlation_id_is_scoped() -> None:
    stream = io.StringIO()
    configure_logging(stream=stream)
    logger = logging.getLogger("test")

    with correlation_context("req-1"):
        logger.info("inside")
    logger.info("outside")

    inside, outside = (json.loads(line) for line in stream.getvalue().splitlines())
    assert inside["correlation_id"] == "req-1"
    assert outside["correlation_id"] == "-"
    