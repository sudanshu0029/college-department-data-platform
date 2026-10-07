import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_faculty import DimFaculty
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.analytics.models.fact_submissions import FactSubmissions

logger = logging.getLogger("etl.load")


def load_departments(
    session: Session,
    departments: List[Dict[str, Any]],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads departments into cddp_analytics.dim_department implementing SCD Type 2.
    Tracked attributes: department_name, is_active.
    Returns: (loaded_count, department_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}
    now = datetime.now(timezone.utc)

    for item in departments:
        dept_id = item["department_id"]

        # Find currently active warehouse row for this department
        current_row = session.execute(
            select(DimDepartment).where(
                DimDepartment.department_id == dept_id,
                DimDepartment.is_current.is_(True),
            )
        ).scalar_one_or_none()

        if current_row is None:
            # Insert initial record
            new_dim = DimDepartment(
                department_id=dept_id,
                department_code=item["department_code"],
                department_name=item["department_name"],
                is_active=item["is_active"],
                effective_start_date=item.get("source_updated_at") or now,
                effective_end_date=None,
                is_current=True,
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(new_dim)
            session.flush()
            key_map[dept_id] = new_dim.department_key
            loaded_count += 1
        else:
            # Check if tracked attributes changed (SCD Type 2)
            tracked_changed = (
                current_row.department_name != item["department_name"]
                or current_row.is_active != item["is_active"]
                or current_row.department_code != item["department_code"]
            )

            if tracked_changed:
                # 1. Expire current row
                current_row.is_current = False
                current_row.effective_end_date = item.get("source_updated_at") or now
                current_row.updated_at = now

                # 2. Insert new current row
                new_dim = DimDepartment(
                    department_id=dept_id,
                    department_code=item["department_code"],
                    department_name=item["department_name"],
                    is_active=item["is_active"],
                    effective_start_date=item.get("source_updated_at") or now,
                    effective_end_date=None,
                    is_current=True,
                    source_updated_at=item.get("source_updated_at"),
                )
                session.add(new_dim)
                session.flush()
                key_map[dept_id] = new_dim.department_key
                loaded_count += 1
            else:
                # No change in tracked attributes: update in-place, preserve surrogate key
                current_row.source_updated_at = item.get("source_updated_at")
                key_map[dept_id] = current_row.department_key

    session.flush()
    return loaded_count, key_map


def load_students(
    session: Session,
    students: List[Dict[str, Any]],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads students into cddp_analytics.dim_student implementing SCD Type 2.
    Tracked attributes: roll_number, first_name, last_name, full_name,
                        department_code, admission_year, graduation_year, is_active.
    Returns: (loaded_count, student_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}
    now = datetime.now(timezone.utc)

    for item in students:
        stu_id = item["student_id"]

        current_row = session.execute(
            select(DimStudent).where(
                DimStudent.student_id == stu_id,
                DimStudent.is_current.is_(True),
            )
        ).scalar_one_or_none()

        if current_row is None:
            new_dim = DimStudent(
                student_id=stu_id,
                roll_number=item["roll_number"],
                first_name=item["first_name"],
                last_name=item["last_name"],
                full_name=item["full_name"],
                department_id=item["department_id"],
                department_code=item["department_code"],
                admission_year=item["admission_year"],
                graduation_year=item.get("graduation_year"),
                is_active=item["is_active"],
                effective_start_date=item.get("source_updated_at") or now,
                effective_end_date=None,
                is_current=True,
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(new_dim)
            session.flush()
            key_map[stu_id] = new_dim.student_key
            loaded_count += 1
        else:
            tracked_changed = (
                current_row.roll_number != item["roll_number"]
                or current_row.first_name != item["first_name"]
                or current_row.last_name != item["last_name"]
                or current_row.full_name != item["full_name"]
                or current_row.department_code != item["department_code"]
                or current_row.admission_year != item["admission_year"]
                or current_row.graduation_year != item.get("graduation_year")
                or current_row.is_active != item["is_active"]
            )

            if tracked_changed:
                current_row.is_current = False
                current_row.effective_end_date = item.get("source_updated_at") or now
                current_row.updated_at = now

                new_dim = DimStudent(
                    student_id=stu_id,
                    roll_number=item["roll_number"],
                    first_name=item["first_name"],
                    last_name=item["last_name"],
                    full_name=item["full_name"],
                    department_id=item["department_id"],
                    department_code=item["department_code"],
                    admission_year=item["admission_year"],
                    graduation_year=item.get("graduation_year"),
                    is_active=item["is_active"],
                    effective_start_date=item.get("source_updated_at") or now,
                    effective_end_date=None,
                    is_current=True,
                    source_updated_at=item.get("source_updated_at"),
                )
                session.add(new_dim)
                session.flush()
                key_map[stu_id] = new_dim.student_key
                loaded_count += 1
            else:
                current_row.source_updated_at = item.get("source_updated_at")
                key_map[stu_id] = current_row.student_key

    session.flush()
    return loaded_count, key_map


def load_faculty(
    session: Session,
    faculty: List[Dict[str, Any]],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads faculty into cddp_analytics.dim_faculty implementing SCD Type 2.
    Tracked attributes: employee_id, first_name, last_name, full_name,
                        designation, department_code, is_active.
    Returns: (loaded_count, faculty_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}
    now = datetime.now(timezone.utc)

    for item in faculty:
        fac_id = item["faculty_id"]

        current_row = session.execute(
            select(DimFaculty).where(
                DimFaculty.faculty_id == fac_id,
                DimFaculty.is_current.is_(True),
            )
        ).scalar_one_or_none()

        if current_row is None:
            new_dim = DimFaculty(
                faculty_id=fac_id,
                employee_id=item["employee_id"],
                first_name=item["first_name"],
                last_name=item["last_name"],
                full_name=item["full_name"],
                designation=item["designation"],
                department_id=item["department_id"],
                department_code=item["department_code"],
                is_active=item["is_active"],
                effective_start_date=item.get("source_updated_at") or now,
                effective_end_date=None,
                is_current=True,
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(new_dim)
            session.flush()
            key_map[fac_id] = new_dim.faculty_key
            loaded_count += 1
        else:
            tracked_changed = (
                current_row.employee_id != item["employee_id"]
                or current_row.first_name != item["first_name"]
                or current_row.last_name != item["last_name"]
                or current_row.full_name != item["full_name"]
                or current_row.designation != item["designation"]
                or current_row.department_code != item["department_code"]
                or current_row.is_active != item["is_active"]
            )

            if tracked_changed:
                current_row.is_current = False
                current_row.effective_end_date = item.get("source_updated_at") or now
                current_row.updated_at = now

                new_dim = DimFaculty(
                    faculty_id=fac_id,
                    employee_id=item["employee_id"],
                    first_name=item["first_name"],
                    last_name=item["last_name"],
                    full_name=item["full_name"],
                    designation=item["designation"],
                    department_id=item["department_id"],
                    department_code=item["department_code"],
                    is_active=item["is_active"],
                    effective_start_date=item.get("source_updated_at") or now,
                    effective_end_date=None,
                    is_current=True,
                    source_updated_at=item.get("source_updated_at"),
                )
                session.add(new_dim)
                session.flush()
                key_map[fac_id] = new_dim.faculty_key
                loaded_count += 1
            else:
                current_row.source_updated_at = item.get("source_updated_at")
                key_map[fac_id] = current_row.faculty_key

    session.flush()
    return loaded_count, key_map


def load_academic_years(
    session: Session,
    academic_years: List[Dict[str, Any]],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads academic years into cddp_analytics.dim_academic_year idempotently.
    Preserves surrogate key across updates.
    Returns: (loaded_count, academic_year_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}

    for item in academic_years:
        ay_id = item["academic_year_id"]

        existing = session.execute(
            select(DimAcademicYear).where(DimAcademicYear.academic_year_id == ay_id)
        ).scalar_one_or_none()

        if existing is None:
            dim = DimAcademicYear(
                academic_year_id=ay_id,
                department_id=item.get("department_id"),
                academic_year_name=item["academic_year_name"],
                start_date=item["start_date"],
                end_date=item["end_date"],
                status=item["status"],
                is_current=item["is_current"],
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(dim)
            session.flush()
            key_map[ay_id] = dim.academic_year_key
            loaded_count += 1
        else:
            existing.department_id = item.get("department_id")
            existing.academic_year_name = item["academic_year_name"]
            existing.start_date = item["start_date"]
            existing.end_date = item["end_date"]
            existing.status = item["status"]
            existing.is_current = item["is_current"]
            existing.source_updated_at = item.get("source_updated_at")
            key_map[ay_id] = existing.academic_year_key

    session.flush()
    return loaded_count, key_map


def load_semesters(
    session: Session,
    semesters: List[Dict[str, Any]],
    ay_key_map: Dict[UUID, int],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads semesters into cddp_analytics.dim_semester idempotently.
    Maintains hierarchical link to dim_academic_year.academic_year_key.
    Returns: (loaded_count, semester_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}

    for item in semesters:
        sem_id = item["semester_id"]
        ay_id = item.get("academic_year_id")
        ay_key = ay_key_map.get(ay_id, 0) if ay_id else 0

        existing = session.execute(
            select(DimSemester).where(DimSemester.semester_id == sem_id)
        ).scalar_one_or_none()

        if existing is None:
            dim = DimSemester(
                semester_id=sem_id,
                academic_year_key=ay_key,
                academic_year_id=ay_id,
                semester_code=item["semester_code"],
                semester_name=item["semester_name"],
                start_date=item["start_date"],
                end_date=item["end_date"],
                status=item["status"],
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(dim)
            session.flush()
            key_map[sem_id] = dim.semester_key
            loaded_count += 1
        else:
            existing.academic_year_key = ay_key
            existing.academic_year_id = ay_id
            existing.semester_code = item["semester_code"]
            existing.semester_name = item["semester_name"]
            existing.start_date = item["start_date"]
            existing.end_date = item["end_date"]
            existing.status = item["status"]
            existing.source_updated_at = item.get("source_updated_at")
            key_map[sem_id] = existing.semester_key

    session.flush()
    return loaded_count, key_map


def load_categories(
    session: Session,
    categories: List[Dict[str, Any]],
) -> Tuple[int, Dict[UUID, int]]:
    """
    Loads categories into cddp_analytics.dim_category idempotently.
    Preserves historical surrogate keys.
    Returns: (loaded_count, category_key_lookup)
    """
    loaded_count = 0
    key_map: Dict[UUID, int] = {}

    for item in categories:
        cat_id = item["category_id"]

        existing = session.execute(
            select(DimCategory).where(DimCategory.category_id == cat_id)
        ).scalar_one_or_none()

        if existing is None:
            dim = DimCategory(
                category_id=cat_id,
                category_code=item["category_code"],
                category_name=item["category_name"],
                description=item.get("description"),
                is_active=item["is_active"],
                source_updated_at=item.get("source_updated_at"),
            )
            session.add(dim)
            session.flush()
            key_map[cat_id] = dim.category_key
            loaded_count += 1
        else:
            existing.category_code = item["category_code"]
            existing.category_name = item["category_name"]
            existing.description = item.get("description")
            existing.is_active = item["is_active"]
            existing.source_updated_at = item.get("source_updated_at")
            key_map[cat_id] = existing.category_key

    session.flush()
    return loaded_count, key_map


def load_submissions_facts(
    session: Session,
    submissions: List[Dict[str, Any]],
) -> int:
    """
    Loads student submission facts into cddp_analytics.fact_submissions.
    Grain: One row represents one student submission.
    Idempotent: Identifies existing facts by submission_id and updates in-place.
    Returns count of loaded / updated fact rows.
    """
    loaded_count = 0

    for item in submissions:
        sub_id = item["submission_id"]

        existing_fact = session.execute(
            select(FactSubmissions).where(FactSubmissions.submission_id == sub_id)
        ).scalar_one_or_none()

        if existing_fact is None:
            fact = FactSubmissions(
                student_key=item["student_key"],
                faculty_key=item.get("faculty_key", 0),
                department_key=item["department_key"],
                academic_year_key=item["academic_year_key"],
                semester_key=item["semester_key"],
                category_key=item["category_key"],
                submitted_date_key=item.get("submitted_date_key"),
                approved_date_key=item.get("approved_date_key"),
                rejected_date_key=item.get("rejected_date_key"),
                submission_id=sub_id,
                student_id=item["student_id"],
                department_id=item["department_id"],
                academic_year_id=item["academic_year_id"],
                semester_id=item["semester_id"],
                category_id=item["category_id"],
                submission_count=item["submission_count"],
                approved_count=item["approved_count"],
                rejected_count=item["rejected_count"],
                pending_count=item["pending_count"],
                document_count=item["document_count"],
                status=item["status"],
                title=item["title"],
                submitted_at=item.get("submitted_at"),
                approved_at=item.get("approved_at"),
                rejected_at=item.get("rejected_at"),
            )
            session.add(fact)
            loaded_count += 1
        else:
            # Update existing fact row in-place (preserving surrogate key submission_fact_key)
            existing_fact.student_key = item["student_key"]
            existing_fact.faculty_key = item.get("faculty_key", 0)
            existing_fact.department_key = item["department_key"]
            existing_fact.academic_year_key = item["academic_year_key"]
            existing_fact.semester_key = item["semester_key"]
            existing_fact.category_key = item["category_key"]
            existing_fact.submitted_date_key = item.get("submitted_date_key")
            existing_fact.approved_date_key = item.get("approved_date_key")
            existing_fact.rejected_date_key = item.get("rejected_date_key")
            existing_fact.student_id = item["student_id"]
            existing_fact.department_id = item["department_id"]
            existing_fact.academic_year_id = item["academic_year_id"]
            existing_fact.semester_id = item["semester_id"]
            existing_fact.category_id = item["category_id"]
            existing_fact.submission_count = item["submission_count"]
            existing_fact.approved_count = item["approved_count"]
            existing_fact.rejected_count = item["rejected_count"]
            existing_fact.pending_count = item["pending_count"]
            existing_fact.document_count = item["document_count"]
            existing_fact.status = item["status"]
            existing_fact.title = item["title"]
            existing_fact.submitted_at = item.get("submitted_at")
            existing_fact.approved_at = item.get("approved_at")
            existing_fact.rejected_at = item.get("rejected_at")
            loaded_count += 1

    session.flush()
    return loaded_count
