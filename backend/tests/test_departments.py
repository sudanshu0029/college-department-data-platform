from app.models.user import UserRole


def test_admin_can_create_department(client, create_user, auth_headers):
    """
    1. ADMIN can create department -> HTTP 201.
    """
    admin = create_user(email="test_dept_admin@test.cddp.internal", role=UserRole.ADMIN.value)
    payload = {
        "name": "Test Computer Engineering",
        "code": "TEST_CE",
    }
    response = client.post(
        "/departments",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == payload["name"]
    assert data["code"] == "TEST_CE"
    assert data["is_active"] is True
    assert "id" in data


def test_hod_can_create_department(client, create_user, auth_headers):
    """
    2. HOD can create department -> HTTP 201.
    """
    hod = create_user(email="test_dept_hod@test.cddp.internal", role=UserRole.HOD.value)
    payload = {
        "name": "Test Mechanical Engineering",
        "code": "TEST_MECH",
    }
    response = client.post(
        "/departments",
        json=payload,
        headers=auth_headers(hod),
    )
    assert response.status_code == 201
    assert response.json()["code"] == "TEST_MECH"


def test_student_cannot_create_department(client, create_user, auth_headers):
    """
    3. STUDENT cannot create department -> HTTP 403.
    """
    student = create_user(email="test_dept_student@test.cddp.internal", role=UserRole.STUDENT.value)
    payload = {
        "name": "Test Civil Engineering",
        "code": "TEST_CIVIL",
    }
    response = client.post(
        "/departments",
        json=payload,
        headers=auth_headers(student),
    )
    assert response.status_code == 403
    assert "forbidden" in response.json()["detail"].lower()


def test_faculty_cannot_create_department(client, create_user, auth_headers):
    """
    4. FACULTY cannot create department -> HTTP 403.
    """
    faculty = create_user(email="test_dept_fac@test.cddp.internal", role=UserRole.FACULTY.value)
    payload = {
        "name": "Test Chemical Engineering",
        "code": "TEST_CHEM",
    }
    response = client.post(
        "/departments",
        json=payload,
        headers=auth_headers(faculty),
    )
    assert response.status_code == 403
    assert "forbidden" in response.json()["detail"].lower()


def test_duplicate_department_code_fails(client, create_user, create_department, auth_headers):
    """
    5. Duplicate department code -> HTTP 409.
    """
    admin = create_user(email="test_dup_admin@test.cddp.internal", role=UserRole.ADMIN.value)
    create_department(name="Original Dept", code="TEST_DUP")

    payload = {
        "name": "Another Dept With Same Code",
        "code": "TEST_DUP",
    }
    response = client.post(
        "/departments",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"].lower()


def test_authenticated_user_can_list_departments(
    client, create_user, create_department, auth_headers
):
    """
    6. Authenticated user can list departments.
    """
    student = create_user(email="test_list_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_department(name="List Dept 1", code="TEST_L1")
    create_department(name="List Dept 2", code="TEST_L2")

    response = client.get(
        "/departments",
        headers=auth_headers(student),
    )
    assert response.status_code == 200
    departments = response.json()
    assert isinstance(departments, list)
    codes = [d["code"] for d in departments]
    assert "TEST_L1" in codes
    assert "TEST_L2" in codes


def test_authenticated_user_can_retrieve_department(
    client, create_user, create_department, auth_headers
):
    """
    7. Authenticated user can retrieve department by ID.
    """
    student = create_user(email="test_get_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="Retrieve Dept", code="TEST_RET")

    response = client.get(
        f"/departments/{dept.id}",
        headers=auth_headers(student),
    )
    assert response.status_code == 200
    assert response.json()["id"] == str(dept.id)
    assert response.json()["code"] == "TEST_RET"


def test_unauthenticated_requests_fail(client, create_department):
    """
    8. Unauthorized / unauthenticated requests behave correctly (HTTP 401).
    """
    dept = create_department(name="Unauth Dept", code="TEST_UNAUTH")

    resp_list = client.get("/departments")
    assert resp_list.status_code == 401

    resp_get = client.get(f"/departments/{dept.id}")
    assert resp_get.status_code == 401

    resp_post = client.post("/departments", json={"name": "X", "code": "TEST_X"})
    assert resp_post.status_code == 401


def test_admin_can_patch_department(client, create_user, create_department, auth_headers):
    """
    Bonus: ADMIN/HOD can patch department name and code, preventing collisions.
    """
    admin = create_user(email="test_patch_admin@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Initial Name", code="TEST_P1")

    # 1. Successful update
    patch_resp = client.patch(
        f"/departments/{dept.id}",
        json={"name": "Updated Name", "code": "TEST_P1_NEW"},
        headers=auth_headers(admin),
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "Updated Name"
    assert patch_resp.json()["code"] == "TEST_P1_NEW"

    # 2. Collision check
    other_dept = create_department(name="Other Dept", code="TEST_P2")
    collision_resp = client.patch(
        f"/departments/{other_dept.id}",
        json={"code": "TEST_P1_NEW"},
        headers=auth_headers(admin),
    )
    assert collision_resp.status_code == 409
