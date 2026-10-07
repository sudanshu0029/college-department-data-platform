import uuid
from datetime import date, datetime, timezone

from etl.validate import (
    validate_academic_years,
    validate_categories,
    validate_departments,
    validate_faculty,
    validate_semesters,
    validate_students,
    validate_submissions,
)


def test_validate_departments_valid():
    depts = [
        {"id": uuid.uuid4(), "code": "CSE", "name": "Computer Science"},
        {"id": uuid.uuid4(), "code": "ECE", "name": "Electronics"},
    ]
    val, quar = validate_departments(depts)
    assert len(val) == 2
    assert len(quar) == 0


def test_validate_departments_missing_code():
    depts = [
        {"id": uuid.uuid4(), "code": "   ", "name": "No Code Dept"},
    ]
    val, quar = validate_departments(depts)
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_CODE"


def test_validate_students_valid():
    dept_id = uuid.uuid4()
    students = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "roll_number": "CS201",
            "first_name": "Alice",
            "last_name": "Smith",
            "admission_year": 2024,
            "graduation_year": 2028,
        }
    ]
    val, quar = validate_students(students, {dept_id})
    assert len(val) == 1
    assert len(quar) == 0


def test_validate_students_invalid_admission_year():
    dept_id = uuid.uuid4()
    students = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "roll_number": "CS201",
            "first_name": "Alice",
            "last_name": "Smith",
            "admission_year": 1800,  # invalid
        }
    ]
    val, quar = validate_students(students, {dept_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_ADMISSION_YEAR"


def test_validate_students_graduation_before_admission():
    dept_id = uuid.uuid4()
    students = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "roll_number": "CS201",
            "first_name": "Alice",
            "last_name": "Smith",
            "admission_year": 2025,
            "graduation_year": 2022,  # earlier than admission
        }
    ]
    val, quar = validate_students(students, {dept_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_GRADUATION_YEAR"


def test_validate_students_missing_department_fk():
    dept_id = uuid.uuid4()
    missing_dept_id = uuid.uuid4()
    students = [
        {
            "id": uuid.uuid4(),
            "department_id": missing_dept_id,
            "roll_number": "CS201",
            "first_name": "Alice",
            "last_name": "Smith",
            "admission_year": 2025,
        }
    ]
    val, quar = validate_students(students, {dept_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "FOREIGN_KEY_VIOLATION"


def test_validate_faculty_valid():
    dept_id = uuid.uuid4()
    faculty = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "employee_id": "FAC101",
            "first_name": "Dr. Alan",
            "last_name": "Turing",
            "designation": "Professor",
        }
    ]
    val, quar = validate_faculty(faculty, {dept_id})
    assert len(val) == 1
    assert len(quar) == 0


def test_validate_faculty_missing_employee_id():
    dept_id = uuid.uuid4()
    faculty = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "employee_id": "",
            "first_name": "Dr. Alan",
            "last_name": "Turing",
        }
    ]
    val, quar = validate_faculty(faculty, {dept_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_EMPLOYEE_ID"


def test_validate_academic_years_date_order():
    dept_id = uuid.uuid4()
    ay = [
        {
            "id": uuid.uuid4(),
            "department_id": dept_id,
            "name": "2027-28",
            "start_date": date(2028, 5, 1),
            "end_date": date(2027, 5, 1),  # inverted dates
        }
    ]
    val, quar = validate_academic_years(ay, {dept_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_DATE_RANGE"


def test_validate_semesters_invalid_code():
    ay_id = uuid.uuid4()
    semesters = [
        {
            "id": uuid.uuid4(),
            "academic_year_id": ay_id,
            "name": "Trimester 1",
            "code": "TRI1",  # not ODD or EVEN
            "start_date": date(2027, 7, 1),
            "end_date": date(2027, 12, 1),
        }
    ]
    val, quar = validate_semesters(semesters, {ay_id})
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INVALID_CODE"


def test_validate_categories_valid():
    cats = [
        {"id": uuid.uuid4(), "code": "RESEARCH", "name": "Research Papers"},
    ]
    val, quar = validate_categories(cats)
    assert len(val) == 1
    assert len(quar) == 0


def test_validate_submissions_valid():
    dept_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    ay_id = uuid.uuid4()
    sem_id = uuid.uuid4()
    cat_id = uuid.uuid4()

    submissions = [
        {
            "id": uuid.uuid4(),
            "student_id": stu_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "category_id": cat_id,
            "status": "APPROVED",
            "approved_at": datetime.now(timezone.utc),
            "rejected_at": None,
        }
    ]

    student_map = {stu_id: {"id": stu_id, "department_id": dept_id}}
    ay_map = {ay_id: {"id": ay_id, "department_id": dept_id}}
    sem_map = {sem_id: {"id": sem_id, "academic_year_id": ay_id}}
    cat_ids = {cat_id}

    val, quar = validate_submissions(submissions, student_map, ay_map, sem_map, cat_ids)
    assert len(val) == 1
    assert len(quar) == 0


def test_validate_submissions_semester_mismatch():
    dept_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    ay_id = uuid.uuid4()
    other_ay_id = uuid.uuid4()
    sem_id = uuid.uuid4()
    cat_id = uuid.uuid4()

    submissions = [
        {
            "id": uuid.uuid4(),
            "student_id": stu_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "category_id": cat_id,
            "status": "DRAFT",
        }
    ]

    student_map = {stu_id: {"id": stu_id, "department_id": dept_id}}
    ay_map = {ay_id: {"id": ay_id, "department_id": dept_id}}
    # Semester belongs to other_ay_id
    sem_map = {sem_id: {"id": sem_id, "academic_year_id": other_ay_id}}
    cat_ids = {cat_id}

    val, quar = validate_submissions(submissions, student_map, ay_map, sem_map, cat_ids)
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "SEMESTER_MISMATCH"


def test_validate_submissions_department_mismatch():
    dept_1 = uuid.uuid4()
    dept_2 = uuid.uuid4()
    stu_id = uuid.uuid4()
    ay_id = uuid.uuid4()
    sem_id = uuid.uuid4()
    cat_id = uuid.uuid4()

    submissions = [
        {
            "id": uuid.uuid4(),
            "student_id": stu_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "category_id": cat_id,
            "status": "DRAFT",
        }
    ]

    # Student belongs to dept_1, AY belongs to dept_2
    student_map = {stu_id: {"id": stu_id, "department_id": dept_1}}
    ay_map = {ay_id: {"id": ay_id, "department_id": dept_2}}
    sem_map = {sem_id: {"id": sem_id, "academic_year_id": ay_id}}
    cat_ids = {cat_id}

    val, quar = validate_submissions(submissions, student_map, ay_map, sem_map, cat_ids)
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "DEPARTMENT_MISMATCH"


def test_validate_submissions_approved_without_timestamp():
    dept_id = uuid.uuid4()
    stu_id = uuid.uuid4()
    ay_id = uuid.uuid4()
    sem_id = uuid.uuid4()
    cat_id = uuid.uuid4()

    submissions = [
        {
            "id": uuid.uuid4(),
            "student_id": stu_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "category_id": cat_id,
            "status": "APPROVED",
            "approved_at": None,  # missing required timestamp
        }
    ]

    student_map = {stu_id: {"id": stu_id, "department_id": dept_id}}
    ay_map = {ay_id: {"id": ay_id, "department_id": dept_id}}
    sem_map = {sem_id: {"id": sem_id, "academic_year_id": ay_id}}
    cat_ids = {cat_id}

    val, quar = validate_submissions(submissions, student_map, ay_map, sem_map, cat_ids)
    assert len(val) == 0
    assert len(quar) == 1
    assert quar[0].error_type == "INCONSISTENT_TIMESTAMPS"


def test_validate_non_blocking_continuation():
    """Verify that when 1 out of 2 records is invalid, the valid record continues."""
    depts = [
        {"id": uuid.uuid4(), "code": "VALID_CODE", "name": "Valid Department"},
        {"id": uuid.uuid4(), "code": "", "name": "Invalid Code Department"},
    ]
    val, quar = validate_departments(depts)
    assert len(val) == 1
    assert len(quar) == 1
    assert val[0]["code"] == "VALID_CODE"
