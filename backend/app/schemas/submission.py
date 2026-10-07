import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SubmissionCreate(BaseModel):
    """
    Payload for creating a new student academic/activity submission.
    Student identity is derived strictly from the authenticated user's profile.
    """

    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    category_id: uuid.UUID
    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Submission title (e.g., First Prize in National Hackathon).",
    )
    description: Optional[str] = Field(
        default=None,
        description="Detailed description or abstract of the submission.",
    )

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Submission title cannot be blank.")
            return cleaned
        return value


class SubmissionUpdate(BaseModel):
    """
    Payload for modifying an editable submission (DRAFT or REJECTED).
    Server-controlled workflow fields (status, timestamps, approvals) cannot be modified.
    """

    academic_year_id: Optional[uuid.UUID] = None
    semester_id: Optional[uuid.UUID] = None
    category_id: Optional[uuid.UUID] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Submission title cannot be blank.")
            return cleaned
        return value


class SubmissionRejectRequest(BaseModel):
    """
    Payload for rejecting a pending submission with reviewer rationale.
    """

    reason: str = Field(
        ...,
        min_length=10,
        description="Detailed explanation of rejection or required corrections (min 10 characters).",
    )

    @field_validator("reason", mode="before")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if len(cleaned) < 10:
                raise ValueError(
                    "Rejection reason must contain at least 10 non-whitespace characters."
                )
            return cleaned
        return value


class SubmissionResponse(BaseModel):
    """
    Safe public response representation for a student submission.
    """

    id: uuid.UUID
    student_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    category_id: uuid.UUID
    title: str
    description: Optional[str] = None
    status: str
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
