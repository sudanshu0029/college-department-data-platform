import uuid
from datetime import date
from typing import Any, List, Optional, Set

from sqlalchemy import String, case, cast, desc, func, select
from sqlalchemy.orm import Session

from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_date import DimDate
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.analytics.models.fact_submissions import FactSubmissions
from app.schemas.analytics import (
    CategorySubmissionCountItem,
    DepartmentSubmissionStatsItem,
    SemesterSubmissionCountItem,
    StudentParticipationItem,
    SubmissionStatusCountItem,
    SubmissionSummaryResponse,
    SubmissionTrendItem,
)


def parse_uuid(val: Any) -> Optional[uuid.UUID]:
    """Safely converts string or UUID object to a UUID, returning None if invalid."""
    if isinstance(val, uuid.UUID):
        return val
    if isinstance(val, str):
        try:
            return uuid.UUID(val)
        except (ValueError, AttributeError):
            return None
    return None


def apply_submission_filters(
    stmt,
    joined_tables: Set[Any],
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
):
    """
    Applies standard SQL filters to queries on FactSubmissions using bound parameters.
    Joins dimensions dynamically only when required to satisfy filters.
    """
    if student_id is not None:
        stmt = stmt.where(FactSubmissions.student_id == student_id)

    if approved_only:
        stmt = stmt.where(FactSubmissions.status == "APPROVED")
    elif status:
        stmt = stmt.where(FactSubmissions.status == status.upper())

    if department:
        dept_uuid = parse_uuid(department)
        if dept_uuid:
            stmt = stmt.where(FactSubmissions.department_id == dept_uuid)
        else:
            if DimDepartment not in joined_tables:
                stmt = stmt.join(DimDepartment, FactSubmissions.department_key == DimDepartment.department_key)
                joined_tables.add(DimDepartment)
            stmt = stmt.where(func.upper(DimDepartment.department_code) == department.upper())

    if academic_year:
        ay_uuid = parse_uuid(academic_year)
        if ay_uuid:
            stmt = stmt.where(FactSubmissions.academic_year_id == ay_uuid)
        else:
            if DimAcademicYear not in joined_tables:
                stmt = stmt.join(DimAcademicYear, FactSubmissions.academic_year_key == DimAcademicYear.academic_year_key)
                joined_tables.add(DimAcademicYear)
            stmt = stmt.where(DimAcademicYear.academic_year_name == academic_year)

    if semester:
        sem_uuid = parse_uuid(semester)
        if sem_uuid:
            stmt = stmt.where(FactSubmissions.semester_id == sem_uuid)
        else:
            if DimSemester not in joined_tables:
                stmt = stmt.join(DimSemester, FactSubmissions.semester_key == DimSemester.semester_key)
                joined_tables.add(DimSemester)
            stmt = stmt.where(func.upper(DimSemester.semester_code) == semester.upper())

    if category:
        cat_uuid = parse_uuid(category)
        if cat_uuid:
            stmt = stmt.where(FactSubmissions.category_id == cat_uuid)
        else:
            if DimCategory not in joined_tables:
                stmt = stmt.join(DimCategory, FactSubmissions.category_key == DimCategory.category_key)
                joined_tables.add(DimCategory)
            stmt = stmt.where(func.upper(DimCategory.category_code) == category.upper())

    if date_from or date_to:
        if DimDate not in joined_tables:
            stmt = stmt.join(DimDate, FactSubmissions.submitted_date_key == DimDate.date_key)
            joined_tables.add(DimDate)
        if date_from:
            stmt = stmt.where(DimDate.full_date >= date_from)
        if date_to:
            stmt = stmt.where(DimDate.full_date <= date_to)

    return stmt


def get_submission_summary(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
) -> SubmissionSummaryResponse:
    """
    Computes high-level aggregated submission volume, status counts, document counts,
    and safe approval/rejection rates directly from fact_submissions.
    """
    joined_tables: Set[Any] = set()

    stmt = select(
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("total_submissions"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_submissions"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_submissions"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_submissions"),
        func.coalesce(func.sum(FactSubmissions.document_count), 0).label("total_documents"),
        func.coalesce(
            func.sum(
                case((FactSubmissions.status == "DRAFT", 1), else_=0)
            ),
            0,
        ).label("draft_submissions"),
    ).select_from(FactSubmissions)

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    row = db.execute(stmt).one()

    total = int(row.total_submissions or 0)
    approved = int(row.approved_submissions or 0)
    rejected = int(row.rejected_submissions or 0)
    pending = int(row.pending_submissions or 0)
    drafts = int(row.draft_submissions or 0)
    documents = int(row.total_documents or 0)

    # Division-by-zero safe calculations
    approval_rate = round(float(approved) / float(total), 4) if total > 0 else 0.0
    rejection_rate = round(float(rejected) / float(total), 4) if total > 0 else 0.0

    return SubmissionSummaryResponse(
        total_submissions=total,
        approved_submissions=approved,
        rejected_submissions=rejected,
        pending_submissions=pending,
        draft_submissions=drafts,
        total_documents=documents,
        approval_rate=approval_rate,
        rejection_rate=rejection_rate,
    )


def get_submissions_by_status(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
) -> List[SubmissionStatusCountItem]:
    """
    Returns submission counts aggregated by workflow status.
    """
    joined_tables: Set[Any] = set()

    stmt = select(
        FactSubmissions.status,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
    ).select_from(FactSubmissions).group_by(FactSubmissions.status).order_by(desc("submission_count"))

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    rows = db.execute(stmt).all()
    return [
        SubmissionStatusCountItem(
            status=r.status,
            submission_count=int(r.submission_count),
        )
        for r in rows
    ]


def get_submissions_by_category(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
) -> List[CategorySubmissionCountItem]:
    """
    Returns submission counts and outcomes aggregated by category dimension.
    """
    joined_tables: Set[Any] = {DimCategory}

    stmt = select(
        DimCategory.category_key,
        DimCategory.category_name,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
    ).select_from(FactSubmissions).join(
        DimCategory, FactSubmissions.category_key == DimCategory.category_key
    ).group_by(
        DimCategory.category_key,
        DimCategory.category_name,
    ).order_by(desc("submission_count"))

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    rows = db.execute(stmt).all()
    return [
        CategorySubmissionCountItem(
            category_key=r.category_key,
            category_name=r.category_name,
            submission_count=int(r.submission_count),
            approved_count=int(r.approved_count),
            rejected_count=int(r.rejected_count),
            pending_count=int(r.pending_count),
        )
        for r in rows
    ]


def get_submissions_by_semester(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
) -> List[SemesterSubmissionCountItem]:
    """
    Returns submission counts aggregated by academic year and semester dimensions.
    """
    joined_tables: Set[Any] = {DimSemester, DimAcademicYear}

    stmt = select(
        DimAcademicYear.academic_year_name.label("academic_year"),
        DimSemester.semester_name.label("semester"),
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
    ).select_from(FactSubmissions).join(
        DimSemester, FactSubmissions.semester_key == DimSemester.semester_key
    ).join(
        DimAcademicYear, FactSubmissions.academic_year_key == DimAcademicYear.academic_year_key
    ).group_by(
        DimAcademicYear.academic_year_name,
        DimSemester.semester_name,
    ).order_by("academic_year", "semester")

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    rows = db.execute(stmt).all()
    return [
        SemesterSubmissionCountItem(
            academic_year=r.academic_year,
            semester=r.semester,
            submission_count=int(r.submission_count),
            approved_count=int(r.approved_count),
            rejected_count=int(r.rejected_count),
            pending_count=int(r.pending_count),
        )
        for r in rows
    ]


def get_submission_trends(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
    interval: str = "month",
) -> List[SubmissionTrendItem]:
    """
    Computes submission trend over time (by month YYYY-MM or by date YYYY-MM-DD)
    leveraging the dimensional calendar table (dim_date).
    """
    joined_tables: Set[Any] = {DimDate}

    if interval == "date":
        period_expr = cast(DimDate.full_date, String).label("period")
        group_cols = [DimDate.full_date, period_expr]
        order_cols = [DimDate.full_date]
    else:
        # Default: monthly period YYYY-MM
        period_expr = func.concat(
            DimDate.year_number,
            "-",
            func.lpad(cast(DimDate.month_number, String), 2, "0"),
        ).label("period")
        group_cols = [DimDate.year_number, DimDate.month_number, period_expr]
        order_cols = [DimDate.year_number, DimDate.month_number]

    stmt = select(
        period_expr,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
    ).select_from(FactSubmissions).join(
        DimDate, FactSubmissions.submitted_date_key == DimDate.date_key
    ).where(
        DimDate.date_key != 0
    ).group_by(
        *group_cols
    ).order_by(
        *order_cols
    )

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    rows = db.execute(stmt).all()
    return [
        SubmissionTrendItem(
            period=str(r.period),
            submission_count=int(r.submission_count),
            approved_count=int(r.approved_count),
            rejected_count=int(r.rejected_count),
            pending_count=int(r.pending_count),
        )
        for r in rows
    ]


def get_submissions_by_department(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
) -> List[DepartmentSubmissionStatsItem]:
    """
    Computes submission metrics and evidence document volume per department.
    """
    joined_tables: Set[Any] = {DimDepartment}

    stmt = select(
        DimDepartment.department_code,
        DimDepartment.department_name,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
        func.coalesce(func.sum(FactSubmissions.document_count), 0).label("total_documents"),
    ).select_from(FactSubmissions).join(
        DimDepartment, FactSubmissions.department_key == DimDepartment.department_key
    ).group_by(
        DimDepartment.department_code,
        DimDepartment.department_name,
    ).order_by(desc("submission_count"))

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    rows = db.execute(stmt).all()
    return [
        DepartmentSubmissionStatsItem(
            department_code=r.department_code,
            department_name=r.department_name,
            submission_count=int(r.submission_count),
            approved_count=int(r.approved_count),
            rejected_count=int(r.rejected_count),
            pending_count=int(r.pending_count),
            total_documents=int(r.total_documents),
        )
        for r in rows
    ]


def get_student_participation(
    db: Session,
    department: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[uuid.UUID] = None,
    order_by: str = "submissions_desc",
    limit: int = 50,
) -> List[StudentParticipationItem]:
    """
    Computes individual student participation and achievement statistics.
    Joins SCD Type 2 dim_student via immutable student_key surrogate foreign key.
    """
    joined_tables: Set[Any] = {DimStudent, DimDepartment}

    stmt = select(
        FactSubmissions.student_key,
        DimStudent.student_id,
        DimStudent.full_name.label("student_name"),
        DimDepartment.department_code.label("department"),
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
    ).select_from(FactSubmissions).join(
        DimStudent, FactSubmissions.student_key == DimStudent.student_key
    ).join(
        DimDepartment, FactSubmissions.department_key == DimDepartment.department_key
    ).group_by(
        FactSubmissions.student_key,
        DimStudent.student_id,
        DimStudent.full_name,
        DimDepartment.department_code,
    )

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=department,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
        student_id=student_id,
    )

    if order_by == "approved_desc":
        stmt = stmt.order_by(desc("approved_count"), desc("submission_count"))
    elif order_by == "name_asc":
        stmt = stmt.order_by(DimStudent.full_name.asc())
    else:
        stmt = stmt.order_by(desc("submission_count"), desc("approved_count"))

    if limit > 0:
        stmt = stmt.limit(limit)

    rows = db.execute(stmt).all()
    return [
        StudentParticipationItem(
            student_key=r.student_key,
            student_id=r.student_id,
            student_name=r.student_name,
            department=r.department,
            submission_count=int(r.submission_count),
            approved_count=int(r.approved_count),
            rejected_count=int(r.rejected_count),
            pending_count=int(r.pending_count),
        )
        for r in rows
    ]
