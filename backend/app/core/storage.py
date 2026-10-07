import logging
from typing import Any, Optional

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


class StorageService:
    """
    Encapsulated S3-compatible object storage service (MinIO/AWS S3).
    Ensures safe, private document storage with no credentials or raw
    storage calls leaking into the API router layers.
    """

    def __init__(
        self,
        s3_client: Optional[Any] = None,
        bucket_name: Optional[str] = None,
    ) -> None:
        self._bucket_name = bucket_name or settings.S3_BUCKET
        if s3_client is not None:
            self._client = s3_client
        else:
            client_kwargs = {
                "service_name": "s3",
                "aws_access_key_id": settings.S3_ACCESS_KEY,
                "aws_secret_access_key": settings.S3_SECRET_KEY,
                "region_name": settings.S3_REGION,
                "config": Config(signature_version="s3v4"),
            }
            if settings.S3_ENDPOINT_URL:
                client_kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL
            self._client = boto3.client(**client_kwargs)

    @property
    def bucket_name(self) -> str:
        return self._bucket_name

    def ensure_bucket_exists(self) -> None:
        """
        Ensures the target private bucket exists, creating it if necessary.
        """
        try:
            self._client.head_bucket(Bucket=self._bucket_name)
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "")
            if error_code in ("404", "NoSuchBucket", "NotFound"):
                logger.info(f"Bucket {self._bucket_name} not found. Creating bucket.")
                try:
                    if settings.S3_REGION and settings.S3_REGION != "us-east-1":
                        self._client.create_bucket(
                            Bucket=self._bucket_name,
                            CreateBucketConfiguration={
                                "LocationConstraint": settings.S3_REGION
                            },
                        )
                    else:
                        self._client.create_bucket(Bucket=self._bucket_name)
                except Exception as create_exc:
                    logger.error(f"Failed to create bucket {self._bucket_name}: {create_exc}")
                    raise
            else:
                logger.warning(f"HeadBucket returned {error_code}: {exc}")

    def upload_file(
        self,
        file_bytes: bytes,
        object_key: str,
        content_type: str,
    ) -> None:
        """
        Uploads file byte stream directly to the private S3 bucket.
        """
        self._client.put_object(
            Bucket=self._bucket_name,
            Key=object_key,
            Body=file_bytes,
            ContentType=content_type,
        )

    def delete_file(self, object_key: str) -> None:
        """
        Permanently deletes an object from private S3 storage.
        """
        self._client.delete_object(
            Bucket=self._bucket_name,
            Key=object_key,
        )

    def generate_presigned_url(
        self,
        object_key: str,
        expiration: int = 900,
    ) -> str:
        """
        Generates a short-lived presigned GET URL.
        Default expiration is 900 seconds (15 minutes).
        Bucket remains private and is never public-read.
        """
        return self._client.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": self._bucket_name,
                "Key": object_key,
            },
            ExpiresIn=expiration,
        )

    def check_object_exists(self, object_key: str) -> bool:
        """
        Checks whether an object exists in the storage bucket.
        """
        try:
            self._client.head_object(
                Bucket=self._bucket_name,
                Key=object_key,
            )
            return True
        except ClientError:
            return False


_storage_service: Optional[StorageService] = None


def get_storage_service() -> StorageService:
    """
    FastAPI dependency yielding the singleton StorageService instance.
    """
    global _storage_service
    if _storage_service is None:
        _storage_service = StorageService()
    return _storage_service


def reset_storage_service() -> None:
    """
    Reset singleton for testing and re-initialization.
    """
    global _storage_service
    _storage_service = None
