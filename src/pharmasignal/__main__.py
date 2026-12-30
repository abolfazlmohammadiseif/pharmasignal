"""Composition root: run with `python -m pharmasignal`."""

import logging
import sys

from pharmasignal.core.config import load_settings
from pharmasignal.core.errors import ConfigurationError
from pharmasignal.core.logging import configure_logging, correlation_context

logger = logging.getLogger("pharmasignal")


def run() -> int:
    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(exc, file=sys.stderr)
        return 2

    configure_logging(settings.log_level)
    with correlation_context():
        logger.info(
            "settings loaded",
            extra={
                "app_env": settings.app_env,
                "llm_provider": settings.llm_provider,
                "azure_openai_api_key": settings.azure_openai_api_key,
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
