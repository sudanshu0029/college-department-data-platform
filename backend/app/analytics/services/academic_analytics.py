import uuid
from datetime import date
from typing import Any, List, Optional, Set

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.fact_submissions import FactSubmissions
from app.analytics.services.submission_analytics import apply_submission_filters
from app.schemas.analytics import (
    AcademicYearSummaryItem,
    CategoryParticipationItem,
    DepartmentComparisonItem,
    SemesterComparisonItem,
)


def get_academic_year_summary(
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
) -> List[AcademicYearSummaryItem]:
    """
    Computes academic performance and submission volumes grouped across academic years.
    """
    joined_tables: Set[Any] = {DimAcademicYear}

    stmt = select(
        DimAcademicYear.academic_year_name.label("academic_year"),
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
        func.coalesce(func.sum(FactSubmissions.document_count), 0).label("total_documents"),
    ).select_from(FactSubmissions).join(
        DimAcademicYear, FactSubmissions.academic_year_key == DimAcademicYear.academic_year_key
    ).group_by(
        DimAcademicYear.academic_year_name,
    ).order_by(desc("academic_year"))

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
    results: List[AcademicYearSummaryItem] = []
    for r in rows:
        total = int(r.submission_count)
        approved = int(r.approved_count)
        rate = round(float(approved) / float(total), 4) if total > 0 else 0.0
        results.append(
            AcademicYearSummaryItem(
                academic_year=r.academic_year,
                submission_count=total,
                approved_count=approved,
                rejected_count=int(r.rejected_count),
                pending_count=int(r.pending_count),
                total_documents=int(r.total_documents),
                approval_rate=rate,
            )
        )
    return results


def get_semester_comparison(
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
) -> List[SemesterComparisonItem]:
    """
    Compares achievement volume and outcomes between ODD and EVEN semester cycles.
    """
    joined_tables: Set[Any] = {DimSemester}

    stmt = select(
        DimSemester.semester_code.label("semester_type"),
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("submission_count"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_count"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_count"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_count"),
    ).select_from(FactSubmissions).join(
        DimSemester, FactSubmissions.semester_key == DimSemester.semester_key
    ).group_by(
        DimSemester.semester_code,
    ).order_by("semester_type")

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
    results: List[SemesterComparisonItem] = []
    for r in rows:
        total = int(r.submission_count)
        approved = int(r.approved_count)
        rate = round(float(approved) / float(total), 4) if total > 0 else 0.0
        results.append(
            SemesterComparisonItem(
                semester_type=r.semester_type,
                submission_count=total,
                approved_count=approved,
                rejected_count=int(r.rejected_count),
                pending_count=int(r.pending_count),
                approval_rate=rate,
            )
        )
    return results


def get_category_participation(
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
) -> List[CategoryParticipationItem]:
    """
    Evaluates category participation rates and approval percentages.
    """
    joined_tables: Set[Any] = {DimCategory}

    stmt = select(
        DimCategory.category_key,
        DimCategory.category_code,
        DimCategory.category_name,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("total_submissions"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_submissions"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_submissions"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_submissions"),
    ).select_from(FactSubmissions).join(
        DimCategory, FactSubmissions.category_key == DimCategory.category_key
    ).group_by(
        DimCategory.category_key,
        DimCategory.category_code,
        DimCategory.category_name,
    ).order_by(desc("total_submissions"))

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
    results: List[CategoryParticipationItem] = []
    for r in rows:
        total = int(r.total_submissions)
        approved = int(r.approved_submissions)
        rate = round(float(approved) / float(total), 4) if total > 0 else 0.0
        results.append(
            CategoryParticipationItem(
                category_key=r.category_key,
                category_code=r.category_code,
                category_name=r.category_name,
                total_submissions=total,
                approved_submissions=approved,
                rejected_submissions=int(r.rejected_submissions),
                pending_submissions=int(r.pending_submissions),
                approval_rate=rate,
            )
        )
    return results


def get_department_comparison(
    db: Session,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    approved_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> List[DepartmentComparisonItem]:
    """
    Performs institutional cross-departmental benchmarking on submission activity and approval outcomes.
    """
    joined_tables: Set[Any] = {DimDepartment}

    stmt = select(
        DimDepartment.department_key,
        DimDepartment.department_code,
        DimDepartment.department_name,
        func.coalesce(func.sum(FactSubmissions.submission_count), 0).label("total_submissions"),
        func.coalesce(func.sum(FactSubmissions.approved_count), 0).label("approved_submissions"),
        func.coalesce(func.sum(FactSubmissions.rejected_count), 0).label("rejected_submissions"),
        func.coalesce(func.sum(FactSubmissions.pending_count), 0).label("pending_submissions"),
        func.coalesce(func.sum(FactSubmissions.document_count), 0).label("total_documents"),
    ).select_from(FactSubmissions).join(
        DimDepartment, FactSubmissions.department_key == DimDepartment.department_key
    ).group_by(
        DimDepartment.department_key,
        DimDepartment.department_code,
        DimDepartment.department_name,
    ).order_by(desc("total_submissions"))

    stmt = apply_submission_filters(
        stmt,
        joined_tables=joined_tables,
        department=None,
        academic_year=academic_year,
        semester=semester,
        category=category,
        status=status,
        approved_only=approved_only,
        date_from=date_from,
        date_to=date_to,
    )

    rows = db.execute(stmt).all()
    results: List[DepartmentComparisonItem] = []
    for r in rows:
        total = int(r.total_submissions)
        approved = int(r.approved_submissions)
        rate = round(float(approved) / float(total), 4) if total > 0 else 0.0
        results.append(
            DepartmentComparisonItem(
                department_key=r.department_key,
                department_code=r.department_code,
                department_name=r.department_name,
                total_submissions=total,
                approved_submissions=approved,
                rejected_submissions=int(r.rejected_submissions),
                pending_submissions=int(r.pending_submissions),
                total_documents=int(r.total_documents),
                approval_rate=rate,
            )
        )
    return results
