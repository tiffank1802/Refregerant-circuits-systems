"""Run blocking physics off the event loop, with a request timeout."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TypeVar

from starlette.concurrency import run_in_threadpool

from api.errors import ApiError

T = TypeVar("T")


async def run_with_timeout(func: Callable[[], T], timeout_s: float) -> T:
    """Run ``func`` in the thread pool; HTTP 504 if it exceeds ``timeout_s``.

    A Python thread cannot be interrupted: after a timeout the response is
    sent and the computation finishes in the background, its result unused.
    """
    try:
        return await asyncio.wait_for(run_in_threadpool(func), timeout=timeout_s)
    except TimeoutError as exc:
        raise ApiError(
            504, "timeout", f"computation exceeded the {timeout_s:g} s request timeout"
        ) from exc


__all__ = ["run_with_timeout"]
