"""Error envelope of the HTTP API.

Every non-2xx response has the body ``{"error": {"code", "message", "field"}}``.
Physics statuses (``infeasible``, ``out_of_domain``, ``not_converged``) are
NOT errors: they are HTTP 200 with ``result.status``. Errors are request
problems (4xx), a timeout (504) or an unexpected failure (500).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("r718.api")


class ApiError(Exception):
    """A request problem reported with the error envelope."""

    def __init__(
        self, status_code: int, code: str, message: str, field: str | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field = field


def error_body(code: str, message: str, field: str | None = None) -> dict[str, object]:
    """The JSON body of an error response."""
    return {"error": {"code": code, "message": message, "field": field}}


def install_error_handlers(app: FastAPI) -> None:
    """Convert every failure into the error envelope."""

    @app.exception_handler(ApiError)
    async def _api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message, exc.field),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(part) for part in first.get("loc", ())) or None
        message = str(first.get("msg", "invalid request"))
        return JSONResponse(
            status_code=422, content=error_body("validation_error", message, field)
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        return JSONResponse(
            status_code=exc.status_code, content=error_body(code, str(exc.detail))
        )

    @app.exception_handler(Exception)
    async def _unexpected(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unexpected error: %s", exc)
        return JSONResponse(
            status_code=500, content=error_body("internal_error", "internal server error")
        )


__all__ = ["ApiError", "error_body", "install_error_handlers"]
