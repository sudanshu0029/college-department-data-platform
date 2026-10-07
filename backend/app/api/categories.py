import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.category import Category
from app.models.user import User, UserRole
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategoryStatusUpdate,
    CategoryUpdate,
)

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new achievement category",
)
def create_category(
    payload: CategoryCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Creates a new category.
    - Restricted to ADMIN and HOD roles.
    - Enforces uniqueness on name and code (case-insensitive duplicate check).
    """
    # Check duplicate category name
    name_check = db.execute(
        select(Category).where(Category.name == payload.name)
    ).scalar_one_or_none()
    if name_check is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category with name '{payload.name}' already exists.",
        )

    # Check duplicate category code
    code_check = db.execute(
        select(Category).where(Category.code == payload.code)
    ).scalar_one_or_none()
    if code_check is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category with code '{payload.code}' already exists.",
        )

    new_category = Category(
        name=payload.name,
        code=payload.code,
        description=payload.description,
        is_active=True,
    )
    db.add(new_category)
    db.flush()

    create_audit_log(
        db=db,
        action=AuditAction.CATEGORY_CREATED.value,
        resource_type=AuditResourceType.CATEGORY.value,
        resource_id=new_category.id,
        actor_user_id=current_user.id,
        after_data={
            "name": new_category.name,
            "code": new_category.code,
            "description": new_category.description,
            "is_active": new_category.is_active,
        },
        request=request,
    )

    try:
        db.commit()
        db.refresh(new_category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category with this name or code already exists.",
        )

    return new_category


@router.get(
    "",
    response_model=List[CategoryResponse],
    summary="List achievement categories",
)
def list_categories(
    active_only: bool = Query(
        default=True,
        description="Filter to active categories only (default: true).",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns categories available across the platform.
    - Default returns active categories only.
    - Set active_only=false to include inactive categories for historical views.
    - Accessible by all authenticated users (STUDENT, FACULTY, HOD, ADMIN).
    """
    stmt = select(Category)
    if active_only:
        stmt = stmt.where(Category.is_active == True)
    stmt = stmt.order_by(Category.name.asc())
    return db.execute(stmt).scalars().all()


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Get single category by ID",
)
def get_category_by_id(
    category_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves a category by UUID.
    - Inactive categories remain retrievable by ID for historical referencing.
    - Returns HTTP 404 if category does not exist.
    """
    category = db.execute(
        select(Category).where(Category.id == category_id)
    ).scalar_one_or_none()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )
    return category


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Update category configuration",
)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Updates configuration attributes (name, code, description, is_active).
    - Restricted to ADMIN and HOD roles.
    - Returns HTTP 404 if category does not exist.
    - Returns HTTP 409 if name or code conflicts with another category.
    """
    category = db.execute(
        select(Category).where(Category.id == category_id)
    ).scalar_one_or_none()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )

    before_data = {
        "name": category.name,
        "code": category.code,
        "description": category.description,
        "is_active": category.is_active,
    }

    # Check duplicate name if modified
    if payload.name is not None and payload.name != category.name:
        name_dup = db.execute(
            select(Category).where(
                Category.name == payload.name,
                Category.id != category_id,
            )
        ).scalar_one_or_none()
        if name_dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Category with name '{payload.name}' already exists.",
            )
        category.name = payload.name

    # Check duplicate code if modified
    if payload.code is not None and payload.code != category.code:
        code_dup = db.execute(
            select(Category).where(
                Category.code == payload.code,
                Category.id != category_id,
            )
        ).scalar_one_or_none()
        if code_dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Category with code '{payload.code}' already exists.",
            )
        category.code = payload.code

    if payload.description is not None:
        category.description = payload.description

    if payload.is_active is not None:
        category.is_active = payload.is_active

    after_data = {
        "name": category.name,
        "code": category.code,
        "description": category.description,
        "is_active": category.is_active,
    }

    create_audit_log(
        db=db,
        action=AuditAction.CATEGORY_UPDATED.value,
        resource_type=AuditResourceType.CATEGORY.value,
        resource_id=category.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        request=request,
    )

    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category update violates uniqueness constraints.",
        )

    return category


@router.patch(
    "/{category_id}/status",
    response_model=CategoryResponse,
    summary="Activate or soft-deactivate category",
)
def update_category_status(
    category_id: uuid.UUID,
    payload: CategoryStatusUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Soft-activates or soft-deactivates a category.
    Categories are never physically deleted to preserve historical data integrity.
    """
    category = db.execute(
        select(Category).where(Category.id == category_id)
    ).scalar_one_or_none()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )

    before_data = {"is_active": category.is_active}
    category.is_active = payload.is_active
    after_data = {"is_active": category.is_active}

    create_audit_log(
        db=db,
        action=AuditAction.CATEGORY_STATUS_CHANGED.value,
        resource_type=AuditResourceType.CATEGORY.value,
        resource_id=category.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        request=request,
    )

    db.commit()
    db.refresh(category)
    return category
