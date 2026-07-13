from functools import lru_cache

from app.config import get_settings
from app.core.queue.base import TaskQueue


@lru_cache
def get_task_queue() -> TaskQueue:
    settings = get_settings()

    if settings.queue_backend == "inline":
        from app.core.queue.inline_queue import InlineTaskQueue

        return InlineTaskQueue()

    if settings.queue_backend == "rq":
        from app.core.queue.rq_queue import RQTaskQueue

        return RQTaskQueue(redis_url=settings.redis_url)

    raise ValueError(f"Unknown QUEUE_BACKEND: {settings.queue_backend}")
