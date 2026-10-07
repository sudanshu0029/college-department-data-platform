import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StudentProfileCreate(BaseModel):
    """
    Payload for creating the student's own academic profile.
    CRITICAL: user_id is never accepted here; it is strictly derived from the authenticated JWT.
    """

    department_id: uuid.UUID
    roll_number: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Official student roll number or enrollment identifier.",
    )
    first_name: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Student legal first name.",
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Student legal surname.",
    )
    admission_year: int = Field(
        ...,
        ge=1900,
        le=2100,
        description="Calendar year of collegiate admission (e.g., 2024).",
    )
    graduation_year: Optional[int] = Field(
        default=None,
        ge=1900,
        le=2100,
        description="Anticipated or actual graduation calendar year.",
    )

    @field_validator("roll_number", mode="before")
    @classmethod
    def clean_roll_number(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Roll number cannot be blank.")
            return cleaned
        return value

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def clean_names(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Name cannot be blank.")
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_year_chronology(self) -> "StudentProfileCreate":
        if self.graduation_year is not None and self.graduation_year < self.admission_year:
            raise ValueError(
                f"Graduation year ({self.graduation_year}) must not be earlier than "
                f"admission year ({self.admission_year})."
            )
        return self


class StudentProfileUpdate(BaseModel):
    """
    Payload for updating the student's own academic profile.
    Allows editing only personal details and academic cycle years.
    CRITICAL: id, user_id, and department_id cannot be modified via self-service.
    """

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    roll_number: Optional[str] = Field(default=None, min_length=1, max_length=64)
    admission_year: Optional[int] = Field(default=None, ge=1900, le=2100)
    graduation_year: Optional[int] = Field(default=None, ge=1900, le=2100)

    @field_validator("roll_number", mode="before")
    @classmethod
    def clean_roll_number(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Roll number cannot be blank.")
            return cleaned
        return value

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def clean_names(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Name cannot be blank.")
            return cleaned
        return value

    @model_validator(mode="after")
    def validate_year_chronology(self) -> "StudentProfileUpdate":
        if (
            self.admission_year is not None
            and self.graduation_year is not None
            and self.graduation_year < self.admission_year
        ):
            raise ValueError(
                f"Graduation year ({self.graduation_year}) must not be earlier than "
                f"admission year ({self.admission_year})."
            )
        return self


class StudentResponse(BaseModel):
    """
    Safe public representation of a Student profile.
    Never exposes passwords, password hashes, or unrelated user internals.
    """

    id: uuid.UUID
    user_id: uuid.UUID
    department_id: uuid.UUID
    roll_number: str
    first_name: str
    last_name: str
    admission_year: int
    graduation_year: Optional[int]

    model_config = ConfigDict(from_attributes=True)
