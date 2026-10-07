import logging
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.analytics.database import AnalyticsSessionLocal
from app.analytics.models.base import AnalyticsBase
from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_date import DimDate
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_faculty import DimFaculty
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.core.config import settings
from app.core.database import engine as default_engine

logger = logging.getLogger(__name__)


def seed_unknown_dimension_members(db: Session) -> None:
    """
    Seeds standardized Kimball warehouse Unknown/Not Available dimension members with key 0.
    Ensures referential integrity for missing foreign keys, late-arriving dimensions,
    and optional dimensional attributes without requiring NULL surrogate keys.
    Idempotent: skips any key that already exists.
    """
    # 1. Unknown Department (department_key = 0)
    existing_dept = db.execute(
        select(DimDepartment).where(DimDepartment.department_key == 0)
    ).scalar_one_or_none()
    if existing_dept is None:
        db.add(
            DimDepartment(
                department_key=0,
                department_id=None,
                department_code="UNKNOWN",
                department_name="Unknown / Not Available Department",
                is_active=True,
                is_current=True,
            )
        )
        db.flush()

    # 2. Unknown Academic Year (academic_year_key = 0)
    existing_ay = db.execute(
        select(DimAcademicYear).where(DimAcademicYear.academic_year_key == 0)
    ).scalar_one_or_none()
    if existing_ay is None:
        db.add(
            DimAcademicYear(
                academic_year_key=0,
                academic_year_id=None,
                department_id=None,
                academic_year_name="Unknown Academic Year",
                is_current=False,
            )
        )
        db.flush()

    # 3. Unknown Semester (semester_key = 0) -> references academic_year_key = 0
    existing_sem = db.execute(
        select(DimSemester).where(DimSemester.semester_key == 0)
    ).scalar_one_or_none()
    if existing_sem is None:
        db.add(
            DimSemester(
                semester_key=0,
                semester_id=None,
                academic_year_key=0,
                academic_year_id=None,
                semester_code="UNKNOWN",
                semester_name="Unknown Semester",
            )
        )
        db.flush()

    # 4. Unknown Student (student_key = 0)
    existing_stu = db.execute(
        select(DimStudent).where(DimStudent.student_key == 0)
    ).scalar_one_or_none()
    if existing_stu is None:
        db.add(
            DimStudent(
                student_key=0,
                student_id=None,
                roll_number="UNKNOWN",
                first_name="Unknown",
                last_name="Student",
                full_name="Unknown Student",
                department_code="UNKNOWN",
                is_active=True,
                is_current=True,
            )
        )
        db.flush()

    # 5. Unknown Faculty (faculty_key = 0)
    existing_fac = db.execute(
        select(DimFaculty).where(DimFaculty.faculty_key == 0)
    ).scalar_one_or_none()
    if existing_fac is None:
        db.add(
            DimFaculty(
                faculty_key=0,
                faculty_id=None,
                employee_id="UNKNOWN",
                first_name="Unknown",
                last_name="Faculty",
                full_name="Unknown Faculty",
                designation="Unknown",
                department_code="UNKNOWN",
                is_active=True,
                is_current=True,
            )
        )
        db.flush()

    # 6. Unknown Category (category_key = 0)
    existing_cat = db.execute(
        select(DimCategory).where(DimCategory.category_key == 0)
    ).scalar_one_or_none()
    if existing_cat is None:
        db.add(
            DimCategory(
                category_key=0,
                category_id=None,
                category_code="UNKNOWN",
                category_name="Unknown Category",
                description="Unknown / Not Available Category",
                is_active=True,
            )
        )
        db.flush()

    db.commit()


def populate_dim_date(
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    start_year: int = 2020,
    end_year: int = 2035,
    batch_size: int = 1000,
) -> int:
    """
    Populates cddp_analytics.dim_date with standard calendar attributes.
    Supports configurable date ranges (defaults to 2020-01-01 through 2035-12-31).
    Also guarantees date_key = 0 (Unknown Date) exists.
    Idempotent: skips existing date keys.
    Returns the count of newly inserted date records.
    """
    # 1. Ensure date_key = 0 (Unknown / Not Available Date)
    existing_zero = db.execute(
        select(DimDate.date_key).where(DimDate.date_key == 0)
    ).scalar_one_or_none()
    if existing_zero is None:
        db.add(
            DimDate(
                date_key=0,
                full_date=None,
                day_of_month=None,
                day_of_week=None,
                day_name="Unknown",
                week_of_year=None,
                month_number=None,
                month_name="Unknown",
                quarter_number=None,
                quarter_name="Unknown",
                year_number=None,
                fiscal_year="Unknown",
                fiscal_quarter="Unknown",
                is_weekend=False,
            )
        )
        db.commit()

    # 2. Resolve date range
    cur_date = start_date or date(start_year, 1, 1)
    target_end = end_date or date(end_year, 12, 31)

    # 3. Retrieve all existing date keys to prevent duplicate collisions
    existing_keys = set(
        db.execute(select(DimDate.date_key).where(DimDate.date_key > 0)).scalars().all()
    )

    new_records = []
    inserted_count = 0

    while cur_date <= target_end:
        key = cur_date.year * 10000 + cur_date.month * 100 + cur_date.day
        if key not in existing_keys:
            # Quarter calculation
            q_num = (cur_date.month - 1) // 3 + 1
            q_name = f"Q{q_num}"

            # Fiscal year & quarter calculation (April - March standard academic/fiscal cycle)
            if cur_date.month >= 4:
                fy_label = f"FY{cur_date.year}-{str(cur_date.year + 1)[-2:]}"
                fq_num = ((cur_date.month - 4) // 3) + 1
            else:
                fy_label = f"FY{cur_date.year - 1}-{str(cur_date.year)[-2:]}"
                fq_num = ((cur_date.month + 8) // 3) + 1
            fq_label = f"FQ{fq_num}"

            rec = DimDate(
                date_key=key,
                full_date=cur_date,
                day_of_month=cur_date.day,
                day_of_week=cur_date.isoweekday(),
                day_name=cur_date.strftime("%A"),
                week_of_year=cur_date.isocalendar()[1],
                month_number=cur_date.month,
                month_name=cur_date.strftime("%B"),
                quarter_number=q_num,
                quarter_name=q_name,
                year_number=cur_date.year,
                fiscal_year=fy_label,
                fiscal_quarter=fq_label,
                is_weekend=cur_date.isoweekday() in (6, 7),
            )
            new_records.append(rec)
            existing_keys.add(key)

            if len(new_records) >= batch_size:
                db.add_all(new_records)
                db.commit()
                inserted_count += len(new_records)
                new_records = []

        cur_date += timedelta(days=1)

    if new_records:
        db.add_all(new_records)
        db.commit()
        inserted_count += len(new_records)

    return inserted_count


def init_analytics_database(
    engine: Optional[Engine] = None,
    seed_dates: bool = True,
    start_year: int = 2020,
    end_year: int = 2035,
) -> None:
    """
    Initializes the analytics schema and all dimensional star schema tables.
    1. Creates PostgreSQL schema 'cddp_analytics' if not present.
    2. Executes DDL for dimensions and fact tables.
    3. Seeds unknown dimension member rows (key = 0).
    4. Seeds the calendar date dimension range.
    Non-destructive: Does NOT alter or delete any cddp_core tables.
    """
    target_engine = engine or default_engine

    with target_engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {settings.ANALYTICS_SCHEMA};"))
        AnalyticsBase.metadata.create_all(bind=conn)

    session = AnalyticsSessionLocal(bind=target_engine)
    try:
        seed_unknown_dimension_members(session)
        if seed_dates:
            populate_dim_date(session, start_year=start_year, end_year=end_year)
    finally:
        session.close()
