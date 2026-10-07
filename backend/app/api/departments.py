import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.department import Department
from app.models.user import User, UserRole
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new academic department",
)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Creates a new academic department.
    Restricted strictly to users with ADMIN or HOD roles.
    Guarantees unique uppercase department codes.
    """
    # Check for duplicate department code
    existing_stmt = select(Department).where(Department.code == payload.code)
    existing_dept = db.execute(existing_stmt).scalar_one_or_none()
    if existing_dept is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department with code '{payload.code}' already exists.",
        )

    new_department = Department(
        name=payload.name,
        code=payload.code,
        is_active=True,
    )
    db.add(new_department)
    db.flush()

    create_audit_log(
        db=db,
        action=AuditAction.DEPARTMENT_CREATED.value,
        resource_type=AuditResourceType.DEPARTMENT.value,
        resource_id=new_department.id,
        actor_user_id=current_user.id,
        after_data={"name": new_department.name, "code": new_department.code, "is_active": new_department.is_active},
        context={"department_id": str(new_department.id)},
        request=request,
    )

    try:
        db.commit()
        db.refresh(new_department)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department with code '{payload.code}' already exists.",
        )

    return new_department


@router.get(
    "",
    response_model=List[DepartmentResponse],
    summary="List all active academic departments",
)
def list_active_departments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns all active departments.
    Accessible by any authenticated user (STUDENT, FACULTY, HOD, ADMIN).
    """
    stmt = select(Department).where(Department.is_active == True).order_by(Department.name)
    departments = db.execute(stmt).scalars().all()
    return departments


@router.get(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Retrieve an academic department by ID",
)
def get_department_by_id(
    department_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves details for a single department by its UUID.
    Accessible by all authenticated users.
    Returns HTTP 404 if the department does not exist.
    """
    stmt = select(Department).where(Department.id == department_id)
    department = db.execute(stmt).scalar_one_or_none()
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    return department


@router.patch(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Update an academic department",
)
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Modifies mutable attributes of an existing academic department (name, code, is_active).
    Restricted strictly to ADMIN and HOD roles.
    Never allows modifying database IDs or injecting arbitrary columns.
    """
    stmt = select(Department).where(Department.id == department_id)
    department = db.execute(stmt).scalar_one_or_none()
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )

    before_data = {
        "name": department.name,
        "code": department.code,
        "is_active": department.is_active,
    }

    # Check duplicate code if code is being updated
    if payload.code is not None and payload.code != department.code:
        duplicate_check = (
            select(Department)
            .where(Department.code == payload.code, Department.id != department_id)
        )
        if db.execute(duplicate_check).scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Department with code '{payload.code}' already exists.",
            )
        department.code = payload.code

    if payload.name is not None:
        department.name = payload.name

    if payload.is_active is not None:
        department.is_active = payload.is_active

    after_data = {
        "name": department.name,
        "code": department.code,
        "is_active": department.is_active,
    }

    create_audit_log(
        db=db,
        action=AuditAction.DEPARTMENT_UPDATED.value,
        resource_type=AuditResourceType.DEPARTMENT.value,
        resource_id=department.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        context={"department_id": str(department.id)},
        request=request,
    )

    try:
        db.commit()
        db.refresh(department)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Department update violates database uniqueness constraints.",
        )

    return department
