import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.database import get_analytics_db
from app.analytics.models.dim_department import DimDepartment
from app.analytics.services.academic_analytics import (
    get_academic_year_summary,
    get_category_participation,
    get_department_comparison,
    get_semester_comparison,
)
from app.analytics.services.submission_analytics import (
    get_student_participation,
    get_submission_summary,
    get_submission_trends,
    get_submissions_by_category,
    get_submissions_by_department,
    get_submissions_by_semester,
    get_submissions_by_status,
    parse_uuid,
)
from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.schemas.analytics import (
    AcademicYearSummaryItem,
    CategoryParticipationItem,
    CategorySubmissionCountItem,
    DepartmentComparisonItem,
    DepartmentSubmissionStatsItem,
    SemesterComparisonItem,
    SemesterSubmissionCountItem,
    StudentParticipationItem,
    SubmissionStatusCountItem,
    SubmissionSummaryResponse,
    SubmissionTrendItem,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def authorize_and_resolve_scope(
    current_user: User,
    core_db: Session,
    analytics_db: Session,
    requested_dept: Optional[str] = None,
    allow_student: bool = False,
) -> tuple[Optional[str], Optional[uuid.UUID]]:
    """
    Enforces strict role-based access control and department boundary isolation:
    - STUDENT: Blocked if allow_student=False. If allow_student=True, cannot query department filters;
               their student_id is returned to scope calculations to their personal achievements.
    - FACULTY / HOD: Scoped strictly to their affiliated academic department.
                     Attempting to query other departments raises HTTP 403 Forbidden.
    - ADMIN: Unrestricted global access; can query all departments or filter by specific department.

    Returns:
        tuple (resolved_department_filter, resolved_student_id)
    """
    # 1. STUDENT access validation
    if current_user.role == UserRole.STUDENT.value:
        if not allow_student:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: Students may not access department-wide or comparative analytics.",
            )
        if requested_dept is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: Students may not query department-level analytics.",
            )
        student_id = current_user.student.id if current_user.student else None
        return (None, student_id)

    # 2. FACULTY / HOD department isolation
    if current_user.role in (UserRole.FACULTY.value, UserRole.HOD.value):
        user_dept_id = get_user_department_id(current_user, core_db)
        if not user_dept_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: No department profile associated with this account.",
            )

        # Lookup user's department code in dim_department
        dept_code = analytics_db.execute(
            select(DimDepartment.department_code).where(
                DimDepartment.department_id == user_dept_id,
                DimDepartment.is_current.is_(True),
            )
        ).scalar_one_or_none()

        if requested_dept:
            req_uuid = parse_uuid(requested_dept)
            if req_uuid:
                if req_uuid != user_dept_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access forbidden: Cross-department analytics access is not permitted.",
                    )
            else:
                if not dept_code or requested_dept.upper() != dept_code.upper():
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access forbidden: Cross-department analytics access is not permitted.",
                    )
            return (requested_dept, None)
        else:
            return (str(user_dept_id), None)

    # 3. ADMIN global access
    if current_user.role == UserRole.ADMIN.value:
        return (requested_dept, None)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access forbidden: User role not authorized for analytics.",
    )


@router.get(
    "/submissions/summary",
    response_model=SubmissionSummaryResponse,
    summary="Get submission workflow and outcome summary",
    description="Returns aggregate submission volume, status counts, document totals, and division-safe approval/rejection rates from the dimensional warehouse.",
)
def get_summary(
    department: Optional[str] = Query(None, description="Department code (e.g. CSE) or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label (e.g. 2026-27) or UUID"),
    semester: Optional[str] = Query(None, description="Semester code (e.g. ODD, EVEN) or UUID"),
    category: Optional[str] = Query(None, description="Category code (e.g. DEV_HACKATHON) or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status (DRAFT, PENDING_REVIEW, APPROVED, REJECTED)"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_submission_summary(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/submissions/by-status",
    response_model=List[SubmissionStatusCountItem],
    summary="Get submission volume grouped by status",
    description="Returns submission counts categorized by workflow status (DRAFT, PENDING_REVIEW, APPROVED, REJECTED).",
)
def get_by_status(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_submissions_by_status(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/submissions/by-category",
    response_model=List[CategorySubmissionCountItem],
    summary="Get submission counts grouped by achievement category",
    description="Returns submission volume, approvals, rejections, and pending counts per category dimension.",
)
def get_by_category(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_submissions_by_category(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/submissions/by-semester",
    response_model=List[SemesterSubmissionCountItem],
    summary="Get submission counts grouped by semester",
    description="Returns submission volume and review outcomes aggregated by academic year and semester dimensions.",
)
def get_by_semester(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_submissions_by_semester(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/submissions/trend",
    response_model=List[SubmissionTrendItem],
    summary="Get submission time-series trend",
    description="Returns submission volume trends across calendar periods (monthly YYYY-MM or daily YYYY-MM-DD) using dim_date.",
)
def get_trend(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    interval: str = Query("month", description="Grouping interval: 'month' or 'date'"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_submission_trends(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
        interval=interval,
    )


@router.get(
    "/submissions/by-department",
    response_model=List[DepartmentSubmissionStatsItem],
    summary="Get department-wise submission statistics",
    description="Returns submission and document counts per department. Restricted to Faculty/HOD own department or Admin globally.",
)
def get_by_department(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, _ = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=False
    )
    return get_submissions_by_department(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/students/participation",
    response_model=List[StudentParticipationItem],
    summary="Get student participation statistics",
    description="Returns student participation activity and submission counts. Forbidden for students.",
)
def get_students_participation(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    order_by: str = Query("submissions_desc", description="Order by: 'submissions_desc', 'approved_desc', 'name_asc'"),
    limit: int = Query(50, ge=1, le=500, description="Maximum student records to return"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, _ = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=False
    )
    return get_student_participation(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        order_by=order_by,
        limit=limit,
    )


@router.get(
    "/academic-years/summary",
    response_model=List[AcademicYearSummaryItem],
    summary="Get academic year summary statistics",
    description="Returns multi-year submission volume, approvals, document totals, and approval rates.",
)
def get_ay_summary(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_academic_year_summary(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/semesters/comparison",
    response_model=List[SemesterComparisonItem],
    summary="Get semester comparison statistics",
    description="Compares submission performance and approval rates between ODD and EVEN semester cycles.",
)
def get_sem_comparison(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_semester_comparison(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/categories/participation",
    response_model=List[CategoryParticipationItem],
    summary="Get category participation statistics",
    description="Returns category-level utilization, submission volume, and approval percentages.",
)
def get_cat_participation(
    department: Optional[str] = Query(None, description="Department code or UUID"),
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    resolved_dept, student_id = authorize_and_resolve_scope(
        current_user, core_db, analytics_db, department, allow_student=True
    )
    return get_category_participation(
        db=analytics_db,
        department=resolved_dept,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )


@router.get(
    "/departments/comparison",
    response_model=List[DepartmentComparisonItem],
    summary="Get cross-department comparison statistics",
    description="Cross-departmental benchmarking comparison on total submissions and approval rates. Restricted to ADMIN.",
)
def get_dept_comparison(
    academic_year: Optional[str] = Query(None, description="Academic year label or UUID"),
    semester: Optional[str] = Query(None, description="Semester code or UUID"),
    category: Optional[str] = Query(None, description="Category code or UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Workflow status"),
    approved_only: bool = Query(False, description="Filter for approved records only"),
    date_from: Optional[date] = Query(None, description="Filter submissions from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter submissions up to date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    core_db: Session = Depends(get_db),
    analytics_db: Session = Depends(get_analytics_db),
):
    if current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Cross-department comparative analytics is restricted to administrators.",
        )
    return get_department_comparison(
        db=analytics_db,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status_filter,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
    )
