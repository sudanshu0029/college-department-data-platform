import uuid
from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import get_current_user, require_roles
from app.models.academic_year import AcademicYear
from app.models.academic_year_category import AcademicYearCategory
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.category import Category
from app.models.department import Department
from app.models.semester import Semester
from app.models.user import User, UserRole
from app.schemas.academic_year import (
    AcademicYearCreate,
    AcademicYearResponse,
    AcademicYearStatusUpdate,
    AcademicYearUpdate,
    AcademicYearWithSemestersResponse,
)
from app.schemas.category import (
    AcademicYearCategoryConfig,
    AcademicYearCategoryResponse,
)
from app.schemas.semester import SemesterCreate, SemesterResponse

router = APIRouter(prefix="/academic-years", tags=["Academic Years"])


def add_years(d: date, years: int = 1) -> date:
    """
    Safely increments a date by given years, handling leap years.
    """
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def generate_next_academic_year_name(current_name: str) -> str:
    """
    Generates the next sequential academic year label.
    Supports formats like '2027-28' -> '2028-29', '2027-2028' -> '2028-2029', '2027' -> '2028'.
    """
    clean = current_name.strip()
    if "-" in clean:
        parts = clean.split("-")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            start_yr = int(parts[0])
            end_yr = int(parts[1])
            new_start = start_yr + 1
            if len(parts[1]) == 2:
                new_end = (end_yr + 1) % 100
                return f"{new_start}-{new_end:02d}"
            elif len(parts[1]) == 4:
                new_end = end_yr + 1
                return f"{new_start}-{new_end}"

    if clean.isdigit():
        return str(int(clean) + 1)

    import re

    match = re.search(r"(\d{4})-(\d{2,4})", clean)
    if match:
        s = int(match.group(1)) + 1
        e_str = match.group(2)
        if len(e_str) == 2:
            e = (int(e_str) + 1) % 100
            return f"{s}-{e:02d}"
        else:
            e = int(e_str) + 1
            return f"{s}-{e}"

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=f"Unable to determine next academic year label from '{current_name}'.",
    )


@router.post(
    "",
    response_model=AcademicYearResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new academic year",
)
def create_academic_year(
    payload: AcademicYearCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Creates an academic year in DRAFT status.
    - ADMIN can create for any active department.
    - HOD can only create for their own department.
    """
    # Department isolation for HOD
    if current_user.role == UserRole.HOD.value:
        hod_dept = get_user_department_id(current_user, db)
        if not hod_dept or hod_dept != payload.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="HOD can only create academic years for their own department.",
            )

    # Validate department exists and is active
    dept = db.execute(
        select(Department).where(Department.id == payload.department_id)
    ).scalar_one_or_none()
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    if not dept.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create academic year for an inactive department.",
        )

    # Check unique name within department
    existing = db.execute(
        select(AcademicYear).where(
            AcademicYear.department_id == payload.department_id,
            AcademicYear.name == payload.name,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year '{payload.name}' already exists in this department.",
        )

    new_year = AcademicYear(
        department_id=payload.department_id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="DRAFT",
    )
    db.add(new_year)
    db.flush()

    create_audit_log(
        db=db,
        action=AuditAction.ACADEMIC_YEAR_CREATED.value,
        resource_type=AuditResourceType.ACADEMIC_YEAR.value,
        resource_id=new_year.id,
        actor_user_id=current_user.id,
        after_data={
            "name": new_year.name,
            "start_date": str(new_year.start_date),
            "end_date": str(new_year.end_date),
            "status": new_year.status,
            "department_id": str(new_year.department_id),
        },
        context={"department_id": str(new_year.department_id)},
        request=request,
    )

    try:
        db.commit()
        db.refresh(new_year)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year '{payload.name}' already exists in this department.",
        )

    return new_year


@router.get(
    "",
    response_model=List[AcademicYearResponse],
    summary="List academic years visible to authenticated user",
)
def list_academic_years(
    department_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns academic years visible to the authenticated user.
    - ADMIN can see all or filter by department.
    - HOD, FACULTY, STUDENT see only their department's academic years.
    """
    if current_user.role == UserRole.ADMIN.value:
        stmt = select(AcademicYear)
        if department_id is not None:
            stmt = stmt.where(AcademicYear.department_id == department_id)
        stmt = stmt.order_by(AcademicYear.start_date.desc())
        return db.execute(stmt).scalars().all()

    # Scoped non-admin users
    user_dept = get_user_department_id(current_user, db)
    if not user_dept:
        return []

    stmt = (
        select(AcademicYear)
        .where(AcademicYear.department_id == user_dept)
        .order_by(AcademicYear.start_date.desc())
    )
    return db.execute(stmt).scalars().all()


@router.get(
    "/current",
    response_model=AcademicYearResponse,
    summary="Get current ACTIVE academic year for user's department",
)
def get_current_academic_year(
    department_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves the currently ACTIVE academic year.
    - Non-admin users: department is resolved from their profile.
    - ADMIN: department_id query parameter is required.
    """
    if current_user.role == UserRole.ADMIN.value:
        target_dept_id = department_id
        if not target_dept_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="department_id query parameter is required for ADMIN.",
            )
    else:
        target_dept_id = get_user_department_id(current_user, db)
        if not target_dept_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active academic year found (user profile not linked to department).",
            )

    active_years = (
        db.execute(
            select(AcademicYear).where(
                AcademicYear.department_id == target_dept_id,
                AcademicYear.status == "ACTIVE",
            )
        )
        .scalars()
        .all()
    )

    if len(active_years) == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active academic year found for this department.",
        )
    if len(active_years) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Multiple active academic years found for this department due to data anomaly.",
        )

    return active_years[0]


@router.get(
    "/{academic_year_id}",
    response_model=AcademicYearResponse,
    summary="Get single academic year by ID",
)
def get_academic_year(
    academic_year_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves an academic year with strict department isolation.
    Returns 404 for nonexistent resources or cross-department access.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    return year


@router.post(
    "/{academic_year_id}/create-next",
    response_model=AcademicYearWithSemestersResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create next academic year with ODD and EVEN semesters",
)
def create_next_academic_year(
    academic_year_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Generates the next sequential academic year and provisions its ODD and EVEN semesters.
    Transactional: either all structures are created or nothing is persisted.
    Does NOT copy submissions, student records, faculty records, or documents.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    next_name = generate_next_academic_year_name(year.name)
    next_start = add_years(year.start_date, 1)
    next_end = add_years(year.end_date, 1)

    # Check if next year already exists
    existing = db.execute(
        select(AcademicYear).where(
            AcademicYear.department_id == year.department_id,
            AcademicYear.name == next_name,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year '{next_name}' already exists for this department.",
        )

    # Partition semesters: ODD (first half), EVEN (second half)
    midpoint = next_start + (next_end - next_start) // 2
    odd_start = next_start
    odd_end = midpoint
    even_start = midpoint + timedelta(days=1)
    even_end = next_end

    try:
        new_year = AcademicYear(
            department_id=year.department_id,
            name=next_name,
            start_date=next_start,
            end_date=next_end,
            status="DRAFT",
        )
        db.add(new_year)
        db.flush()

        odd_sem = Semester(
            academic_year_id=new_year.id,
            name="Odd Semester",
            code="ODD",
            start_date=odd_start,
            end_date=odd_end,
            status="UPCOMING",
        )
        even_sem = Semester(
            academic_year_id=new_year.id,
            name="Even Semester",
            code="EVEN",
            start_date=even_start,
            end_date=even_end,
            status="UPCOMING",
        )
        db.add_all([odd_sem, even_sem])

        create_audit_log(
            db=db,
            action=AuditAction.ACADEMIC_YEAR_NEXT_CREATED.value,
            resource_type=AuditResourceType.ACADEMIC_YEAR.value,
            resource_id=new_year.id,
            actor_user_id=current_user.id,
            after_data={
                "name": new_year.name,
                "start_date": str(new_year.start_date),
                "end_date": str(new_year.end_date),
                "status": new_year.status,
                "department_id": str(new_year.department_id),
            },
            context={
                "department_id": str(new_year.department_id),
                "source_academic_year_id": str(year.id),
            },
            request=request,
        )

        db.commit()
        db.refresh(new_year)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year '{next_name}' already exists for this department.",
        )
    except Exception:
        db.rollback()
        raise

    return new_year


@router.patch(
    "/{academic_year_id}",
    response_model=AcademicYearResponse,
    summary="Update academic year configuration",
)
def update_academic_year(
    academic_year_id: uuid.UUID,
    payload: AcademicYearUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Updates configuration attributes (name, start_date, end_date) of an academic year.
    Returns HTTP 423 Locked if the academic year is ARCHIVED.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    # Archived year immutability
    if year.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable.",
        )

    before_data = {
        "name": year.name,
        "start_date": str(year.start_date),
        "end_date": str(year.end_date),
        "status": year.status,
    }

    if payload.name is not None and payload.name != year.name:
        dup = db.execute(
            select(AcademicYear).where(
                AcademicYear.department_id == year.department_id,
                AcademicYear.name == payload.name,
                AcademicYear.id != academic_year_id,
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Academic year '{payload.name}' already exists in this department.",
            )
        year.name = payload.name

    new_start = payload.start_date if payload.start_date is not None else year.start_date
    new_end = payload.end_date if payload.end_date is not None else year.end_date
    if new_start >= new_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Academic year end date must be after start date.",
        )

    # Ensure existing semesters remain within bounds
    for sem in year.semesters:
        if sem.start_date < new_start or sem.end_date > new_end:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Academic year dates cannot exclude existing semester '{sem.name}' ({sem.start_date} to {sem.end_date}).",
            )

    year.start_date = new_start
    year.end_date = new_end

    after_data = {
        "name": year.name,
        "start_date": str(year.start_date),
        "end_date": str(year.end_date),
        "status": year.status,
    }

    create_audit_log(
        db=db,
        action=AuditAction.ACADEMIC_YEAR_UPDATED.value,
        resource_type=AuditResourceType.ACADEMIC_YEAR.value,
        resource_id=year.id,
        actor_user_id=current_user.id,
        before_data=before_data,
        after_data=after_data,
        context={"department_id": str(year.department_id)},
        request=request,
    )

    try:
        db.commit()
        db.refresh(year)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Academic year update violates uniqueness constraints.",
        )

    return year


@router.patch(
    "/{academic_year_id}/status",
    response_model=AcademicYearResponse,
    summary="Transition academic year lifecycle status",
)
def update_academic_year_status(
    academic_year_id: uuid.UUID,
    payload: AcademicYearStatusUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Executes controlled lifecycle state transitions:
    - DRAFT -> ACTIVE
    - ACTIVE -> ARCHIVED
    Returns HTTP 423 Locked if already ARCHIVED.
    Returns HTTP 409 Conflict for invalid transitions.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    if year.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable.",
        )

    current_status = year.status
    target_status = payload.status

    if current_status == target_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year is already in '{current_status}' status.",
        )

    if current_status == "DRAFT" and target_status == "ACTIVE":
        # Check if department already has an active academic year
        active_exist = db.execute(
            select(AcademicYear).where(
                AcademicYear.department_id == year.department_id,
                AcademicYear.status == "ACTIVE",
                AcademicYear.id != year.id,
            )
        ).scalar_one_or_none()
        if active_exist is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Department already has an active academic year '{active_exist.name}'. Archive it before activating a new one.",
            )
        year.status = "ACTIVE"
    elif current_status == "ACTIVE" and target_status == "ARCHIVED":
        year.status = "ARCHIVED"
    else:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid academic year status transition from '{current_status}' to '{target_status}'.",
        )

    create_audit_log(
        db=db,
        action=AuditAction.ACADEMIC_YEAR_STATUS_CHANGED.value,
        resource_type=AuditResourceType.ACADEMIC_YEAR.value,
        resource_id=year.id,
        actor_user_id=current_user.id,
        before_data={"status": current_status},
        after_data={"status": target_status},
        context={"department_id": str(year.department_id)},
        request=request,
    )

    db.commit()
    db.refresh(year)
    return year


@router.get(
    "/{academic_year_id}/semesters",
    response_model=List[SemesterResponse],
    summary="List semesters belonging to an academic year",
)
def list_academic_year_semesters(
    academic_year_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns semesters belonging to the specified academic year.
    Enforces department isolation.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    stmt = (
        select(Semester)
        .where(Semester.academic_year_id == academic_year_id)
        .order_by(Semester.start_date)
    )
    return db.execute(stmt).scalars().all()


@router.post(
    "/{academic_year_id}/semesters",
    response_model=SemesterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a semester under an academic year",
)
def create_semester(
    academic_year_id: uuid.UUID,
    payload: SemesterCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Creates a semester under the specified academic year.
    - Code must be ODD or EVEN and unique per year.
    - Dates must fall within academic year start/end dates.
    - Fails with 423 if academic year is ARCHIVED.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    # Check archived year immutability
    if year.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable. Cannot create semesters.",
        )

    # Check duplicate semester code
    dup = db.execute(
        select(Semester).where(
            Semester.academic_year_id == academic_year_id,
            Semester.code == payload.code,
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Semester with code '{payload.code}' already exists for this academic year.",
        )

    # Validate dates fall within academic year
    if payload.start_date < year.start_date or payload.end_date > year.end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Semester dates ({payload.start_date} to {payload.end_date}) must fall within academic year dates ({year.start_date} to {year.end_date}).",
        )

    new_sem = Semester(
        academic_year_id=academic_year_id,
        name=payload.name,
        code=payload.code,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="UPCOMING",
    )
    db.add(new_sem)
    db.flush()

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SEMESTER_CREATED,
        resource_type=AuditResourceType.SEMESTER,
        resource_id=new_sem.id,
        result=AuditResult.SUCCESS,
        after_data={
            "id": str(new_sem.id),
            "academic_year_id": str(academic_year_id),
            "name": new_sem.name,
            "code": new_sem.code,
            "start_date": str(new_sem.start_date),
            "end_date": str(new_sem.end_date),
            "status": new_sem.status,
        },
        context={"department_id": str(year.department_id)},
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(new_sem)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Semester with code '{payload.code}' already exists for this academic year.",
        )

    return new_sem


@router.get(
    "/{academic_year_id}/categories",
    response_model=List[AcademicYearCategoryResponse],
    summary="List categories configured for an academic year",
)
def list_academic_year_categories(
    academic_year_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns categories configured for a specific academic year.
    - Department authorization is strictly enforced.
    - Students and faculty only see enabled categories.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    stmt = select(AcademicYearCategory).where(
        AcademicYearCategory.academic_year_id == academic_year_id
    )
    if current_user.role in (UserRole.STUDENT.value, UserRole.FACULTY.value):
        stmt = stmt.where(AcademicYearCategory.is_enabled == True)
    stmt = stmt.order_by(AcademicYearCategory.created_at.asc())
    return db.execute(stmt).scalars().all()


@router.put(
    "/{academic_year_id}/categories",
    response_model=List[AcademicYearCategoryResponse],
    summary="Configure categories available for an academic year",
)
def configure_academic_year_categories(
    academic_year_id: uuid.UUID,
    payload: AcademicYearCategoryConfig,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Configures which categories are enabled or disabled for an academic year.
    - Restricted to ADMIN and HOD roles with department authorization.
    - Returns HTTP 423 Locked if the academic year is ARCHIVED.
    - Returns HTTP 404 if any category ID does not exist.
    - Operation is transactional.
    """
    year = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    if current_user.role != UserRole.ADMIN.value:
        user_dept = get_user_department_id(current_user, db)
        if not user_dept or user_dept != year.department_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Academic year not found.",
            )

    if year.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable. Cannot configure categories.",
        )

    req_cat_ids = [item.category_id for item in payload.categories]
    if len(req_cat_ids) != len(set(req_cat_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate category IDs in configuration request.",
        )

    # Validate that all categories exist
    if req_cat_ids:
        existing_cats = (
            db.execute(select(Category.id).where(Category.id.in_(req_cat_ids)))
            .scalars()
            .all()
        )
        existing_cat_set = set(existing_cats)
        for cat_id in req_cat_ids:
            if cat_id not in existing_cat_set:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Category '{cat_id}' not found.",
                )

    try:
        existing_configs = {
            cfg.category_id: cfg
            for cfg in db.execute(
                select(AcademicYearCategory).where(
                    AcademicYearCategory.academic_year_id == academic_year_id
                )
            )
            .scalars()
            .all()
        }

        result = []
        for item in payload.categories:
            if item.category_id in existing_configs:
                cfg = existing_configs[item.category_id]
                cfg.is_enabled = item.is_enabled
                result.append(cfg)
            else:
                new_cfg = AcademicYearCategory(
                    academic_year_id=academic_year_id,
                    category_id=item.category_id,
                    is_enabled=item.is_enabled,
                )
                db.add(new_cfg)
                result.append(new_cfg)

        create_audit_log(
            db=db,
            action=AuditAction.ACADEMIC_YEAR_CATEGORY_CONFIGURED.value,
            resource_type=AuditResourceType.ACADEMIC_YEAR.value,
            resource_id=year.id,
            actor_user_id=current_user.id,
            after_data={
                "categories": [
                    {"category_id": str(item.category_id), "is_enabled": item.is_enabled}
                    for item in payload.categories
                ]
            },
            context={"department_id": str(year.department_id)},
            request=request,
        )

        db.commit()
        for r in result:
            db.refresh(r)
        return result
    except Exception:
        db.rollback()
        raise

