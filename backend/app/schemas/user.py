import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class UserRegisterRequest(BaseModel):
    """
    Public registration payload for new student users.
    Administrative and faculty accounts cannot be provisioned via public registration.
    """

    email: EmailStr
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="User password with minimum 8 characters.",
    )
    role: Optional[str] = Field(
        default=UserRole.STUDENT.value,
        description="Assigned role. Public registration allows only STUDENT.",
    )

    @field_validator("role", mode="before")
    @classmethod
    def validate_public_registration_role(cls, value: Optional[str]) -> str:
        if value is None:
            return UserRole.STUDENT.value
        normalized = value.strip().upper()
        if normalized != UserRole.STUDENT.value:
            raise ValueError(
                "Public self-registration is restricted exclusively to the STUDENT role. "
                "Faculty, HOD, and Administrator accounts must be provisioned administratively."
            )
        return normalized


class UserResponse(BaseModel):
    """
    Safe public user representation. Credentials and password hashes are never exposed.
    """

    id: uuid.UUID
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
