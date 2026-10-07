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
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.student import (
    StudentProfileCreate,
    StudentProfileUpdate,
    StudentResponse,
)

router = APIRouter(prefix="/students", tags=["Students"])


@router.post(
    "/profile",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create student profile for current authenticated user",
)
def create_student_profile(
    payload: StudentProfileCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Creates an academic domain profile for the currently authenticated student.
    IDOR PROTECTION: user_id is strictly bound to current_user.id from the verified JWT.
    Enforces that each user has at most one student profile, the target department is active,
    and roll numbers are unique within the department.
    """
    # 1. Verify target department exists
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
            detail="Cannot enroll in an inactive department.",
        )

    # 2. Verify user does not already possess a student profile (1:1 constraint)
    existing_profile_stmt = select(Student).where(Student.user_id == current_user.id)
    if db.execute(existing_profile_stmt).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student profile already exists for this authenticated user.",
        )

    # 3. Check for roll number collision within the specified department
    existing_roll_stmt = select(Student).where(
        Student.department_id == payload.department_id,
        Student.roll_number == payload.roll_number,
    )
    if db.execute(existing_roll_stmt).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Roll number '{payload.roll_number}' is already registered in this department.",
        )

    # 4. Create and persist Student profile
    new_student = Student(
        user_id=current_user.id,
        department_id=payload.department_id,
        roll_number=payload.roll_number,
        first_name=payload.first_name,
        last_name=payload.last_name,
        admission_year=payload.admission_year,
        graduation_year=payload.graduation_year,
        is_active=True,
    )
    db.add(new_student)
    db.flush()

    create_audit_log(
        db=db,
        action=AuditAction.STUDENT_PROFILE_CREATED.value,
        resource_type=AuditResourceType.STUDENT_PROFILE.value,
        resource_id=new_student.id,
        actor_user_id=current_user.id,
        after_data={
            "roll_number": new_student.roll_number,
            "first_name": new_student.first_name,
            "last_name": new_student.last_name,
            "admission_year": new_student.admission_year,
            "graduation_year": new_student.graduation_year,
        },
        context={
            "department_id": str(new_student.department_id),
            "user_id": str(new_student.user_id),
        },
        request=request,
    )

    try:
        db.commit()
        db.refresh(new_student)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student profile violates database uniqueness constraints.",
        )

    return new_student


@router.get(
    "/me",
    response_model=StudentResponse,
    summary="Get current student's own profile",
)
def get_my_student_profile(
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Returns the authenticated student's own profile.
    IDOR PROTECTION: Always queries using current_user.id from JWT; never accepts client parameters.
    """
    stmt = select(Student).where(Student.user_id == current_user.id)
    student = db.execute(stmt).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found. Please create a profile first.",
        )
    return student


@router.patch(
    "/me",
    response_model=StudentResponse,
    summary="Update current student's own profile",
)
def update_my_student_profile(
    payload: StudentProfileUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Updates the authenticated student's own profile attributes.
    IDOR PROTECTION: Bound exclusively to current_user.id.
    Prevents modifying id, user_id, or department_id.
    """
    stmt = select(Student).where(Student.user_id == current_user.id)
    student = db.execute(stmt).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found.",
        )

    before_data = {
        "roll_number": student.roll_number,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "admission_year": student.admission_year,
        "graduation_year": student.graduation_year,
    }

    # 1. Validate year chronology across existing and modified values
    effective_admission_year = (
        payload.admission_year
        if payload.admission_year is not None
        else student.admission_year
    )
    effective_graduation_year = (
        payload.graduation_year
        if payload.graduation_year is not None
        else student.graduation_year
    )
    if (
        effective_graduation_year is not None
        and effective_graduation_year < effective_admission_year
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Graduation year ({effective_graduation_year}) must not be earlier than "
                f"admission year ({effective_admission_year})."
            ),
        )

    # 2. Check duplicate roll number if being changed
    if payload.roll_number is not None and payload.roll_number != student.roll_number:
        duplicate_check = select(Student).where(
            Student.department_id == student.department_id,
            Student.roll_number == payload.roll_number,
            Student.id != student.id,
        )
        if db.execute(duplicate_check).scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Roll number '{payload.roll_number}' is already registered in this department.",
            )
        student.roll_number = payload.roll_number

    if payload.first_name is not None:
        student.first_name = payload.first_name
    if payload.last_name is not None:
        student.last_name = payload.last_name
    if payload.admission_year is not None:
        student.admission_year = payload.admission_year
    if payload.graduation_year is not None:
        student.graduation_year = payload.graduation_year

    after_data = {
        "roll_number": student.roll_number,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "admission_year": student.admission_year,
        "graduation_year": student.graduation_year,
    }

    create_audit_log(
        db=db,
        action=AuditAction.STUDENT_PROFILE_UPDATED.value,
        resource_type=AuditResourceType.STUDENT_PROFILE.value,
        resource_id=student.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        context={
            "department_id": str(student.department_id),
            "user_id": str(student.user_id),
        },
        request=request,
    )

    try:
        db.commit()
        db.refresh(student)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student profile update violates database uniqueness constraints.",
        )

    return student


@router.get(
    "/{student_id}",
    response_model=StudentResponse,
    summary="Lookup student profile by student ID",
)
def get_student_by_id(
    student_id: uuid.UUID,
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.HOD, UserRole.FACULTY)
    ),
    db: Session = Depends(get_db),
):
    """
    Look up a student profile by student ID.
    Restricted strictly to ADMIN, HOD, and FACULTY roles.
    Students receive HTTP 403 Forbidden.
    """
    stmt = select(Student).where(Student.id == student_id)
    student = db.execute(stmt).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found.",
        )
    return student
