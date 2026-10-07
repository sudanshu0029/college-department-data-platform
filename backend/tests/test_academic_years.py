import uuid
from datetime import date
from unittest.mock import patch

from app.models.academic_year import AcademicYear
from app.models.submission import Submission
from app.models.user import UserRole


def test_admin_can_create_academic_year(client, create_user, create_department, auth_headers):
    """
    1. ADMIN can create academic year -> HTTP 201.
    """
    admin = create_user(email="test_ay_admin@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CSE Dept", code="TEST_AY_CSE")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(admin))
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "2027-28"
    assert data["status"] == "DRAFT"
    assert data["department_id"] == str(dept.id)


def test_hod_can_create_academic_year(
    client, create_user, create_department, create_faculty_profile, auth_headers
):
    """
    2. HOD can create academic year in own department -> HTTP 201.
    """
    dept = create_department(name="AY HOD Dept", code="TEST_AY_HOD")
    hod = create_user(email="test_ay_hod@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod, department=dept, employee_id="AY_HOD_001")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(hod))
    assert response.status_code == 201
    assert response.json()["name"] == "2027-28"


def test_student_cannot_create_academic_year(
    client, create_user, create_department, create_student_profile, auth_headers
):
    """
    3. STUDENT cannot create academic year -> HTTP 403.
    """
    dept = create_department(name="AY Stu Dept", code="TEST_AY_STU")
    student = create_user(email="test_ay_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student, department=dept, roll_number="AY_STU_001")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(student))
    assert response.status_code == 403


def test_faculty_cannot_create_academic_year(
    client, create_user, create_department, create_faculty_profile, auth_headers
):
    """
    4. FACULTY cannot create academic year -> HTTP 403.
    """
    dept = create_department(name="AY Fac Dept", code="TEST_AY_FAC")
    faculty = create_user(email="test_ay_fac@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=faculty, department=dept, employee_id="AY_FAC_001")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(faculty))
    assert response.status_code == 403


def test_duplicate_academic_year_name_fails(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    5. Duplicate academic year in same department -> HTTP 409.
    """
    admin = create_user(email="test_ay_dup_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Dup Dept", code="TEST_AY_DUP")
    create_academic_year(department_id=dept.id, name="2027-28")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(admin))
    assert response.status_code == 409


def test_invalid_academic_year_date_range_fails(client, create_user, create_department, auth_headers):
    """
    6. Invalid date range (start_date >= end_date) -> HTTP 422.
    """
    admin = create_user(email="test_ay_dates_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Dates Dept", code="TEST_AY_DATES")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2028-06-01",
        "end_date": "2027-05-31",
    }
    response = client.post("/academic-years", json=payload, headers=auth_headers(admin))
    assert response.status_code == 422


def test_authenticated_users_can_list_academic_years(
    client, create_user, create_department, create_academic_year, create_student_profile, auth_headers
):
    """
    7. Authenticated users can list years -> HTTP 200.
    """
    dept = create_department(name="AY List Dept", code="TEST_AY_LIST")
    student = create_user(email="test_ay_list_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student, department=dept, roll_number="AY_LIST_001")
    create_academic_year(department_id=dept.id, name="2027-28")

    response = client.get("/academic-years", headers=auth_headers(student))
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "2027-28"


def test_department_isolation_works(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_student_profile,
    auth_headers,
):
    """
    8. Department isolation works: student sees only their department's academic years.
    """
    dept_a = create_department(name="AY Dept A", code="TEST_AY_DA")
    dept_b = create_department(name="AY Dept B", code="TEST_AY_DB")

    create_academic_year(department_id=dept_a.id, name="2027-28")
    create_academic_year(department_id=dept_b.id, name="2027-28")

    student_a = create_user(email="test_ay_stu_a@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student_a, department=dept_a, roll_number="AY_STU_A")

    response = client.get("/academic-years", headers=auth_headers(student_a))
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["department_id"] == str(dept_a.id)


def test_admin_can_see_multiple_departments(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    9. ADMIN can see academic years across multiple departments.
    """
    admin = create_user(email="test_ay_adm_multi@test.cddp.internal", role=UserRole.ADMIN.value)
    dept_a = create_department(name="AY Multi Dept A", code="TEST_AY_MDA")
    dept_b = create_department(name="AY Multi Dept B", code="TEST_AY_MDB")

    create_academic_year(department_id=dept_a.id, name="2027-28")
    create_academic_year(department_id=dept_b.id, name="2028-29")

    response = client.get("/academic-years", headers=auth_headers(admin))
    assert response.status_code == 200
    data = response.json()
    dept_ids = {item["department_id"] for item in data}
    assert str(dept_a.id) in dept_ids
    assert str(dept_b.id) in dept_ids


def test_hod_cannot_access_another_department(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_faculty_profile,
    auth_headers,
):
    """
    10. HOD cannot access another department's academic year -> HTTP 404 (isolation).
    """
    dept_a = create_department(name="HOD Own Dept", code="TEST_HOD_OA")
    dept_b = create_department(name="HOD Other Dept", code="TEST_HOD_OB")

    hod = create_user(email="test_ay_hod_iso@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod, department=dept_a, employee_id="AY_HOD_ISO")

    year_b = create_academic_year(department_id=dept_b.id, name="2027-28")

    # Single retrieve cross-department
    response = client.get(f"/academic-years/{year_b.id}", headers=auth_headers(hod))
    assert response.status_code == 404

    # Create in other department
    payload = {
        "department_id": str(dept_b.id),
        "name": "2028-29",
        "start_date": "2028-06-01",
        "end_date": "2029-05-31",
    }
    post_res = client.post("/academic-years", json=payload, headers=auth_headers(hod))
    assert post_res.status_code == 403


def test_student_cannot_access_another_department(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_student_profile,
    auth_headers,
):
    """
    11. STUDENT cannot access another department -> HTTP 404.
    """
    dept_a = create_department(name="Stu Own Dept", code="TEST_STU_OA")
    dept_b = create_department(name="Stu Other Dept", code="TEST_STU_OB")

    student = create_user(email="test_ay_stu_iso@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student, department=dept_a, roll_number="AY_STU_ISO")

    year_b = create_academic_year(department_id=dept_b.id, name="2027-28")

    response = client.get(f"/academic-years/{year_b.id}", headers=auth_headers(student))
    assert response.status_code == 404


def test_create_next_generates_correct_next_year(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    12. create-next generates correct next year (2027-28 -> 2028-29).
    """
    admin = create_user(email="test_ay_cnext1@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Dept", code="TEST_AY_CN1")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )

    response = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "2028-29"
    assert data["start_date"] == "2028-06-01"
    assert data["end_date"] == "2029-05-31"
    assert data["status"] == "DRAFT"


def test_create_next_creates_odd_semester(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    13. create-next creates ODD semester.
    """
    admin = create_user(email="test_ay_cnext_odd@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Odd Dept", code="TEST_AY_CN_ODD")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    response = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert response.status_code == 201
    data = response.json()
    odd_sems = [s for s in data["semesters"] if s["code"] == "ODD"]
    assert len(odd_sems) == 1
    assert odd_sems[0]["name"] == "Odd Semester"
    assert odd_sems[0]["status"] == "UPCOMING"


def test_create_next_creates_even_semester(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    14. create-next creates EVEN semester.
    """
    admin = create_user(email="test_ay_cnext_even@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Even Dept", code="TEST_AY_CN_EVEN")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    response = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert response.status_code == 201
    data = response.json()
    even_sems = [s for s in data["semesters"] if s["code"] == "EVEN"]
    assert len(even_sems) == 1
    assert even_sems[0]["name"] == "Even Semester"
    assert even_sems[0]["status"] == "UPCOMING"


def test_create_next_does_not_copy_old_submissions(
    client, db_session, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    15. create-next does not copy old submissions or records.
    """
    admin = create_user(email="test_ay_cnext_nosub@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Sub Dept", code="TEST_AY_CN_SUB")
    year = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=year.id, code="ODD")

    # Verify no submissions exist in database for the new academic year
    response = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert response.status_code == 201
    new_year_id = response.json()["id"]

    new_year_submissions = (
        db_session.query(Submission)
        .filter(Submission.academic_year_id == uuid.UUID(new_year_id))
        .all()
    )
    assert len(new_year_submissions) == 0


def test_duplicate_create_next_fails(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    16. duplicate create-next returns HTTP 409 Conflict.
    """
    admin = create_user(email="test_ay_cnext_dup@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Dup Dept", code="TEST_AY_CN_DUP")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    # First call succeeds
    res1 = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert res1.status_code == 201

    # Second call detects duplicate 2028-29 -> 409
    res2 = client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
    assert res2.status_code == 409


def test_create_next_is_transactional(
    client, db_session, create_user, create_department, create_academic_year, auth_headers
):
    """
    17. create-next is transactional: if semester provisioning fails, academic year is rolled back.
    """
    admin = create_user(email="test_ay_cnext_tx@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY CNext Tx Dept", code="TEST_AY_CN_TX")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    # Patch Semester initialization to raise an intentional error during creation
    with patch("app.api.academic_years.Semester", side_effect=RuntimeError("Simulated DB failure")):
        try:
            client.post(f"/academic-years/{year.id}/create-next", headers=auth_headers(admin))
        except RuntimeError:
            pass

    # Ensure 2028-29 was not partially created in DB
    uncommitted = (
        db_session.query(AcademicYear)
        .filter(AcademicYear.department_id == dept.id, AcademicYear.name == "2028-29")
        .first()
    )
    assert uncommitted is None


def test_draft_to_active_status_transition_works(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    18. DRAFT -> ACTIVE status transition works.
    """
    admin = create_user(email="test_ay_st_act@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Trans Act Dept", code="TEST_AY_TR_ACT")
    year = create_academic_year(department_id=dept.id, name="2027-28", status="DRAFT")

    response = client.patch(
        f"/academic-years/{year.id}/status",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"


def test_active_to_archived_status_transition_works(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    19. ACTIVE -> ARCHIVED status transition works.
    """
    admin = create_user(email="test_ay_st_arc@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Trans Arc Dept", code="TEST_AY_TR_ARC")
    year = create_academic_year(department_id=dept.id, name="2027-28", status="ACTIVE")

    response = client.patch(
        f"/academic-years/{year.id}/status",
        json={"status": "ARCHIVED"},
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ARCHIVED"


def test_invalid_status_transition_returns_409(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    20. Invalid status transition (DRAFT -> ARCHIVED, ACTIVE -> DRAFT) -> HTTP 409 Conflict.
    """
    admin = create_user(email="test_ay_st_inv@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Trans Inv Dept", code="TEST_AY_TR_INV")

    # DRAFT directly to ARCHIVED
    year_draft = create_academic_year(department_id=dept.id, name="2027-28", status="DRAFT")
    res1 = client.patch(
        f"/academic-years/{year_draft.id}/status",
        json={"status": "ARCHIVED"},
        headers=auth_headers(admin),
    )
    assert res1.status_code == 409

    # ACTIVE reverting to DRAFT
    dept2 = create_department(name="AY Trans Inv Dept 2", code="TEST_AY_TR_INV2")
    year_active = create_academic_year(department_id=dept2.id, name="2028-29", status="ACTIVE")
    res2 = client.patch(
        f"/academic-years/{year_active.id}/status",
        json={"status": "DRAFT"},
        headers=auth_headers(admin),
    )
    assert res2.status_code == 409


def test_archived_academic_year_cannot_be_modified(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    21. Archived academic year cannot be modified -> HTTP 423 Locked.
    """
    admin = create_user(email="test_ay_arc_lock@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AY Arc Lock Dept", code="TEST_AY_ARC_LCK")
    year_archived = create_academic_year(department_id=dept.id, name="2027-28", status="ARCHIVED")

    # Attempt PATCH config
    res_patch = client.patch(
        f"/academic-years/{year_archived.id}",
        json={"name": "2027-28 Renamed"},
        headers=auth_headers(admin),
    )
    assert res_patch.status_code == 423

    # Attempt PATCH status
    res_status = client.patch(
        f"/academic-years/{year_archived.id}/status",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert res_status.status_code == 423


def test_current_academic_year_endpoint_returns_active_year(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_student_profile,
    auth_headers,
):
    """
    22. current academic year endpoint returns ACTIVE year for department.
    """
    dept = create_department(name="AY Current Dept", code="TEST_AY_CURR")
    create_academic_year(department_id=dept.id, name="2026-27", status="ARCHIVED")
    year_active = create_academic_year(department_id=dept.id, name="2027-28", status="ACTIVE")
    create_academic_year(department_id=dept.id, name="2028-29", status="DRAFT")

    student = create_user(email="test_ay_curr_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student, department=dept, roll_number="AY_CURR_001")

    # Student retrieves current
    response = client.get("/academic-years/current", headers=auth_headers(student))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(year_active.id)
    assert data["status"] == "ACTIVE"
    assert data["name"] == "2027-28"

    # Admin retrieves current with query param
    admin = create_user(email="test_ay_curr_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    admin_res = client.get(
        f"/academic-years/current?department_id={dept.id}", headers=auth_headers(admin)
    )
    assert admin_res.status_code == 200
    assert admin_res.json()["id"] == str(year_active.id)
