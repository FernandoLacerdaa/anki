from typing import Any, Callable, Protocol


class TaskQueue(Protocol):
    def enqueue(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> None: ...
