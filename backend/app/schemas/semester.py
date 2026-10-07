import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SemesterCreate(BaseModel):
    """
    Payload for creating a new semester under an academic year.
    """

    name: str = Field(
        ...,
        min_length=2,
        max_length=64,
        description="Display name of the semester (e.g., Odd Semester).",
    )
    code: str = Field(
        ...,
        description="Semester code classification: strictly 'ODD' or 'EVEN'.",
    )
    start_date: date = Field(..., description="Semester start date.")
    end_date: date = Field(..., description="Semester end date.")

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Semester name cannot be blank.")
            return cleaned
        return value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if cleaned not in ("ODD", "EVEN"):
                raise ValueError("Semester code must be strictly 'ODD' or 'EVEN'.")
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> "SemesterCreate":
        if self.end_date <= self.start_date:
            raise ValueError(
                f"Semester end date ({self.end_date}) must be after start date ({self.start_date})."
            )
        return self


class SemesterUpdate(BaseModel):
    """
    Payload for updating semester metadata or dates.
    """

    name: Optional[str] = Field(default=None, min_length=2, max_length=64)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = Field(
        default=None,
        description="Lifecycle status: UPCOMING, ACTIVE, or CLOSED.",
    )

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Semester name cannot be blank.")
            return cleaned
        return value

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip().upper()
            if cleaned not in ("UPCOMING", "ACTIVE", "CLOSED"):
                raise ValueError(
                    "Semester status must be 'UPCOMING', 'ACTIVE', or 'CLOSED'."
                )
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> "SemesterUpdate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date <= self.start_date
        ):
            raise ValueError(
                f"Semester end date ({self.end_date}) must be after start date ({self.start_date})."
            )
        return self


class SemesterResponse(BaseModel):
    """
    Safe public response representation for an academic semester.
    """

    id: uuid.UUID
    academic_year_id: uuid.UUID
    name: str
    code: str
    start_date: date
    end_date: date
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
