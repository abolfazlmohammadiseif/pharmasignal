"""RFC 9457 problem details: one error shape for the whole API."""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from pharmasignal.core.errors import (
    ConflictError,
    DataValidationError,
    ExternalServiceError,
    NotFoundError,
    PharmaSignalError,
)

PROBLEM_MEDIA_TYPE = "application/problem+json"
GENERIC_DETAIL = "The request could not be completed."
logger = logging.getLogger("pharmasignal.api")


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    code: str
    detail: str
    instance: str
    errors: list[dict[str, str]] | None = None


def problem_response(
    status: int,
    code: str,
    detail: str,
    instance: str,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = Problem(
        title=HTTPStatus(status).phrase,
        status=status,
        code=code,
        detail=detail,
        instance=instance,
        errors=errors,
    )
    return JSONResponse(
        body.model_dump(exclude_none=True),
        status_code=status,
        headers=headers,
        media_type=PROBLEM_MEDIA_TYPE,
    )


def problem_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI documentation for error responses."""
    schema = Problem.model_json_schema()
    return {
        status: {
            "description": HTTPStatus(status).phrase,
            "content": {PROBLEM_MEDIA_TYPE: {"schema": schema}},
        }
        for status in statuses
    }


def _status_for(error: PharmaSignalError) -> int:
    if isinstance(error, NotFoundError):
        return 404
    if isinstance(error, ConflictError):
        return 409
    if isinstance(error, DataValidationError):
        return 422
    if isinstance(error, ExternalServiceError):
        return 503 if error.retryable else 502
    return 500


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(PharmaSignalError)
    async def handle_domain(request: Request, exc: PharmaSignalError) -> JSONResponse:
        status = _status_for(exc)
        detail = str(exc)
        if status >= 500:
            logger.error("request failed", extra={"code": exc.code, "error": detail})
            detail = GENERIC_DETAIL
        return problem_response(status, exc.code, detail, request.url.path)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(map(str, error["loc"])), "message": str(error["msg"])}
            for error in exc.errors()
        ]  # the rejected input is deliberately left out
        return problem_response(
            422, "invalid_request", "Request validation failed.", request.url.path, errors=errors
        )

    @app.exception_handler(HTTPException)
    async def handle_http(request: Request, exc: HTTPException) -> JSONResponse:
        return problem_response(
            exc.status_code, "http_error", str(exc.detail), request.url.path, headers=exc.headers
        )
