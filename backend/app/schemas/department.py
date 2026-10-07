import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DepartmentCreate(BaseModel):
    """
    Payload for creating a new academic department.
    """

    name: str = Field(
        ...,
        min_length=2,
        max_length=128,
        description="Official name of the academic department.",
    )
    code: str = Field(
        ...,
        min_length=2,
        max_length=32,
        description="Unique uppercase acronym or code (e.g., CSE, MECH).",
    )

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Department name cannot be blank.")
            return cleaned
        return value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Department code cannot be blank.")
            return cleaned
        return value


class DepartmentUpdate(BaseModel):
    """
    Payload for modifying an existing department.
    """

    name: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=128,
    )
    code: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=32,
    )
    is_active: Optional[bool] = None

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Department name cannot be blank.")
            return cleaned
        return value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Department code cannot be blank.")
            return cleaned
        return value


class DepartmentResponse(BaseModel):
    """
    Safe public response representation for an academic department.
    """

    id: uuid.UUID
    name: str
    code: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
