from functools import lru_cache

from app.config import get_settings
from app.core.storage.base import ObjectStorageClient


@lru_cache
def get_storage_client() -> ObjectStorageClient:
    settings = get_settings()

    if settings.storage_backend == "s3":
        from app.core.storage.s3_client import S3ObjectStorageClient

        return S3ObjectStorageClient(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region=settings.s3_region,
        )

    raise ValueError(f"Unknown STORAGE_BACKEND: {settings.storage_backend}")
