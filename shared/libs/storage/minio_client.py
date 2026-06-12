"""
MinIO/S3-compatible object storage helper.
Shared across document-service and any service that needs file storage.
"""
from __future__ import annotations

import io
import logging
import mimetypes
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse

from miniopy_async import Minio
from miniopy_async.error import S3Error

logger = logging.getLogger(__name__)


class StorageClient:
    """
    Async MinIO/S3 client wrapper.

    Usage:
        client = StorageClient(
            endpoint="minio:9000",
            access_key="minioadmin",
            secret_key="minioadmin",
        )
        await client.upload_file("my-bucket", "path/to/file.pdf", file_bytes)
        url = await client.presigned_url("my-bucket", "path/to/file.pdf")
    """

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        use_ssl: bool = False,
    ):
        self._client = Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=use_ssl,
        )

    async def ensure_bucket(self, bucket: str) -> None:
        """Create bucket if it doesn't exist."""
        found = await self._client.bucket_exists(bucket)
        if not found:
            await self._client.make_bucket(bucket)
            logger.info("Created bucket: %s", bucket)

    async def upload_file(
        self,
        bucket: str,
        object_name: str,
        data: bytes | BinaryIO,
        content_type: str | None = None,
        metadata: dict | None = None,
    ) -> str:
        """Upload bytes or file-like object. Returns the object name."""
        await self.ensure_bucket(bucket)

        if isinstance(data, bytes):
            data_stream = io.BytesIO(data)
            length = len(data)
        else:
            data.seek(0, 2)
            length = data.tell()
            data.seek(0)
            data_stream = data

        if content_type is None:
            content_type, _ = mimetypes.guess_type(object_name)
            content_type = content_type or "application/octet-stream"

        await self._client.put_object(
            bucket_name=bucket,
            object_name=object_name,
            data=data_stream,
            length=length,
            content_type=content_type,
            metadata=metadata or {},
        )
        logger.debug("Uploaded %s to bucket %s", object_name, bucket)
        return object_name

    async def download_file(self, bucket: str, object_name: str) -> bytes:
        """Download object as bytes."""
        response = await self._client.get_object(bucket, object_name)
        return await response.read()

    async def delete_file(self, bucket: str, object_name: str) -> None:
        """Delete an object."""
        await self._client.remove_object(bucket, object_name)

    async def presigned_url(
        self, bucket: str, object_name: str, expires_seconds: int = 3600
    ) -> str:
        """Generate a pre-signed download URL (default 1 hour expiry)."""
        from datetime import timedelta
        url = await self._client.presigned_get_object(
            bucket, object_name, expires=timedelta(seconds=expires_seconds)
        )
        return url

    async def object_exists(self, bucket: str, object_name: str) -> bool:
        """Check if an object exists."""
        try:
            await self._client.stat_object(bucket, object_name)
            return True
        except S3Error:
            return False
