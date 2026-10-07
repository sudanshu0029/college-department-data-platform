import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.analytics.database import AnalyticsSessionLocal
from app.analytics.init_db import (
    init_analytics_database,
    populate_dim_date,
    seed_unknown_dimension_members,
)
from app.analytics.models import (
    DimAcademicYear,
    DimCategory,
    DimDate,
    DimDepartment,
    DimFaculty,
    DimSemester,
    DimStudent,
    FactPlacements,
    FactResearch,
    FactSubmissions,
)
from app.core.config import settings
from app.core.database import engine


@pytest.fixture(scope="function")
def analytics_session():
    """
    Dedicated database session fixture for analytics testing.
    Ensures rollback and clean state.
    """
    session = AnalyticsSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        # Clean up any custom test rows created with surrogate key > 0
        session.execute(text("DELETE FROM cddp_analytics.fact_submissions;"))
        session.execute(text("DELETE FROM cddp_analytics.fact_research;"))
        session.execute(text("DELETE FROM cddp_analytics.fact_placements;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_student WHERE student_key > 0;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_faculty WHERE faculty_key > 0;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_semester WHERE semester_key > 0;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_academic_year WHERE academic_year_key > 0;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_category WHERE category_key > 0;"))
        session.execute(text("DELETE FROM cddp_analytics.dim_department WHERE department_key > 0;"))
        session.commit()
        session.close()


# ==============================================================================
# 1. Schema & Isolation Tests
# ==============================================================================


def test_analytics_schema_exists():
    """1. Verify cddp_analytics PostgreSQL schema exists."""
    with engine.connect() as conn:
        res = conn.execute(
            text(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name = :schema"
            ),
            {"schema": settings.ANALYTICS_SCHEMA},
        ).scalar()
        assert res == "cddp_analytics"


def test_all_dimension_tables_exist_in_analytics_schema():
    """2. Verify all dimension tables exist in cddp_analytics."""
    inspector = inspect(engine)
    analytics_tables = inspector.get_table_names(schema="cddp_analytics")
    expected_dimensions = [
        "dim_student",
        "dim_faculty",
        "dim_department",
        "dim_academic_year",
        "dim_semester",
        "dim_category",
        "dim_date",
    ]
    for dim in expected_dimensions:
        assert dim in analytics_tables, f"Missing dimension table {dim} in cddp_analytics"


def test_all_fact_tables_exist_in_analytics_schema():
    """3. Verify all fact tables exist in cddp_analytics."""
    inspector = inspect(engine)
    analytics_tables = inspector.get_table_names(schema="cddp_analytics")
    expected_facts = [
        "fact_submissions",
        "fact_research",
        "fact_placements",
    ]
    for fact in expected_facts:
        assert fact in analytics_tables, f"Missing fact table {fact} in cddp_analytics"


def test_analytics_tables_not_in_cddp_core():
    """4. Strict Schema Isolation: Verify analytics tables do NOT exist in cddp_core."""
    inspector = inspect(engine)
    core_tables = inspector.get_table_names(schema="cddp_core")
    analytics_models = [
        "dim_student",
        "dim_faculty",
        "dim_department",
        "dim_academic_year",
        "dim_semester",
        "dim_category",
        "dim_date",
        "fact_submissions",
        "fact_research",
        "fact_placements",
    ]
    for t in analytics_models:
        assert t not in core_tables, f"Analytics table {t} leaked into cddp_core!"


def test_cddp_core_tables_not_in_cddp_analytics():
    """5. Strict Schema Isolation: Verify core OLTP tables do NOT exist in cddp_analytics."""
    inspector = inspect(engine)
    analytics_tables = inspector.get_table_names(schema="cddp_analytics")
    core_tables = [
        "users",
        "students",
        "faculty",
        "departments",
        "academic_years",
        "semesters",
        "categories",
        "submissions",
        "submission_documents",
        "audit_logs",
    ]
    for ct in core_tables:
        assert ct not in analytics_tables, f"Core OLTP table {ct} leaked into cddp_analytics!"


# ==============================================================================
# 2. Dimensions & Surrogate Key Tests
# ==============================================================================


def test_dim_student_surrogate_key_and_source_uuid(analytics_session):
    """6. dim_student uses BIGINT surrogate key and retains source student_id UUID."""
    source_id = uuid.uuid4()
    student = DimStudent(
        student_id=source_id,
        roll_number="CS2027001",
        first_name="Alice",
        last_name="Smith",
        full_name="Alice Smith",
        department_code="CSE",
        admission_year=2027,
        graduation_year=2031,
        is_active=True,
        is_current=True,
    )
    analytics_session.add(student)
    analytics_session.commit()
    analytics_session.refresh(student)

    assert isinstance(student.student_key, int)
    assert student.student_key > 0
    assert student.student_id == source_id
    assert student.full_name == "Alice Smith"


def test_dim_faculty_surrogate_key_and_source_uuid(analytics_session):
    """7. dim_faculty uses BIGINT surrogate key and retains source faculty_id UUID."""
    source_id = uuid.uuid4()
    faculty = DimFaculty(
        faculty_id=source_id,
        employee_id="FAC_CSE_101",
        first_name="Dr. Robert",
        last_name="Johnson",
        full_name="Dr. Robert Johnson",
        designation="Professor & Head",
        department_code="CSE",
        is_active=True,
        is_current=True,
    )
    analytics_session.add(faculty)
    analytics_session.commit()
    analytics_session.refresh(faculty)

    assert isinstance(faculty.faculty_key, int)
    assert faculty.faculty_key > 0
    assert faculty.faculty_id == source_id
    assert faculty.designation == "Professor & Head"


def test_dim_department_surrogate_key_and_source_uuid(analytics_session):
    """8. dim_department uses BIGINT surrogate key and indexes department_code."""
    source_id = uuid.uuid4()
    dept = DimDepartment(
        department_id=source_id,
        department_code="TEST_DEPT_ANL",
        department_name="Department of Analytics Engineering",
        is_active=True,
        is_current=True,
    )
    analytics_session.add(dept)
    analytics_session.commit()
    analytics_session.refresh(dept)

    assert isinstance(dept.department_key, int)
    assert dept.department_key > 0
    assert dept.department_id == source_id


def test_dim_academic_year_surrogate_key_and_source_uuid(analytics_session):
    """9. dim_academic_year uses BIGINT surrogate key and stores annual cycle boundaries."""
    source_id = uuid.uuid4()
    ay = DimAcademicYear(
        academic_year_id=source_id,
        academic_year_name="2028-29",
        start_date=date(2028, 6, 1),
        end_date=date(2029, 5, 31),
        status="ACTIVE",
        is_current=True,
    )
    analytics_session.add(ay)
    analytics_session.commit()
    analytics_session.refresh(ay)

    assert isinstance(ay.academic_year_key, int)
    assert ay.academic_year_key > 0
    assert ay.academic_year_name == "2028-29"
    assert ay.is_current is True


def test_dim_semester_surrogate_key_and_source_uuid(analytics_session):
    """10. dim_semester uses BIGINT surrogate key and references parent academic year."""
    ay = DimAcademicYear(
        academic_year_name="2029-30",
        start_date=date(2029, 6, 1),
        end_date=date(2030, 5, 31),
    )
    analytics_session.add(ay)
    analytics_session.commit()

    source_sem_id = uuid.uuid4()
    sem = DimSemester(
        semester_id=source_sem_id,
        academic_year_key=ay.academic_year_key,
        semester_code="ODD",
        semester_name="Odd Semester 2029-30",
        start_date=date(2029, 6, 1),
        end_date=date(2029, 11, 30),
        status="UPCOMING",
    )
    analytics_session.add(sem)
    analytics_session.commit()
    analytics_session.refresh(sem)

    assert isinstance(sem.semester_key, int)
    assert sem.academic_year_key == ay.academic_year_key
    assert sem.semester_id == source_sem_id


def test_dim_category_surrogate_key_and_source_uuid(analytics_session):
    """11. dim_category uses BIGINT surrogate key."""
    source_id = uuid.uuid4()
    cat = DimCategory(
        category_id=source_id,
        category_code="HACKATHON_ACHV",
        category_name="Hackathon & Coding Competitions",
        description="National level hackathon wins",
        is_active=True,
    )
    analytics_session.add(cat)
    analytics_session.commit()
    analytics_session.refresh(cat)

    assert isinstance(cat.category_key, int)
    assert cat.category_code == "HACKATHON_ACHV"
    assert cat.category_id == source_id


def test_dim_department_code_index_exists():
    """12. Verify department_code has index in dim_department."""
    inspector = inspect(engine)
    indexes = inspector.get_indexes("dim_department", schema="cddp_analytics")
    idx_cols = [col for idx in indexes for col in idx["column_names"]]
    assert "department_code" in idx_cols


def test_dim_semester_hierarchical_rollup_to_academic_year(analytics_session):
    """13. Verify warehouse join hierarchy: Semester -> Academic Year."""
    ay = DimAcademicYear(
        academic_year_name="2031-32",
        status="ACTIVE",
    )
    analytics_session.add(ay)
    analytics_session.commit()

    sem = DimSemester(
        academic_year_key=ay.academic_year_key,
        semester_code="EVEN",
        semester_name="Even Semester 2031-32",
    )
    analytics_session.add(sem)
    analytics_session.commit()

    # Query using ORM relationship
    fetched_sem = analytics_session.get(DimSemester, sem.semester_key)
    assert fetched_sem is not None
    assert fetched_sem.academic_year.academic_year_name == "2031-32"


# ==============================================================================
# 3. SCD Type 2 Attributes Tests
# ==============================================================================


def test_dim_student_scd2_attributes(analytics_session):
    """14. dim_student has effective_start_date, effective_end_date, and is_current."""
    now = datetime.now(timezone.utc)
    student = DimStudent(
        roll_number="SCD_STU_01",
        full_name="SCD Student",
        effective_start_date=now,
        effective_end_date=None,
        is_current=True,
    )
    analytics_session.add(student)
    analytics_session.commit()

    assert student.effective_start_date is not None
    assert student.effective_end_date is None
    assert student.is_current is True


def test_dim_faculty_scd2_attributes(analytics_session):
    """15. dim_faculty has effective_start_date, effective_end_date, and is_current."""
    now = datetime.now(timezone.utc)
    faculty = DimFaculty(
        employee_id="SCD_FAC_01",
        full_name="SCD Faculty",
        designation="Assistant Professor",
        effective_start_date=now,
        effective_end_date=None,
        is_current=True,
    )
    analytics_session.add(faculty)
    analytics_session.commit()

    assert faculty.effective_start_date is not None
    assert faculty.effective_end_date is None
    assert faculty.is_current is True


def test_dim_department_scd2_attributes(analytics_session):
    """16. dim_department has effective_start_date, effective_end_date, and is_current."""
    now = datetime.now(timezone.utc)
    dept = DimDepartment(
        department_code="SCD_DEPT",
        department_name="SCD Department",
        effective_start_date=now,
        effective_end_date=None,
        is_current=True,
    )
    analytics_session.add(dept)
    analytics_session.commit()

    assert dept.effective_start_date is not None
    assert dept.effective_end_date is None
    assert dept.is_current is True


# ==============================================================================
# 4. Unknown Dimension Members (Key 0) Tests
# ==============================================================================


def test_unknown_student_member_exists(analytics_session):
    """17. Unknown Student member (student_key = 0) exists in dim_student."""
    unknown = analytics_session.get(DimStudent, 0)
    assert unknown is not None
    assert unknown.student_key == 0
    assert unknown.student_id is None
    assert "Unknown" in unknown.full_name


def test_unknown_faculty_member_exists(analytics_session):
    """18. Unknown Faculty member (faculty_key = 0) exists in dim_faculty."""
    unknown = analytics_session.get(DimFaculty, 0)
    assert unknown is not None
    assert unknown.faculty_key == 0
    assert unknown.faculty_id is None
    assert "Unknown" in unknown.full_name


def test_unknown_department_member_exists(analytics_session):
    """19. Unknown Department member (department_key = 0) exists in dim_department."""
    unknown = analytics_session.get(DimDepartment, 0)
    assert unknown is not None
    assert unknown.department_key == 0
    assert unknown.department_code == "UNKNOWN"


def test_unknown_academic_year_member_exists(analytics_session):
    """20. Unknown Academic Year member (academic_year_key = 0) exists in dim_academic_year."""
    unknown = analytics_session.get(DimAcademicYear, 0)
    assert unknown is not None
    assert unknown.academic_year_key == 0
    assert "Unknown" in unknown.academic_year_name


def test_unknown_semester_member_exists(analytics_session):
    """21. Unknown Semester member (semester_key = 0) exists in dim_semester."""
    unknown = analytics_session.get(DimSemester, 0)
    assert unknown is not None
    assert unknown.semester_key == 0
    assert unknown.semester_code == "UNKNOWN"
    assert unknown.academic_year_key == 0


def test_unknown_category_member_exists(analytics_session):
    """22. Unknown Category member (category_key = 0) exists in dim_category."""
    unknown = analytics_session.get(DimCategory, 0)
    assert unknown is not None
    assert unknown.category_key == 0
    assert unknown.category_code == "UNKNOWN"


def test_unknown_date_member_exists(analytics_session):
    """23. Unknown Date member (date_key = 0) exists in dim_date."""
    unknown = analytics_session.get(DimDate, 0)
    assert unknown is not None
    assert unknown.date_key == 0
    assert unknown.full_date is None
    assert unknown.day_name == "Unknown"
    assert unknown.is_weekend is False


def test_unknown_members_idempotency(analytics_session):
    """24. Re-running seed_unknown_dimension_members is fully idempotent."""
    # Calling seeder multiple times should not raise UniqueViolation or error
    seed_unknown_dimension_members(analytics_session)
    seed_unknown_dimension_members(analytics_session)
    unknown_dept = analytics_session.get(DimDepartment, 0)
    assert unknown_dept is not None
    assert unknown_dept.department_key == 0


# ==============================================================================
# 5. Date Dimension Tests
# ==============================================================================


def test_dim_date_integer_key_format(analytics_session):
    """25. dim_date uses YYYYMMDD integer key format."""
    d = analytics_session.execute(
        select(DimDate).where(DimDate.full_date == date(2027, 10, 1))
    ).scalar_one_or_none()
    assert d is not None
    assert d.date_key == 20271001


def test_dim_date_calendar_attributes_correctness(analytics_session):
    """26. dim_date correctly pre-calculates day, week, month, quarter, and year."""
    # 2027-10-01 is a Friday, month 10 (October), Q4, Week 39
    d = analytics_session.get(DimDate, 20271001)
    assert d is not None
    assert d.day_of_month == 1
    assert d.day_of_week == 5  # Friday is 5th day of ISO week
    assert d.day_name == "Friday"
    assert d.month_number == 10
    assert d.month_name == "October"
    assert d.quarter_number == 4
    assert d.quarter_name == "Q4"
    assert d.year_number == 2027


def test_dim_date_weekend_flag_correctness(analytics_session):
    """27. dim_date correctly flags weekends."""
    # 2027-10-01 is Friday (is_weekend = False)
    fri = analytics_session.get(DimDate, 20271001)
    assert fri.is_weekend is False

    # 2027-10-02 is Saturday (is_weekend = True)
    sat = analytics_session.get(DimDate, 20271002)
    assert sat.is_weekend is True

    # 2027-10-03 is Sunday (is_weekend = True)
    sun = analytics_session.get(DimDate, 20271003)
    assert sun.is_weekend is True


def test_dim_date_fiscal_attributes_correctness(analytics_session):
    """28. dim_date correctly computes fiscal year and quarter (April-March cycle)."""
    # October 2027 is in FY2027-28, Q3 of calendar, but FQ3 of April-March fiscal cycle
    oct_date = analytics_session.get(DimDate, 20271001)
    assert oct_date.fiscal_year == "FY2027-28"
    assert oct_date.fiscal_quarter == "FQ3"

    # January 2028 is in FY2027-28, FQ4
    jan_date = analytics_session.get(DimDate, 20280115)
    assert jan_date.fiscal_year == "FY2027-28"
    assert jan_date.fiscal_quarter == "FQ4"


def test_dim_date_duplicate_prevention(analytics_session):
    """29. Re-populating dim_date skips existing records idempotently."""
    inserted = populate_dim_date(analytics_session, start_year=2025, end_year=2025)
    assert inserted == 0  # 2025 dates were already seeded


def test_dim_date_custom_range_population(analytics_session):
    """30. populate_dim_date supports configurable date ranges."""
    # Ensure clean state for test range before and after
    analytics_session.query(DimDate).filter(DimDate.year_number == 2038).delete()
    analytics_session.commit()
    try:
        inserted = populate_dim_date(
            analytics_session,
            start_date=date(2038, 1, 1),
            end_date=date(2038, 1, 10),
        )
        assert inserted == 10

        d = analytics_session.get(DimDate, 20380101)
        assert d is not None
        assert d.year_number == 2038
    finally:
        analytics_session.query(DimDate).filter(DimDate.year_number == 2038).delete()
        analytics_session.commit()


# ==============================================================================
# 6. Fact Tables & Grain Representation Tests
# ==============================================================================


def test_fact_submissions_grain_documentation():
    """31. Verify fact_submissions explicitly documents its grain in docstring."""
    assert FactSubmissions.__doc__ is not None
    assert "GRAIN" in FactSubmissions.__doc__
    assert "One row represents one student submission" in FactSubmissions.__doc__


def test_fact_submissions_surrogate_and_source_keys(analytics_session):
    """32. fact_submissions stores surrogate dimension keys and source UUIDs."""
    sub_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    dept_id = uuid.uuid4()

    fact = FactSubmissions(
        student_key=0,
        faculty_key=0,
        department_key=0,
        academic_year_key=0,
        semester_key=0,
        category_key=0,
        submitted_date_key=20271001,
        approved_date_key=None,
        rejected_date_key=None,
        submission_id=sub_id,
        student_id=stu_id,
        department_id=dept_id,
        submission_count=1,
        pending_count=1,
        status="PENDING_REVIEW",
        title="Student Hackathon Win",
    )
    analytics_session.add(fact)
    analytics_session.commit()
    analytics_session.refresh(fact)

    assert isinstance(fact.submission_fact_key, int)
    assert fact.submission_fact_key > 0
    assert fact.submission_id == sub_id
    assert fact.student_key == 0
    assert fact.submitted_date_key == 20271001


def test_fact_submissions_measures_and_defaults(analytics_session):
    """33. fact_submissions default measures are properly initialized."""
    fact = FactSubmissions(
        student_key=0,
        department_key=0,
        academic_year_key=0,
        semester_key=0,
        category_key=0,
        status="APPROVED",
        title="Published Paper",
        submission_count=1,
        approved_count=1,
        document_count=2,
    )
    analytics_session.add(fact)
    analytics_session.commit()

    assert fact.submission_count == 1
    assert fact.approved_count == 1
    assert fact.rejected_count == 0
    assert fact.pending_count == 0
    assert fact.document_count == 2


def test_fact_submissions_foreign_key_to_dimensions(analytics_session):
    """34. fact_submissions links to dimension records via foreign keys."""
    dept = DimDepartment(department_code="CSE_FACT_T", department_name="Computer Science")
    analytics_session.add(dept)
    analytics_session.commit()

    fact = FactSubmissions(
        student_key=0,
        department_key=dept.department_key,
        academic_year_key=0,
        semester_key=0,
        category_key=0,
        status="DRAFT",
        title="Draft Achievement",
    )
    analytics_session.add(fact)
    analytics_session.commit()

    fetched = analytics_session.get(FactSubmissions, fact.submission_fact_key)
    assert fetched.department.department_code == "CSE_FACT_T"


def test_fact_submissions_role_playing_date_dimensions(analytics_session):
    """35. fact_submissions supports role-playing date keys (submitted, approved, rejected)."""
    fact = FactSubmissions(
        student_key=0,
        department_key=0,
        academic_year_key=0,
        semester_key=0,
        category_key=0,
        submitted_date_key=20271001,
        approved_date_key=20271005,
        rejected_date_key=None,
        status="APPROVED",
        title="Role Playing Date Test",
    )
    analytics_session.add(fact)
    analytics_session.commit()

    assert fact.submitted_date.day_name == "Friday"
    assert fact.approved_date.day_name == "Tuesday"


def test_fact_research_schema_and_grain_documentation():
    """36. fact_research documents grain and future-ready placeholder status."""
    assert FactResearch.__doc__ is not None
    assert "GRAIN" in FactResearch.__doc__
    assert "FUTURE-READY" in FactResearch.__doc__
    assert "ETL source is currently UNAVAILABLE" in FactResearch.__doc__


def test_fact_research_measures_and_keys(analytics_session):
    """37. fact_research stores publication counts and references dimensions."""
    research_id = uuid.uuid4()
    fact = FactResearch(
        student_key=None,
        faculty_key=0,
        department_key=0,
        academic_year_key=0,
        date_key=20271001,
        research_record_id=research_id,
        publication_count=1,
        journal_count=1,
        citation_count=5,
        status="PUBLISHED",
        title="Deep Learning in Distributed Systems",
    )
    analytics_session.add(fact)
    analytics_session.commit()
    analytics_session.refresh(fact)

    assert isinstance(fact.research_fact_key, int)
    assert fact.publication_count == 1
    assert fact.journal_count == 1
    assert fact.citation_count == 5
    assert fact.research_record_id == research_id


def test_fact_placements_schema_and_grain_documentation():
    """38. fact_placements documents grain and future-ready placeholder status."""
    assert FactPlacements.__doc__ is not None
    assert "GRAIN" in FactPlacements.__doc__
    assert "One row represents one student placement offer" in FactPlacements.__doc__


def test_fact_placements_measures_and_keys(analytics_session):
    """39. fact_placements stores placement outcome measures and attributes."""
    placement_id = uuid.uuid4()
    fact = FactPlacements(
        student_key=0,
        department_key=0,
        academic_year_key=0,
        placement_date_key=20271001,
        placement_record_id=placement_id,
        company_name="Google",
        placement_status="ACCEPTED",
        package_amount=Decimal("3200000.00"),
        package_currency="INR",
        placement_count=1,
    )
    analytics_session.add(fact)
    analytics_session.commit()
    analytics_session.refresh(fact)

    assert isinstance(fact.placement_fact_key, int)
    assert fact.company_name == "Google"
    assert fact.package_amount == Decimal("3200000.00")
    assert fact.placement_count == 1


# ==============================================================================
# 7. Dev Initialization Endpoint Test
# ==============================================================================


def test_dev_init_db_initializes_analytics_schema(client):
    """40. POST /dev/init-db initializes both core and analytics tables."""
    res = client.post("/dev/init-db")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "dim_student" in data["analytics_tables"]
    assert "fact_submissions" in data["analytics_tables"]
    assert "users" in data["tables"]
