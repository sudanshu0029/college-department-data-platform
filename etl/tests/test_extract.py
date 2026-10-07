import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from etl.config import get_etl_config
from etl.database import get_source_session
from etl.extract import (
    extract_academic_years,
    extract_categories,
    extract_departments,
    extract_faculty,
    extract_semesters,
    extract_students,
    extract_submission_document_counts,
    extract_submissions,
)


def test_extract_departments_explicit_columns():
    with get_source_session() as session:
        depts = extract_departments(session)
        assert isinstance(depts, list)
        if depts:
            dept = depts[0]
            assert "id" in dept
            assert "name" in dept
            assert "code" in dept
            assert "is_active" in dept
            assert "created_at" in dept
            assert "updated_at" in dept


def test_extract_students_explicit_columns():
    with get_source_session() as session:
        students = extract_students(session)
        assert isinstance(students, list)
        if students:
            stu = students[0]
            assert "id" in stu
            assert "department_id" in stu
            assert "roll_number" in stu
            assert "first_name" in stu
            assert "last_name" in stu
            assert "admission_year" in stu


def test_extract_faculty_explicit_columns():
    with get_source_session() as session:
        faculty = extract_faculty(session)
        assert isinstance(faculty, list)
        if faculty:
            fac = faculty[0]
            assert "id" in fac
            assert "department_id" in fac
            assert "employee_id" in fac
            assert "first_name" in fac
            assert "last_name" in fac
            assert "designation" in fac


def test_extract_academic_years_explicit_columns():
    with get_source_session() as session:
        ays = extract_academic_years(session)
        assert isinstance(ays, list)
        if ays:
            ay = ays[0]
            assert "id" in ay
            assert "department_id" in ay
            assert "name" in ay
            assert "start_date" in ay
            assert "end_date" in ay
            assert "status" in ay


def test_extract_semesters_explicit_columns():
    with get_source_session() as session:
        semesters = extract_semesters(session)
        assert isinstance(semesters, list)
        if semesters:
            sem = semesters[0]
            assert "id" in sem
            assert "academic_year_id" in sem
            assert "name" in sem
            assert "code" in sem
            assert "start_date" in sem
            assert "end_date" in sem
            assert "status" in sem


def test_extract_categories_explicit_columns():
    with get_source_session() as session:
        categories = extract_categories(session)
        assert isinstance(categories, list)
        if categories:
            cat = categories[0]
            assert "id" in cat
            assert "name" in cat
            assert "code" in cat
            assert "is_active" in cat


def test_extract_submissions_explicit_columns():
    with get_source_session() as session:
        submissions = extract_submissions(session)
        assert isinstance(submissions, list)
        if submissions:
            sub = submissions[0]
            assert "id" in sub
            assert "student_id" in sub
            assert "academic_year_id" in sub
            assert "semester_id" in sub
            assert "category_id" in sub
            assert "status" in sub
            assert "title" in sub


def test_extract_batching_limit():
    with get_source_session() as session:
        depts = extract_departments(session, batch_size=1)
        assert len(depts) <= 1


def test_extract_since_timestamp_filtering():
    with get_source_session() as session:
        # A timestamp far in the future should yield 0 extracted rows
        future_time = datetime(2099, 1, 1, tzinfo=timezone.utc)
        depts = extract_departments(session, since_timestamp=future_time)
        assert len(depts) == 0


def test_extract_submission_document_counts():
    with get_source_session() as session:
        # Calling with non-existent or empty IDs returns empty dict without error
        dummy_id = uuid.uuid4()
        counts = extract_submission_document_counts(session, [dummy_id])
        assert isinstance(counts, dict)
        assert dummy_id not in counts


def test_extract_read_only_enforcement():
    """Verify that source session strictly enforces READ ONLY mode on the database."""
    with pytest.raises(DBAPIError):
        with get_source_session() as session:
            session.execute(
                text("CREATE TABLE cddp_core.__test_should_fail (id INT);")
            )
