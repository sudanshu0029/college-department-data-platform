import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

# Ensure backend path is on sys.path for app imports
_backend_path = Path(__file__).resolve().parent.parent.parent / "backend"
if _backend_path.exists() and str(_backend_path) not in sys.path:
    sys.path.insert(0, str(_backend_path))

from sqlalchemy import delete, select

from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_faculty import DimFaculty
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.analytics.models.fact_submissions import FactSubmissions
from etl.database import get_target_session
from etl.load import (
    load_academic_years,
    load_categories,
    load_departments,
    load_faculty,
    load_semesters,
    load_students,
    load_submissions_facts,
)


def test_load_departments_initial_and_idempotent():
    dept_id = uuid.uuid4()
    records = [
        {
            "department_id": dept_id,
            "department_code": "TEST_CS",
            "department_name": "Test Computer Science",
            "is_active": True,
            "source_updated_at": datetime.now(timezone.utc),
        }
    ]

    with get_target_session() as session:
        # 1. Initial Load
        count, key_map = load_departments(session, records)
        session.commit()
        assert count == 1
        initial_key = key_map[dept_id]
        assert initial_key > 0

        # Verify in DB
        dim = session.get(DimDepartment, initial_key)
        assert dim.is_current is True
        assert dim.department_name == "Test Computer Science"

        # 2. Idempotent Second Load (No change)
        count2, key_map2 = load_departments(session, records)
        session.commit()
        assert count2 == 0
        assert key_map2[dept_id] == initial_key


def test_load_departments_scd2_tracked_change():
    dept_id = uuid.uuid4()
    records = [
        {
            "department_id": dept_id,
            "department_code": "TEST_SCD",
            "department_name": "Original Dept Name",
            "is_active": True,
            "source_updated_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
        }
    ]

    with get_target_session() as session:
        # Initial load
        _, key_map1 = load_departments(session, records)
        session.commit()
        old_key = key_map1[dept_id]

        # Name changed -> SCD Type 2
        updated_records = [
            {
                "department_id": dept_id,
                "department_code": "TEST_SCD",
                "department_name": "Renamed Dept Name",
                "is_active": True,
                "source_updated_at": datetime(2025, 6, 1, tzinfo=timezone.utc),
            }
        ]
        count2, key_map2 = load_departments(session, updated_records)
        session.commit()
        assert count2 == 1
        new_key = key_map2[dept_id]
        assert new_key != old_key

        # Verify old row expired
        old_row = session.get(DimDepartment, old_key)
        assert old_row.is_current is False
        assert old_row.effective_end_date is not None

        # Verify new row active
        new_row = session.get(DimDepartment, new_key)
        assert new_row.is_current is True
        assert new_row.department_name == "Renamed Dept Name"
        assert new_row.effective_end_date is None


def test_load_students_scd2_tracked_change():
    stu_id = uuid.uuid4()
    dept_id = uuid.uuid4()
    records = [
        {
            "student_id": stu_id,
            "roll_number": "STU_SCD_1",
            "first_name": "John",
            "last_name": "Doe",
            "full_name": "John Doe",
            "department_id": dept_id,
            "department_code": "CSE",
            "admission_year": 2024,
            "graduation_year": 2028,
            "is_active": True,
            "source_updated_at": datetime(2024, 8, 1, tzinfo=timezone.utc),
        }
    ]

    with get_target_session() as session:
        _, key_map1 = load_students(session, records)
        session.commit()
        old_key = key_map1[stu_id]

        # Graduation year changed -> SCD Type 2
        records[0]["graduation_year"] = 2029
        records[0]["source_updated_at"] = datetime(2025, 2, 1, tzinfo=timezone.utc)

        count2, key_map2 = load_students(session, records)
        session.commit()
        assert count2 == 1
        new_key = key_map2[stu_id]
        assert new_key != old_key

        # Verify old row
        old_row = session.get(DimStudent, old_key)
        assert old_row.is_current is False
        assert old_row.graduation_year == 2028

        # Verify new row
        new_row = session.get(DimStudent, new_key)
        assert new_row.is_current is True
        assert new_row.graduation_year == 2029


def test_load_faculty_scd2_tracked_change():
    fac_id = uuid.uuid4()
    dept_id = uuid.uuid4()
    records = [
        {
            "faculty_id": fac_id,
            "employee_id": "FAC_SCD_1",
            "first_name": "Ada",
            "last_name": "Byron",
            "full_name": "Ada Byron",
            "designation": "Assistant Professor",
            "department_id": dept_id,
            "department_code": "CSE",
            "is_active": True,
            "source_updated_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
        }
    ]

    with get_target_session() as session:
        _, key_map1 = load_faculty(session, records)
        session.commit()
        old_key = key_map1[fac_id]

        # Promotion: designation changed -> SCD Type 2
        records[0]["designation"] = "Associate Professor"
        records[0]["source_updated_at"] = datetime(2026, 1, 1, tzinfo=timezone.utc)

        count2, key_map2 = load_faculty(session, records)
        session.commit()
        assert count2 == 1
        new_key = key_map2[fac_id]
        assert new_key != old_key

        new_row = session.get(DimFaculty, new_key)
        assert new_row.designation == "Associate Professor"
        assert new_row.is_current is True


def test_load_academic_years_and_semesters_upsert():
    dept_id = uuid.uuid4()
    ay_id = uuid.uuid4()
    sem_id = uuid.uuid4()

    ay_records = [
        {
            "academic_year_id": ay_id,
            "department_id": dept_id,
            "academic_year_name": "2027-28",
            "start_date": date(2027, 6, 1),
            "end_date": date(2028, 5, 31),
            "status": "ACTIVE",
            "is_current": True,
            "source_updated_at": datetime.now(timezone.utc),
        }
    ]

    sem_records = [
        {
            "semester_id": sem_id,
            "academic_year_id": ay_id,
            "semester_code": "ODD",
            "semester_name": "Odd Semester",
            "start_date": date(2027, 7, 1),
            "end_date": date(2027, 12, 1),
            "status": "ACTIVE",
            "source_updated_at": datetime.now(timezone.utc),
        }
    ]

    with get_target_session() as session:
        ay_count, ay_keys = load_academic_years(session, ay_records)
        sem_count, sem_keys = load_semesters(session, sem_records, ay_keys)
        session.commit()

        assert ay_count == 1
        assert sem_count == 1
        sem_dim = session.get(DimSemester, sem_keys[sem_id])
        assert sem_dim.academic_year_key == ay_keys[ay_id]

        # Re-load with no change -> keys preserved
        ay_count2, ay_keys2 = load_academic_years(session, ay_records)
        sem_count2, sem_keys2 = load_semesters(session, sem_records, ay_keys2)
        session.commit()

        assert ay_count2 == 0
        assert sem_count2 == 0
        assert ay_keys2[ay_id] == ay_keys[ay_id]
        assert sem_keys2[sem_id] == sem_keys[sem_id]


def test_load_submissions_facts_idempotent_and_status_update():
    sub_id = uuid.uuid4()
    stu_id = uuid.uuid4()

    fact_records = [
        {
            "submission_id": sub_id,
            "student_key": 0,
            "faculty_key": 0,
            "department_key": 0,
            "academic_year_key": 0,
            "semester_key": 0,
            "category_key": 0,
            "submitted_date_key": 20271001,
            "approved_date_key": None,
            "rejected_date_key": None,
            "student_id": stu_id,
            "department_id": None,
            "academic_year_id": None,
            "semester_id": None,
            "category_id": None,
            "submission_count": 1,
            "approved_count": 0,
            "rejected_count": 0,
            "pending_count": 1,
            "document_count": 2,
            "status": "PENDING_REVIEW",
            "title": "Machine Learning Paper",
            "submitted_at": datetime(2027, 10, 1, 10, 0, tzinfo=timezone.utc),
            "approved_at": None,
            "rejected_at": None,
        }
    ]

    with get_target_session() as session:
        # 1. Initial insert
        c1 = load_submissions_facts(session, fact_records)
        session.commit()
        assert c1 == 1

        fact = session.execute(
            select(FactSubmissions).where(FactSubmissions.submission_id == sub_id)
        ).scalar_one()
        original_fact_key = fact.submission_fact_key
        assert fact.pending_count == 1
        assert fact.approved_count == 0
        assert fact.document_count == 2

        # 2. Run again with unchanged data -> no duplicates, same key
        c2 = load_submissions_facts(session, fact_records)
        session.commit()
        assert c2 == 1
        fact_after = session.execute(
            select(FactSubmissions).where(FactSubmissions.submission_id == sub_id)
        ).scalar_one()
        assert fact_after.submission_fact_key == original_fact_key

        # 3. Status changes to APPROVED -> updates in place
        fact_records[0]["status"] = "APPROVED"
        fact_records[0]["approved_count"] = 1
        fact_records[0]["pending_count"] = 0
        fact_records[0]["approved_date_key"] = 20271005
        fact_records[0]["approved_at"] = datetime(2027, 10, 5, 12, 0, tzinfo=timezone.utc)

        c3 = load_submissions_facts(session, fact_records)
        session.commit()
        assert c3 == 1

        updated_fact = session.execute(
            select(FactSubmissions).where(FactSubmissions.submission_id == sub_id)
        ).scalar_one()
        assert updated_fact.submission_fact_key == original_fact_key
        assert updated_fact.status == "APPROVED"
        assert updated_fact.approved_count == 1
        assert updated_fact.pending_count == 0
        assert updated_fact.approved_date_key == 20271005

        # Clean up test row so seed warehouse state remains isolated
        session.execute(delete(FactSubmissions).where(FactSubmissions.submission_id == sub_id))
        session.commit()

