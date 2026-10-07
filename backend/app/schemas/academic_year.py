import uuid
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.semester import SemesterResponse


class AcademicYearCreate(BaseModel):
    """
    Payload for creating an academic year.
    """

    department_id: uuid.UUID
    name: str = Field(
        ...,
        min_length=2,
        max_length=32,
        description="Academic year label (e.g., 2027-28 or 2027-2028).",
    )
    start_date: date = Field(..., description="Academic session start date.")
    end_date: date = Field(..., description="Academic session end date.")

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Academic year name cannot be blank.")
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicYearCreate":
        if self.end_date <= self.start_date:
            raise ValueError(
                f"Academic year end date ({self.end_date}) must be after start date ({self.start_date})."
            )
        return self


class AcademicYearUpdate(BaseModel):
    """
    Payload for updating configuration attributes of an academic year.
    Status transitions are handled separately via /status endpoint.
    """

    name: Optional[str] = Field(default=None, min_length=2, max_length=32)
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Academic year name cannot be blank.")
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicYearUpdate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date <= self.start_date
        ):
            raise ValueError(
                f"Academic year end date ({self.end_date}) must be after start date ({self.start_date})."
            )
        return self


class AcademicYearStatusUpdate(BaseModel):
    """
    Payload for executing controlled lifecycle status transitions.
    """

    status: str = Field(
        ...,
        description="Target status: 'DRAFT', 'ACTIVE', or 'ARCHIVED'.",
    )

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if cleaned not in ("DRAFT", "ACTIVE", "ARCHIVED"):
                raise ValueError(
                    "Target status must be 'DRAFT', 'ACTIVE', or 'ARCHIVED'."
                )
            return cleaned
        return value


class AcademicYearResponse(BaseModel):
    """
    Safe public response representation for an academic year.
    """

    id: uuid.UUID
    department_id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AcademicYearWithSemestersResponse(AcademicYearResponse):
    """
    Detailed academic year response including associated semesters.
    """

    semesters: List[SemesterResponse] = []
