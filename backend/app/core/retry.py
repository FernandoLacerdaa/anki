import asyncio
import functools

import structlog

logger = structlog.get_logger()


def retry_async(attempts: int = 3, base_delay_seconds: float = 1.0):
    """Small retry-with-backoff decorator for transient LLM/network failures — deliberately
    hand-rolled rather than pulling in a dependency for a few lines of logic."""

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc: Exception | None = None
            for attempt in range(1, attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001 - intentionally broad, retried uniformly
                    last_exc = exc
                    logger.warning("retry.attempt_failed", func=func.__name__, attempt=attempt, error=str(exc))
                    if attempt < attempts:
                        await asyncio.sleep(base_delay_seconds * (2 ** (attempt - 1)))
            raise last_exc

        return wrapper

    return decorator
