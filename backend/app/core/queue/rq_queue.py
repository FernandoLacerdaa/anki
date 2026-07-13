from typing import Any, Callable


class RQTaskQueue:
    """Redis-backed queue for when the MVP's in-process ThreadPoolExecutor stops being enough.
    Requires the 'cloud' extra (`pip install -e ".[cloud]"`) and a running Redis instance.
    Same TaskQueue interface as InlineTaskQueue — no caller changes when switching to this."""

    def __init__(self, redis_url: str) -> None:
        from redis import Redis
        from rq import Queue

        self._queue = Queue(connection=Redis.from_url(redis_url))

    def enqueue(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        self._queue.enqueue(func, *args, **kwargs)
