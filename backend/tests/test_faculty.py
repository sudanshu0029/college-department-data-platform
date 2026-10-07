from app.models.user import UserRole


def test_admin_can_create_faculty_profile(client, create_user, create_department, auth_headers):
    """
    21. ADMIN can create faculty profile -> HTTP 201.
    """
    admin = create_user(email="test_fac_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_user = create_user(email="test_fac_target1@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Faculty Admin Dept", code="TEST_FADM")

    payload = {
        "user_id": str(fac_user.id),
        "department_id": str(dept.id),
        "employee_id": "FAC_ADM_001",
        "first_name": "Jane",
        "last_name": "Doe",
        "designation": "Assistant Professor",
    }
    response = client.post(
        "/faculty/profile",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["employee_id"] == "FAC_ADM_001"
    assert data["user_id"] == str(fac_user.id)
    assert data["department_id"] == str(dept.id)
    assert data["designation"] == "Assistant Professor"


def test_hod_can_create_faculty_profile(client, create_user, create_department, auth_headers):
    """
    22. HOD can create faculty profile -> HTTP 201.
    """
    hod = create_user(email="test_fac_hod@test.cddp.internal", role=UserRole.HOD.value)
    fac_user = create_user(email="test_fac_target2@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Faculty HOD Dept", code="TEST_FHOD")

    payload = {
        "user_id": str(fac_user.id),
        "department_id": str(dept.id),
        "employee_id": "FAC_HOD_002",
        "first_name": "Robert",
        "last_name": "Smith",
        "designation": "Associate Professor",
    }
    response = client.post(
        "/faculty/profile",
        json=payload,
        headers=auth_headers(hod),
    )
    assert response.status_code == 201
    assert response.json()["employee_id"] == "FAC_HOD_002"


def test_student_cannot_create_faculty_profile(client, create_user, create_department, auth_headers):
    """
    23. STUDENT cannot create faculty profile -> HTTP 403.
    """
    student = create_user(email="test_fac_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    fac_user = create_user(email="test_fac_target3@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Faculty Deny Dept", code="TEST_FDENY")

    payload = {
        "user_id": str(fac_user.id),
        "department_id": str(dept.id),
        "employee_id": "FAC_DENY_003",
        "first_name": "Malicious",
        "last_name": "Student",
        "designation": "Professor",
    }
    response = client.post(
        "/faculty/profile",
        json=payload,
        headers=auth_headers(student),
    )
    assert response.status_code == 403
    assert "forbidden" in response.json()["detail"].lower()


def test_faculty_can_get_me(client, create_user, create_department, auth_headers):
    """
    24. FACULTY can GET /faculty/me.
    """
    admin = create_user(email="test_fac_prov@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_user = create_user(email="test_fac_me@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Faculty Me Dept", code="TEST_FME")

    # Before creation -> 404
    resp_before = client.get("/faculty/me", headers=auth_headers(fac_user))
    assert resp_before.status_code == 404

    # Provision profile
    client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_user.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_ME_004",
            "first_name": "Alan",
            "last_name": "Turing",
            "designation": "Professor",
        },
        headers=auth_headers(admin),
    )

    # After creation -> 200
    resp_after = client.get("/faculty/me", headers=auth_headers(fac_user))
    assert resp_after.status_code == 200
    assert resp_after.json()["employee_id"] == "FAC_ME_004"
    assert resp_after.json()["user_id"] == str(fac_user.id)


def test_faculty_can_patch_me(client, create_user, create_department, auth_headers):
    """
    25. FACULTY can PATCH /faculty/me.
    """
    admin = create_user(email="test_fac_adm_p@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_user = create_user(email="test_fac_patch@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Faculty Patch Dept", code="TEST_FPAT")

    client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_user.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_PAT_005",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "designation": "Assistant Professor",
        },
        headers=auth_headers(admin),
    )

    # Update personal fields
    patch_resp = client.patch(
        "/faculty/me",
        json={
            "first_name": "Augusta Ada",
            "last_name": "King-Noel",
            "designation": "Associate Professor",
        },
        headers=auth_headers(fac_user),
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["first_name"] == "Augusta Ada"
    assert patch_resp.json()["last_name"] == "King-Noel"
    assert patch_resp.json()["designation"] == "Associate Professor"


def test_faculty_cannot_modify_department_and_employee_id(
    client, create_user, create_department, auth_headers
):
    """
    26 & 27. FACULTY cannot modify department_id or employee_id via PATCH /faculty/me.
    """
    admin = create_user(email="test_fac_adm_l@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_user = create_user(email="test_fac_lock@test.cddp.internal", role=UserRole.FACULTY.value)
    dept_1 = create_department(name="Dept 1", code="TEST_FL1")
    dept_2 = create_department(name="Dept 2", code="TEST_FL2")

    client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_user.id),
            "department_id": str(dept_1.id),
            "employee_id": "FAC_IMMUTABLE_01",
            "first_name": "Grace",
            "last_name": "Hopper",
            "designation": "Professor",
        },
        headers=auth_headers(admin),
    )

    # Attempt to tamper with department_id and employee_id
    tamper_resp = client.patch(
        "/faculty/me",
        json={
            "department_id": str(dept_2.id),
            "employee_id": "FAC_HACKED_99",
            "designation": "Distinguished Professor",
        },
        headers=auth_headers(fac_user),
    )
    assert tamper_resp.status_code == 200
    # Both department_id and employee_id MUST remain unchanged
    assert tamper_resp.json()["department_id"] == str(dept_1.id)
    assert tamper_resp.json()["department_id"] != str(dept_2.id)
    assert tamper_resp.json()["employee_id"] == "FAC_IMMUTABLE_01"


def test_duplicate_employee_id_fails(client, create_user, create_department, auth_headers):
    """
    28. Duplicate employee ID -> HTTP 409.
    """
    admin = create_user(email="test_fac_adm_d@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_1 = create_user(email="test_fac_dup1@test.cddp.internal", role=UserRole.FACULTY.value)
    fac_2 = create_user(email="test_fac_dup2@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Emp Dup Dept", code="TEST_EDUP")

    resp1 = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_1.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_SHARED_001",
            "first_name": "Donald",
            "last_name": "Knuth",
            "designation": "Professor",
        },
        headers=auth_headers(admin),
    )
    assert resp1.status_code == 201

    resp2 = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_2.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_SHARED_001",
            "first_name": "Ken",
            "last_name": "Thompson",
            "designation": "Associate Professor",
        },
        headers=auth_headers(admin),
    )
    assert resp2.status_code == 409
    assert "already registered" in resp2.json()["detail"].lower()


def test_duplicate_faculty_profile_fails(client, create_user, create_department, auth_headers):
    """
    29. Duplicate faculty profile for same user -> HTTP 409.
    """
    admin = create_user(email="test_fac_adm_u@test.cddp.internal", role=UserRole.ADMIN.value)
    fac = create_user(email="test_fac_oneprofile@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Single Fac Dept", code="TEST_SFAC")

    resp1 = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_UNIQ_001",
            "first_name": "Linus",
            "last_name": "Torvalds",
            "designation": "Fellow",
        },
        headers=auth_headers(admin),
    )
    assert resp1.status_code == 201

    # Attempt to provision a second profile for the same user
    resp2 = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_UNIQ_002",
            "first_name": "Linus",
            "last_name": "Torvalds",
            "designation": "Fellow",
        },
        headers=auth_headers(admin),
    )
    assert resp2.status_code == 409
    assert "already exists" in resp2.json()["detail"].lower()


def test_admin_and_hod_can_retrieve_faculty(client, create_user, create_department, auth_headers):
    """
    30 & 31. ADMIN and HOD can retrieve faculty by faculty_id.
    """
    admin = create_user(email="test_fac_adm_r@test.cddp.internal", role=UserRole.ADMIN.value)
    hod = create_user(email="test_fac_hod_r@test.cddp.internal", role=UserRole.HOD.value)
    fac_target = create_user(email="test_fac_target_r@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Fac Read Dept", code="TEST_FREAD")

    create_resp = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_target.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_READ_001",
            "first_name": "Tim",
            "last_name": "Berners-Lee",
            "designation": "Professor",
        },
        headers=auth_headers(admin),
    )
    faculty_id = create_resp.json()["id"]

    # 30. ADMIN lookup
    adm_resp = client.get(f"/faculty/{faculty_id}", headers=auth_headers(admin))
    assert adm_resp.status_code == 200
    assert adm_resp.json()["id"] == faculty_id

    # 31. HOD lookup
    hod_resp = client.get(f"/faculty/{faculty_id}", headers=auth_headers(hod))
    assert hod_resp.status_code == 200
    assert hod_resp.json()["id"] == faculty_id


def test_student_cannot_retrieve_faculty_by_id(client, create_user, create_department, auth_headers):
    """
    32. STUDENT cannot retrieve faculty using /faculty/{faculty_id} -> HTTP 403.
    """
    admin = create_user(email="test_fac_adm_s@test.cddp.internal", role=UserRole.ADMIN.value)
    student = create_user(email="test_fac_stu_r@test.cddp.internal", role=UserRole.STUDENT.value)
    fac_target = create_user(email="test_fac_target_s@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Fac Deny Read Dept", code="TEST_FDENY_R")

    create_resp = client.post(
        "/faculty/profile",
        json={
            "user_id": str(fac_target.id),
            "department_id": str(dept.id),
            "employee_id": "FAC_SEC_001",
            "first_name": "Margaret",
            "last_name": "Hamilton",
            "designation": "Director",
        },
        headers=auth_headers(admin),
    )
    faculty_id = create_resp.json()["id"]

    # Student attempts lookup
    stu_resp = client.get(f"/faculty/{faculty_id}", headers=auth_headers(student))
    assert stu_resp.status_code == 403
    assert "forbidden" in stu_resp.json()["detail"].lower()
