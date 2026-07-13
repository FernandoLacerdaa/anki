from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable


class InlineTaskQueue:
    """MVP task queue: runs jobs in-process on a small thread pool. Same TaskQueue interface
    as the Redis-backed RQ implementation, so switching QUEUE_BACKEND=rq later needs no
    business-logic changes — only the enqueue call target changes."""

    def __init__(self, max_workers: int = 4) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers)

    def enqueue(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        self._executor.submit(func, *args, **kwargs)
