import pickle
from typing import Any


class RedisCacheClient:
    """Requires the 'cloud' extra. Same CacheClient interface as MemoryCacheClient — a config
    change (CACHE_BACKEND=redis) is all that's needed to move off the single-process cache."""

    def __init__(self, redis_url: str) -> None:
        from redis import Redis

        self._client = Redis.from_url(redis_url)

    def get(self, key: str) -> Any | None:
        raw = self._client.get(key)
        return pickle.loads(raw) if raw is not None else None

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        self._client.set(key, pickle.dumps(value), ex=ttl_seconds)
