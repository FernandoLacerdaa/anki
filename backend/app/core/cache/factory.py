from functools import lru_cache

from app.config import get_settings
from app.core.cache.base import CacheClient


@lru_cache
def get_cache_client() -> CacheClient:
    settings = get_settings()

    if settings.cache_backend == "memory":
        from app.core.cache.memory_cache import MemoryCacheClient

        return MemoryCacheClient()

    if settings.cache_backend == "redis":
        from app.core.cache.redis_cache import RedisCacheClient

        return RedisCacheClient(redis_url=settings.redis_url)

    raise ValueError(f"Unknown CACHE_BACKEND: {settings.cache_backend}")
