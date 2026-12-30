"""Structured JSON logging with correlation IDs and secret redaction."""

import json
import logging
import re
import sys
from collections.abc import Generator

# from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import TextIO
from uuid import uuid4

REDACTED = "***"
SENSITIVE_KEYS = ("api_key", "apikey", "password", "secret", "authorization", "access_token")
# SECRET_IN_TEXT = re.compile(
#     r"(?i)\b(bearer\s+|(?:api[_-]?key|password|secret|access_token)\s*[=:]\s*)[^\s,;]+"
# )
SECRET_IN_TEXT = re.compile(
    r"""(?i)\b(bearer\s+|(?:api[_-]?key|password|secret|access_token)["']?\s*[=:]\s*["']?)"""
    r"""[^\s,;"']+"""
)
STANDARD_ATTRS = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}

_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="-")


@contextmanager
def correlation_context(correlation_id: str | None = None) -> Generator[str, None, None]:
    value = correlation_id or uuid4().hex
    token = _correlation_id.set(value)
    try:
        yield value
    finally:
        _correlation_id.reset(token)


def redact_text(text: str) -> str:
    return SECRET_IN_TEXT.sub(rf"\1{REDACTED}", text)


def redact(key: str, value: object) -> object:
    if any(marker in key.lower() for marker in SENSITIVE_KEYS):
        return REDACTED
    if isinstance(value, dict):
        return {str(k): redact(str(k), v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(key, item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "correlation_id": _correlation_id.get(),
        }
        for key, value in vars(record).items():
            if key not in STANDARD_ATTRS and key not in payload:
                payload[key] = redact(key, value)
        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO", stream: TextIO | None = None) -> None:
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
