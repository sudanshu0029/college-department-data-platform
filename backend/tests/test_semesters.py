import uuid
from datetime import date

from app.models.user import UserRole


def test_list_semesters(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    23. List semesters belonging to an academic year -> HTTP 200.
    """
    admin = create_user(email="test_sem_list_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem List Dept", code="TEST_SEM_LIST")
    year = create_academic_year(department_id=dept.id, name="2027-28")
    create_semester(academic_year_id=year.id, code="ODD", name="Odd Semester")
    create_semester(
        academic_year_id=year.id,
        code="EVEN",
        name="Even Semester",
        start_date=date(2027, 12, 1),
        end_date=date(2028, 5, 31),
    )

    response = client.get(f"/academic-years/{year.id}/semesters", headers=auth_headers(admin))
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    codes = {s["code"] for s in data}
    assert codes == {"ODD", "EVEN"}


def test_create_odd_semester(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    24. Create ODD semester -> HTTP 201.
    """
    admin = create_user(email="test_sem_odd_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Odd Dept", code="TEST_SEM_ODD")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )

    payload = {
        "name": "Odd Semester",
        "code": "ODD",
        "start_date": "2027-06-01",
        "end_date": "2027-11-30",
    }
    response = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "ODD"
    assert data["name"] == "Odd Semester"
    assert data["status"] == "UPCOMING"
    assert data["academic_year_id"] == str(year.id)


def test_create_even_semester(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    25. Create EVEN semester -> HTTP 201.
    """
    admin = create_user(email="test_sem_even_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Even Dept", code="TEST_SEM_EVEN")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )

    payload = {
        "name": "Even Semester",
        "code": "EVEN",
        "start_date": "2027-12-01",
        "end_date": "2028-05-31",
    }
    response = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "EVEN"
    assert data["name"] == "Even Semester"
    assert data["status"] == "UPCOMING"


def test_duplicate_odd_semester_fails(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    26. Duplicate ODD semester in same academic year -> HTTP 409.
    """
    admin = create_user(email="test_sem_dup_odd@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Dup Odd Dept", code="TEST_SEM_DODD")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )
    create_semester(academic_year_id=year.id, code="ODD")

    payload = {
        "name": "Another Odd Semester",
        "code": "ODD",
        "start_date": "2027-06-01",
        "end_date": "2027-11-30",
    }
    response = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert response.status_code == 409


def test_duplicate_even_semester_fails(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    27. Duplicate EVEN semester in same academic year -> HTTP 409.
    """
    admin = create_user(email="test_sem_dup_even@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Dup Even Dept", code="TEST_SEM_DEVEN")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )
    create_semester(
        academic_year_id=year.id,
        code="EVEN",
        name="Even Semester",
        start_date=date(2027, 12, 1),
        end_date=date(2028, 5, 31),
    )

    payload = {
        "name": "Second Even Semester",
        "code": "EVEN",
        "start_date": "2027-12-01",
        "end_date": "2028-05-31",
    }
    response = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert response.status_code == 409


def test_semester_outside_academic_year_dates_fails(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    28. Semester outside academic-year dates -> HTTP 422.
    """
    admin = create_user(email="test_sem_out_dates@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Out Dates Dept", code="TEST_SEM_ODT")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )

    # Semester start date prior to academic year start
    payload = {
        "name": "Early Odd Semester",
        "code": "ODD",
        "start_date": "2027-05-01",
        "end_date": "2027-11-30",
    }
    res1 = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert res1.status_code == 422

    # Semester end date after academic year end
    payload2 = {
        "name": "Late Even Semester",
        "code": "EVEN",
        "start_date": "2027-12-01",
        "end_date": "2028-06-30",
    }
    res2 = client.post(
        f"/academic-years/{year.id}/semesters", json=payload2, headers=auth_headers(admin)
    )
    assert res2.status_code == 422


def test_archived_academic_year_blocks_semester_creation(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    29. Archived academic year blocks semester creation -> HTTP 423 Locked.
    """
    admin = create_user(email="test_sem_arc_block@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Arc Blk Dept", code="TEST_SEM_ABLK")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
        status="ARCHIVED",
    )

    payload = {
        "name": "Odd Semester",
        "code": "ODD",
        "start_date": "2027-06-01",
        "end_date": "2027-11-30",
    }
    response = client.post(
        f"/academic-years/{year.id}/semesters", json=payload, headers=auth_headers(admin)
    )
    assert response.status_code == 423


def test_archived_academic_year_blocks_semester_modification(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    30. Archived academic year blocks semester modification -> HTTP 423 Locked.
    """
    admin = create_user(email="test_sem_arc_mod@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Arc Mod Dept", code="TEST_SEM_AMOD")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
        status="ARCHIVED",
    )
    sem = create_semester(academic_year_id=year.id, code="ODD")

    response = client.patch(
        f"/semesters/{sem.id}",
        json={"name": "Renamed Odd Semester"},
        headers=auth_headers(admin),
    )
    assert response.status_code == 423


def test_valid_semester_lifecycle_works(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    31. Valid semester lifecycle works (UPCOMING -> ACTIVE -> CLOSED).
    """
    admin = create_user(email="test_sem_life_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem Life Dept", code="TEST_SEM_LIFE")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )
    sem = create_semester(academic_year_id=year.id, code="ODD", status="UPCOMING")

    # UPCOMING -> ACTIVE
    res1 = client.patch(
        f"/semesters/{sem.id}",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert res1.status_code == 200
    assert res1.json()["status"] == "ACTIVE"

    # ACTIVE -> CLOSED
    res2 = client.patch(
        f"/semesters/{sem.id}",
        json={"status": "CLOSED"},
        headers=auth_headers(admin),
    )
    assert res2.status_code == 200
    assert res2.json()["status"] == "CLOSED"


def test_invalid_semester_lifecycle_returns_409(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers
):
    """
    32. Invalid semester lifecycle -> HTTP 409 Conflict.
    """
    admin = create_user(email="test_sem_invlife_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Sem InvLife Dept", code="TEST_SEM_INVL")
    year = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )

    # 1. UPCOMING directly to CLOSED
    sem1 = create_semester(academic_year_id=year.id, code="ODD", status="UPCOMING")
    res1 = client.patch(
        f"/semesters/{sem1.id}",
        json={"status": "CLOSED"},
        headers=auth_headers(admin),
    )
    assert res1.status_code == 409

    # 2. CLOSED attempting to reopen to ACTIVE
    dept2 = create_department(name="Sem InvLife Dept 2", code="TEST_SEM_INVL2")
    year2 = create_academic_year(
        department_id=dept2.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )
    sem2 = create_semester(academic_year_id=year2.id, code="EVEN", status="CLOSED")
    res2 = client.patch(
        f"/semesters/{sem2.id}",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert res2.status_code == 409


def test_cross_department_semester_access_is_blocked(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_semester,
    create_faculty_profile,
    create_student_profile,
    auth_headers,
):
    """
    33. Cross-department semester access is blocked -> HTTP 404 (hides existence).
    """
    dept_a = create_department(name="Sem Iso Dept A", code="TEST_SEM_IA")
    dept_b = create_department(name="Sem Iso Dept B", code="TEST_SEM_IB")

    year_b = create_academic_year(
        department_id=dept_b.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
    )
    sem_b = create_semester(academic_year_id=year_b.id, code="ODD")

    # HOD in Dept A attempts to access Dept B's semester
    hod_a = create_user(email="test_sem_hod_a@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_a, department=dept_a, employee_id="SEM_HOD_A")

    res_hod_get = client.get(f"/semesters/{sem_b.id}", headers=auth_headers(hod_a))
    assert res_hod_get.status_code == 404

    res_hod_patch = client.patch(
        f"/semesters/{sem_b.id}",
        json={"name": "Hacked Semester"},
        headers=auth_headers(hod_a),
    )
    assert res_hod_patch.status_code == 404

    # Student in Dept A attempts to list Dept B's semesters
    stu_a = create_user(email="test_sem_stu_a@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=stu_a, department=dept_a, roll_number="SEM_STU_A")

    res_stu_list = client.get(
        f"/academic-years/{year_b.id}/semesters", headers=auth_headers(stu_a)
    )
    assert res_stu_list.status_code == 404
