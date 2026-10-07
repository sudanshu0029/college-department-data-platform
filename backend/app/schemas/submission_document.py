import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SubmissionDocumentResponse(BaseModel):
    """
    Public response schema for submission document metadata.
    Never exposes internal object keys, storage credentials, or private S3 paths.
    """

    id: uuid.UUID
    submission_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size: int
    sha256_hash: str
    uploaded_by: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SubmissionDocumentDownloadResponse(BaseModel):
    """
    Response schema returning a short-lived presigned download URL.
    """

    download_url: str = Field(
        ...,
        description="Time-limited presigned GET URL for secure direct object download.",
    )
    expires_in: int = Field(
        default=900,
        description="Presigned URL validity duration in seconds (15 minutes).",
    )
