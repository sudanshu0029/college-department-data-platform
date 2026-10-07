import re
import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Allowed code format: alphanumeric characters, underscores, and hyphens
CATEGORY_CODE_REGEX = re.compile(r"^[A-Z0-9_\-]+$")


class CategoryCreate(BaseModel):
    """
    Payload for creating a new achievement/record category.
    """

    name: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Display name of the category (e.g., Certificate, Research Paper).",
    )
    code: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique uppercase identifier code (e.g., CERTIFICATE, RESEARCH_PAPER).",
    )
    description: Optional[str] = Field(
        default=None,
        description="Optional detailed description of the category.",
    )

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Category name cannot be blank.")
            return cleaned
        return value

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Category code cannot be blank.")
            if not CATEGORY_CODE_REGEX.match(cleaned):
                raise ValueError(
                    "Category code must contain only alphanumeric characters, underscores, and hyphens (A-Z, 0-9, _, -)."
                )
            return cleaned
        return value


class CategoryUpdate(BaseModel):
    """
    Payload for updating category attributes.
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    description: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Category name cannot be blank.")
            return cleaned
        return value

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and isinstance(value, str):
            cleaned = value.strip().upper()
            if not cleaned:
                raise ValueError("Category code cannot be blank.")
            if not CATEGORY_CODE_REGEX.match(cleaned):
                raise ValueError(
                    "Category code must contain only alphanumeric characters, underscores, and hyphens (A-Z, 0-9, _, -)."
                )
            return cleaned
        return value


class CategoryStatusUpdate(BaseModel):
    """
    Payload for activating or soft-deactivating a category.
    """

    is_active: bool = Field(
        ...,
        description="Active state of the category.",
    )


class CategoryResponse(BaseModel):
    """
    Safe public response representation for an achievement category.
    """

    id: uuid.UUID
    name: str
    code: str
    description: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AcademicYearCategoryItem(BaseModel):
    """
    Individual category configuration item for an academic year.
    """

    category_id: uuid.UUID
    is_enabled: bool = True


class AcademicYearCategoryConfig(BaseModel):
    """
    Payload for configuring available categories in an academic year.
    """

    categories: List[AcademicYearCategoryItem] = Field(
        ...,
        description="List of category configurations for the academic year.",
    )

    @field_validator("categories")
    @classmethod
    def validate_unique_categories(
        cls, items: List[AcademicYearCategoryItem]
    ) -> List[AcademicYearCategoryItem]:
        ids = [item.category_id for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate category IDs are not allowed in configuration.")
        return items


class AcademicYearCategoryResponse(BaseModel):
    """
    Public response representation for an academic year category association.
    """

    id: uuid.UUID
    academic_year_id: uuid.UUID
    category_id: uuid.UUID
    is_enabled: bool
    category: Optional[CategoryResponse] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
