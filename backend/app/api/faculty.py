import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.department import Department
from app.models.faculty import Faculty
from app.models.user import User, UserRole
from app.schemas.faculty import (
    FacultyProfileCreate,
    FacultyProfileUpdate,
    FacultyResponse,
)

router = APIRouter(prefix="/faculty", tags=["Faculty"])


@router.post(
    "/profile",
    response_model=FacultyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create faculty profile for an existing user (Admin/HOD)",
)
def create_faculty_profile(
    payload: FacultyProfileCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Administratively provisions an academic profile for a faculty member.
    Restricted strictly to users with ADMIN or HOD roles.
    Enforces target user exists, has FACULTY role, department is active,
    and employee IDs and profiles are strictly unique.
    """
    # 1. Target User must exist
    user_stmt = select(User).where(User.id == payload.user_id)
    target_user = db.execute(user_stmt).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user account not found.",
        )

    # 2. Target User must have role FACULTY
    if target_user.role != UserRole.FACULTY.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Target user role is '{target_user.role}'. "
                "Only users with the FACULTY role can be provisioned with a faculty profile."
            ),
        )

    # 3. Department must exist and be active
    dept_stmt = select(Department).where(Department.id == payload.department_id)
    dept = db.execute(dept_stmt).scalar_one_or_none()
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced department does not exist.",
        )
    if not dept.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign faculty to an inactive department.",
        )

    # 4. Check whether target user already has a Faculty profile (1:1 constraint)
    existing_profile_stmt = select(Faculty).where(Faculty.user_id == payload.user_id)
    if db.execute(existing_profile_stmt).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A faculty profile already exists for this user account.",
        )

    # 5. Check employee ID uniqueness
    existing_emp_stmt = select(Faculty).where(Faculty.employee_id == payload.employee_id)
    if db.execute(existing_emp_stmt).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Employee ID '{payload.employee_id}' is already registered.",
        )

    # 6. Create and persist Faculty profile
    new_faculty = Faculty(
        user_id=payload.user_id,
        department_id=payload.department_id,
        employee_id=payload.employee_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        designation=payload.designation,
        is_active=True,
    )
    db.add(new_faculty)
    db.flush()

    create_audit_log(
        db=db,
        action=AuditAction.FACULTY_PROFILE_CREATED.value,
        resource_type=AuditResourceType.FACULTY_PROFILE.value,
        resource_id=new_faculty.id,
        actor_user_id=current_user.id,
        after_data={
            "employee_id": new_faculty.employee_id,
            "first_name": new_faculty.first_name,
            "last_name": new_faculty.last_name,
            "designation": new_faculty.designation,
        },
        context={
            "department_id": str(new_faculty.department_id),
            "user_id": str(new_faculty.user_id),
        },
        request=request,
    )

    try:
        db.commit()
        db.refresh(new_faculty)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Faculty profile violates database uniqueness constraints.",
        )

    return new_faculty


@router.get(
    "/me",
    response_model=FacultyResponse,
    summary="Get current faculty's own profile",
)
def get_my_faculty_profile(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
):
    """
    Returns the authenticated faculty member's own profile.
    IDOR PROTECTION: Bound strictly to current_user.id from verified JWT.
    """
    stmt = select(Faculty).where(Faculty.user_id == current_user.id)
    faculty = db.execute(stmt).scalar_one_or_none()
    if faculty is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty profile not found for this user account.",
        )
    return faculty


@router.patch(
    "/me",
    response_model=FacultyResponse,
    summary="Update current faculty's own profile",
)
def update_my_faculty_profile(
    payload: FacultyProfileUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
):
    """
    Updates the authenticated faculty member's personal profile attributes.
    IDOR PROTECTION: Bound strictly to current_user.id.
    Allows editing only: first_name, last_name, designation.
    Prevents modifying id, user_id, department_id, or employee_id.
    """
    stmt = select(Faculty).where(Faculty.user_id == current_user.id)
    faculty = db.execute(stmt).scalar_one_or_none()
    if faculty is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty profile not found.",
        )

    before_data = {
        "employee_id": faculty.employee_id,
        "first_name": faculty.first_name,
        "last_name": faculty.last_name,
        "designation": faculty.designation,
    }

    if payload.first_name is not None:
        faculty.first_name = payload.first_name
    if payload.last_name is not None:
        faculty.last_name = payload.last_name
    if payload.designation is not None:
        faculty.designation = payload.designation

    after_data = {
        "employee_id": faculty.employee_id,
        "first_name": faculty.first_name,
        "last_name": faculty.last_name,
        "designation": faculty.designation,
    }

    create_audit_log(
        db=db,
        action=AuditAction.FACULTY_PROFILE_UPDATED.value,
        resource_type=AuditResourceType.FACULTY_PROFILE.value,
        resource_id=faculty.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        context={
            "department_id": str(faculty.department_id),
            "user_id": str(faculty.user_id),
        },
        request=request,
    )

    try:
        db.commit()
        db.refresh(faculty)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Faculty profile update violates database constraints.",
        )

    return faculty


@router.get(
    "/{faculty_id}",
    response_model=FacultyResponse,
    summary="Lookup faculty profile by faculty ID (Admin/HOD)",
)
def get_faculty_by_id(
    faculty_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Lookup a faculty profile by faculty ID.
    Restricted strictly to ADMIN and HOD roles.
    Students and ordinary faculty members receive HTTP 403 Forbidden.
    """
    stmt = select(Faculty).where(Faculty.id == faculty_id)
    faculty = db.execute(stmt).scalar_one_or_none()
    if faculty is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty profile not found.",
        )
    return faculty
