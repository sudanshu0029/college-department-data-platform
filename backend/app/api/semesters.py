import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import get_current_user, require_roles
from app.models.academic_year import AcademicYear
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.semester import Semester
from app.models.user import User, UserRole
from app.schemas.semester import SemesterResponse, SemesterUpdate

router = APIRouter(prefix="/semesters", tags=["Semesters"])


@router.get(
    "/{semester_id}",
    response_model=SemesterResponse,
    summary="Get single semester by ID",
)
def get_semester_by_id(
    semester_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves a semester by ID with department isolation.
    """
    semester = db.execute(
        select(Semester).where(Semester.id == semester_id)
    ).scalar_one_or_none()
    if semester is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Semester not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != semester.academic_year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Semester not found.",
            )

    return semester


@router.patch(
    "/{semester_id}",
    response_model=SemesterResponse,
    summary="Update semester configuration and status",
)
def update_semester(
    semester_id: uuid.UUID,
    payload: SemesterUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Updates semester attributes (name, start_date, end_date, status).
    - Returns HTTP 423 if parent academic year is ARCHIVED.
    - Validates date order and containment within academic year (HTTP 422).
    - Enforces lifecycle: UPCOMING -> ACTIVE -> CLOSED (HTTP 409 on invalid transition).
    """
    semester = db.execute(
        select(Semester).where(Semester.id == semester_id)
    ).scalar_one_or_none()
    if semester is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Semester not found.",
        )

    parent_year: AcademicYear = semester.academic_year
    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != parent_year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Semester not found.",
            )

    # Archived parent academic year immutability
    if parent_year.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable. Semester cannot be modified.",
        )

    # Validate dates
    new_start = payload.start_date if payload.start_date is not None else semester.start_date
    new_end = payload.end_date if payload.end_date is not None else semester.end_date

    if new_start >= new_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Semester start date must be before end date.",
        )

    if new_start < parent_year.start_date or new_end > parent_year.end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Semester dates ({new_start} to {new_end}) must fall within academic year dates ({parent_year.start_date} to {parent_year.end_date}).",
        )

    before_data = {
        "name": semester.name,
        "start_date": str(semester.start_date),
        "end_date": str(semester.end_date),
        "status": semester.status,
    }

    if payload.name is not None:
        semester.name = payload.name

    semester.start_date = new_start
    semester.end_date = new_end

    status_changed = False
    # Lifecycle state transition validation
    if payload.status is not None and payload.status != semester.status:
        current_status = semester.status
        target_status = payload.status

        if current_status == "CLOSED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot modify or reopen a CLOSED semester.",
            )
        elif current_status == "UPCOMING" and target_status == "ACTIVE":
            semester.status = "ACTIVE"
            status_changed = True
        elif current_status == "ACTIVE" and target_status == "CLOSED":
            semester.status = "CLOSED"
            status_changed = True
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invalid semester status transition from '{current_status}' to '{target_status}'.",
            )

    after_data = {
        "name": semester.name,
        "start_date": str(semester.start_date),
        "end_date": str(semester.end_date),
        "status": semester.status,
    }

    action = AuditAction.SEMESTER_STATUS_CHANGED if status_changed else AuditAction.SEMESTER_UPDATED
    create_audit_log(
        db=db,
        actor_user=current_user,
        action=action,
        resource_type=AuditResourceType.SEMESTER,
        resource_id=semester.id,
        result=AuditResult.SUCCESS,
        before_data=before_data,
        after_data=after_data,
        context={"academic_year_id": str(parent_year.id), "department_id": str(parent_year.department_id)},
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(semester)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Semester update violates database integrity constraints.",
        )

    return semester

