import uuid
from datetime import date, datetime, timezone

from etl.transform import (
    transform_academic_years,
    transform_categories,
    transform_departments,
    transform_faculty,
    transform_semesters,
    transform_students,
    transform_submissions,
)


def test_transform_departments_normalization():
    depts = [
        {"id": uuid.uuid4(), "code": "  cse  ", "name": "  Computer Science  "},
    ]
    res = transform_departments(depts)
    assert len(res) == 1
    assert res[0]["department_code"] == "CSE"
    assert res[0]["department_name"] == "Computer Science"


def test_transform_students_full_name_and_dept_code():
    dept_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    students = [
        {
            "id": stu_id,
            "department_id": dept_id,
            "roll_number": " cs101 ",
            "first_name": "  Ada  ",
            "last_name": " Lovelace ",
            "admission_year": 2024,
        }
    ]
    dept_map = {dept_id: "CSE"}
    res = transform_students(students, dept_map)
    assert len(res) == 1
    assert res[0]["roll_number"] == "CS101"
    assert res[0]["full_name"] == "Ada Lovelace"
    assert res[0]["department_code"] == "CSE"


def test_transform_faculty_full_name_and_dept_code():
    dept_id = uuid.uuid4()
    fac_id = uuid.uuid4()
    faculty = [
        {
            "id": fac_id,
            "department_id": dept_id,
            "employee_id": " fac99 ",
            "first_name": " Grace ",
            "last_name": " Hopper ",
            "designation": " Professor ",
        }
    ]
    dept_map = {dept_id: "CSE"}
    res = transform_faculty(faculty, dept_map)
    assert len(res) == 1
    assert res[0]["employee_id"] == "FAC99"
    assert res[0]["full_name"] == "Grace Hopper"
    assert res[0]["designation"] == "Professor"
    assert res[0]["department_code"] == "CSE"


def test_transform_academic_years_status_and_is_current():
    ays = [
        {
            "id": uuid.uuid4(),
            "name": " 2027-28 ",
            "start_date": date(2027, 6, 1),
            "end_date": date(2028, 5, 31),
            "status": " active ",
        },
        {
            "id": uuid.uuid4(),
            "name": " 2026-27 ",
            "start_date": date(2026, 6, 1),
            "end_date": date(2027, 5, 31),
            "status": " archived ",
        },
    ]
    res = transform_academic_years(ays)
    assert res[0]["academic_year_name"] == "2027-28"
    assert res[0]["is_current"] is True
    assert res[1]["is_current"] is False


def test_transform_semesters_code_normalization():
    sems = [
        {
            "id": uuid.uuid4(),
            "academic_year_id": uuid.uuid4(),
            "name": " Odd Semester 2027 ",
            "code": " odd ",
            "start_date": date(2027, 7, 1),
            "end_date": date(2027, 12, 1),
            "status": " active ",
        }
    ]
    res = transform_semesters(sems)
    assert res[0]["semester_code"] == "ODD"
    assert res[0]["semester_name"] == "Odd Semester 2027"
    assert res[0]["status"] == "ACTIVE"


def test_transform_categories_code_normalization():
    cats = [
        {
            "id": uuid.uuid4(),
            "code": " research ",
            "name": " Research Publications ",
            "description": " Papers in peer reviewed journals ",
        }
    ]
    res = transform_categories(cats)
    assert res[0]["category_code"] == "RESEARCH"
    assert res[0]["category_name"] == "Research Publications"


def test_transform_submissions_measures_draft():
    sub_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    submissions = [
        {
            "id": sub_id,
            "student_id": stu_id,
            "academic_year_id": uuid.uuid4(),
            "semester_id": uuid.uuid4(),
            "category_id": uuid.uuid4(),
            "status": "DRAFT",
            "title": "Draft Hackathon",
            "submitted_at": None,
            "approved_at": None,
            "rejected_at": None,
        }
    ]
    res = transform_submissions(
        submissions,
        student_key_map={stu_id: 101},
        department_key_map={},
        academic_year_key_map={},
        semester_key_map={},
        category_key_map={},
        student_dept_map={},
        doc_counts={},
    )
    assert len(res) == 1
    assert res[0]["submission_count"] == 1
    assert res[0]["approved_count"] == 0
    assert res[0]["rejected_count"] == 0
    assert res[0]["pending_count"] == 0
    assert res[0]["document_count"] == 0


def test_transform_submissions_measures_approved():
    sub_id = uuid.uuid4()
    submissions = [
        {
            "id": sub_id,
            "student_id": uuid.uuid4(),
            "academic_year_id": uuid.uuid4(),
            "semester_id": uuid.uuid4(),
            "category_id": uuid.uuid4(),
            "status": "APPROVED",
            "title": "Patent Award",
            "submitted_at": datetime(2027, 10, 1, 10, 0, tzinfo=timezone.utc),
            "approved_at": datetime(2027, 10, 5, 12, 0, tzinfo=timezone.utc),
            "rejected_at": None,
        }
    ]
    res = transform_submissions(
        submissions,
        student_key_map={},
        department_key_map={},
        academic_year_key_map={},
        semester_key_map={},
        category_key_map={},
        student_dept_map={},
        doc_counts={sub_id: 3},
    )
    assert res[0]["submission_count"] == 1
    assert res[0]["approved_count"] == 1
    assert res[0]["rejected_count"] == 0
    assert res[0]["pending_count"] == 0
    assert res[0]["document_count"] == 3
    assert res[0]["submitted_date_key"] == 20271001
    assert res[0]["approved_date_key"] == 20271005
    assert res[0]["rejected_date_key"] is None


def test_transform_submissions_unknown_fallback():
    """Unresolvable dimension references fall back to warehouse Unknown key 0."""
    sub_id = uuid.uuid4()
    submissions = [
        {
            "id": sub_id,
            "student_id": uuid.uuid4(),
            "academic_year_id": uuid.uuid4(),
            "semester_id": uuid.uuid4(),
            "category_id": uuid.uuid4(),
            "status": "PENDING_REVIEW",
            "title": "Pending Review Paper",
        }
    ]
    # Empty lookups provided
    res = transform_submissions(
        submissions,
        student_key_map={},
        department_key_map={},
        academic_year_key_map={},
        semester_key_map={},
        category_key_map={},
        student_dept_map={},
        doc_counts={},
    )
    assert res[0]["student_key"] == 0
    assert res[0]["department_key"] == 0
    assert res[0]["academic_year_key"] == 0
    assert res[0]["semester_key"] == 0
    assert res[0]["category_key"] == 0
    assert res[0]["pending_count"] == 1
