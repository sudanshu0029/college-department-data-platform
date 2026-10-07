import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FacultyProfileCreate(BaseModel):
    """
    Administrative payload for creating a faculty profile.
    Targeted to an existing user with role FACULTY by ADMIN or HOD.
    """

    user_id: uuid.UUID
    department_id: uuid.UUID
    employee_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Official departmental employee ID.",
    )
    first_name: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Faculty legal first name.",
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Faculty legal surname.",
    )
    designation: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Academic staff designation (e.g., Assistant Professor).",
    )

    @field_validator("employee_id", mode="before")
    @classmethod
    def clean_employee_id(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Employee ID cannot be blank.")
            return cleaned
        return value

    @field_validator("first_name", "last_name", "designation", mode="before")
    @classmethod
    def clean_text(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value


class FacultyProfileUpdate(BaseModel):
    """
    Self-service payload for updating faculty own profile (/faculty/me).
    CRITICAL: id, user_id, department_id, and employee_id cannot be edited here.
    """

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    designation: Optional[str] = Field(default=None, min_length=1, max_length=64)

    @field_validator("first_name", "last_name", "designation", mode="before")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank.")
            return cleaned
        return value


class FacultyResponse(BaseModel):
    """
    Safe public representation of a Faculty profile.
    Never exposes passwords or password hashes.
    """

    id: uuid.UUID
    user_id: uuid.UUID
    department_id: uuid.UUID
    employee_id: str
    first_name: str
    last_name: str
    designation: str

    model_config = ConfigDict(from_attributes=True)
