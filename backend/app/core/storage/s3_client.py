from typing import BinaryIO

import boto3
from botocore.exceptions import ClientError


class S3ObjectStorageClient:
    """Same client works against MinIO locally (endpoint_url set) or real S3/R2 in the cloud
    (endpoint_url unset or pointed at the provider) — swapping is a config change only."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        region: str,
    ) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    def put(self, key: str, data: BinaryIO, content_type: str | None = None) -> None:
        extra_args = {"ContentType": content_type} if content_type else {}
        self._client.upload_fileobj(data, self._bucket, key, ExtraArgs=extra_args)

    def get(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError:
            return False
