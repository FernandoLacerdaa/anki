"""Tests for the bounded fan-out helper the pipeline's independent LLM calls run through.

Three properties matter, and they pull against each other: the calls must actually overlap (or
the helper achieves nothing), the overlap must stay under a ceiling (or one upload can exhaust a
provider rate limit and starve concurrent users), and results must come back in input order (or
concept dedup silently starts merging into a different target depending on network timing).
"""

import asyncio
import time

from app.core.concurrency import log_failures, map_bounded


def test_results_are_returned_in_input_order_not_completion_order():
    """Dedup merges in chunk order, so completion order must never leak into the result."""

    async def slower_for_earlier_items(n: int) -> int:
        # Item 0 takes longest, item 4 finishes first — completion order is the reverse of input.
        await asyncio.sleep((5 - n) * 0.01)
        return n

    results = asyncio.run(map_bounded(range(5), slower_for_earlier_items, limit=5))
    assert results == [0, 1, 2, 3, 4]


def test_calls_actually_run_concurrently():
    """The whole point: ten 50ms calls should cost ~50ms, not ~500ms."""

    async def sleep_50ms(_n: int) -> None:
        await asyncio.sleep(0.05)

    started = time.perf_counter()
    asyncio.run(map_bounded(range(10), sleep_50ms, limit=10))
    elapsed = time.perf_counter() - started

    assert elapsed < 0.25, f"took {elapsed:.3f}s — calls did not overlap"


def test_concurrency_never_exceeds_the_limit():
    """An unbounded burst is the failure mode that shows up only under real multi-user load."""
    in_flight = 0
    peak = 0

    async def track(_n: int) -> None:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1

    asyncio.run(map_bounded(range(20), track, limit=3))
    assert peak <= 3


def test_one_failure_does_not_discard_the_rest_of_the_batch():
    async def fail_on_two(n: int) -> int:
        if n == 2:
            raise RuntimeError("provider said no")
        return n * 10

    results = asyncio.run(map_bounded(range(4), fail_on_two, limit=4))

    assert results[0] == 0 and results[1] == 10 and results[3] == 30
    assert isinstance(results[2], Exception)
    assert "provider said no" in str(results[2])


def test_log_failures_keeps_order_and_drops_only_the_failures():
    results = [1, RuntimeError("nope"), 3]
    assert log_failures(results, "stage") == [1, 3]


def test_empty_input_makes_no_calls():
    calls = []

    async def record(n):
        calls.append(n)

    assert asyncio.run(map_bounded([], record, limit=4)) == []
    assert calls == []
