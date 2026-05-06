"""Tiny retry decorator with exponential backoff. No external dependency.

Apply at module boundaries (LLM calls, ES network ops). Only retries the
exception classes you pass in `retryable` — anything else propagates.
"""
from __future__ import annotations

import functools
import logging
import time
from typing import Callable, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


def with_retry(
    *,
    attempts: int = 3,
    initial_wait: float = 1.0,
    backoff: float = 2.0,
    retryable: tuple[type[BaseException], ...],
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    def decorator(fn: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(fn)
        def wrapper(*args, **kwargs) -> T:
            wait = initial_wait
            for attempt in range(1, attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except retryable as e:
                    if attempt == attempts:
                        raise
                    logger.warning(
                        "%s attempt %d/%d failed (%s: %s); retrying in %.1fs",
                        fn.__name__, attempt, attempts, type(e).__name__, e, wait,
                    )
                    time.sleep(wait)
                    wait *= backoff
        return wrapper
    return decorator
