"""Structured request logging for the HTTP API.

One JSON line per request on the logger "r718.api".
"""

import json
import logging
import time
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import FastAPI
from starlette.responses import Response

LOGGER_NAME = "r718.api"


class JsonLogMiddleware(BaseHTTPMiddleware):
    """Middleware that logs one JSON line per request on ``r718.api``."""

    async def dispatch(self, request, call_next) -> Response:
        start = time.perf_counter()
        try:
            response: Response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            # Build payload with status 500 and error info
            payload = {
                "event": "request",
                "method": request.method,
                "path": request.url.path,
                "status": 500,
                "duration_ms": round((time.perf_counter() - start) * 1000, 3),
                "error": exc.__class__.__name__,
            }
            logger = logging.getLogger(LOGGER_NAME)
            logger.error(json.dumps(payload, sort_keys=True, default=str))
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 3)
        payload = {
            "event": "request",
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }

        # Merge extra fields from request.state.log_fields, skipping colliding keys
        extra = getattr(request.state, "log_fields", None)
        if isinstance(extra, dict):
            for key in extra:
                if key not in {
                    "event",
                    "method",
                    "path",
                    "status",
                    "duration_ms",
                }:
                    payload[key] = extra[key]

        logger = logging.getLogger(LOGGER_NAME)
        logger.info(json.dumps(payload, sort_keys=True, default=str))
        return response


def install_logging(app: FastAPI) -> None:
    """Add the :class:`JsonLogMiddleware` to the given ``FastAPI`` app."""
    app.add_middleware(JsonLogMiddleware)


__all__ = ["JsonLogMiddleware", "LOGGER_NAME", "install_logging"]