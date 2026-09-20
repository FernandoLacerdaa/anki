"""Bounded parallelism for the pipeline's independent LLM calls.

Ingestion is a sequence of stages, and several of those stages are a loop of calls that do not
depend on each other: one extraction per chunk, one teaching response per pre-generated
opportunity, one expansion proposal per concept. Awaiting them one at a time made an upload take
the sum of every latency rather than the longest one.

Running them with a plain `asyncio.gather` would fix the latency and introduce two worse problems:
an unbounded burst against the provider's rate limit, and — once more than one student uploads at
once — one document's fan-out starving everyone else's. So the fan-out is bounded by a semaphore
sized from `llm_max_concurrency`.

Ordering: results come back in the order of the inputs, never completion order. Several callers
depend on that — concept dedup merges in chunk order, and changing that order would change which
concept is the merge target, i.e. the shape of the graph.
"""

import asyncio
from typing import Awaitable, Callable, Iterable, TypeVar

import structlog

from app.config import get_settings

logger = structlog.get_logger()

T = TypeVar("T")
R = TypeVar("R")


async def map_bounded(
    items: Iterable[T],
    func: Callable[[T], Awaitable[R]],
    limit: int | None = None,
) -> list[R | Exception]:
    """Apply an async `func` to every item with at most `limit` running at once.

    Returns one entry per input, in input order, holding either the result or the exception it
    raised. Exceptions are returned rather than raised because these loops are per-item
    enrichment: one chunk whose extraction failed shouldn't discard the other nine that
    succeeded. Callers decide what a failure means and are expected to log it.
    """
    items = list(items)
    if not items:
        return []

    limit = limit if limit is not None else get_settings().llm_max_concurrency
    semaphore = asyncio.Semaphore(max(1, limit))

    async def run(item: T) -> R | Exception:
        async with semaphore:
            try:
                return await func(item)
            except Exception as exc:  # noqa: BLE001 - surfaced to the caller as a value
                return exc

    # return_exceptions is not needed (run never raises), but it keeps a bug in this module from
    # cancelling a whole batch of otherwise-good work.
    return await asyncio.gather(*(run(item) for item in items), return_exceptions=True)


def log_failures(results: list, stage: str, **context) -> list:
    """Split `map_bounded` output into successes and logged failures, preserving order."""
    successes = []
    for index, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"{stage}.item_failed", index=index, error=str(result), **context)
            continue
        successes.append(result)
    return successes
