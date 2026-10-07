import uuid

from app.models.user import UserRole


def test_student_can_create_own_profile(client, create_user, create_department, auth_headers):
    """
    9. STUDENT can create own profile -> HTTP 201.
    """
    student_user = create_user(email="test_stu_profile@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="Student Test Dept", code="TEST_STUDEPT")

    payload = {
        "department_id": str(dept.id),
        "roll_number": "CSE2027001",
        "first_name": "Alice",
        "last_name": "Smith",
        "admission_year": 2027,
        "graduation_year": 2031,
    }
    response = client.post(
        "/students/profile",
        json=payload,
        headers=auth_headers(student_user),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["roll_number"] == "CSE2027001"
    assert data["first_name"] == "Alice"
    assert data["last_name"] == "Smith"
    assert data["department_id"] == str(dept.id)
    assert data["user_id"] == str(student_user.id)


def test_student_cannot_create_profile_for_another_user(
    client, create_user, create_department, auth_headers
):
    """
    10. STUDENT cannot create profile for another user (IDOR prevention).
    Even if client sends a malicious user_id in the body, it is ignored/bound to authenticated user.
    """
    student_a = create_user(email="test_stu_a@test.cddp.internal", role=UserRole.STUDENT.value)
    student_b = create_user(email="test_stu_b@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="IDOR Dept", code="TEST_IDOR")

    # Student A attempts to inject Student B's user_id in payload
    payload = {
        "user_id": str(student_b.id),
        "department_id": str(dept.id),
        "roll_number": "CSE_IDOR_01",
        "first_name": "Mallory",
        "last_name": "Attacker",
        "admission_year": 2025,
    }
    response = client.post(
        "/students/profile",
        json=payload,
        headers=auth_headers(student_a),
    )
    assert response.status_code == 201
    # Profile MUST belong to Student A, ignoring any supplied user_id
    assert response.json()["user_id"] == str(student_a.id)
    assert response.json()["user_id"] != str(student_b.id)


def test_duplicate_student_profile_fails(client, create_user, create_department, auth_headers):
    """
    11. Duplicate Student profile -> HTTP 409.
    """
    student_user = create_user(email="test_dup_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="Dup Dept", code="TEST_DUP_STU")

    payload = {
        "department_id": str(dept.id),
        "roll_number": "CSE_DUP_01",
        "first_name": "Bob",
        "last_name": "Jones",
        "admission_year": 2024,
    }
    resp1 = client.post("/students/profile", json=payload, headers=auth_headers(student_user))
    assert resp1.status_code == 201

    # Attempt to create a second profile for the same user
    payload2 = {
        "department_id": str(dept.id),
        "roll_number": "CSE_DUP_02",
        "first_name": "Bob",
        "last_name": "Jones",
        "admission_year": 2024,
    }
    resp2 = client.post("/students/profile", json=payload2, headers=auth_headers(student_user))
    assert resp2.status_code == 409
    assert "already exists" in resp2.json()["detail"].lower()


def test_student_can_get_me(client, create_user, create_department, auth_headers):
    """
    12. STUDENT can GET /students/me.
    """
    student_user = create_user(email="test_get_me@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="GetMe Dept", code="TEST_GETME")

    # Before creating profile -> 404
    resp_before = client.get("/students/me", headers=auth_headers(student_user))
    assert resp_before.status_code == 404

    # Create profile
    client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_ME_01",
            "first_name": "Charlie",
            "last_name": "Brown",
            "admission_year": 2023,
        },
        headers=auth_headers(student_user),
    )

    # After creating profile -> 200
    resp_after = client.get("/students/me", headers=auth_headers(student_user))
    assert resp_after.status_code == 200
    assert resp_after.json()["roll_number"] == "CSE_ME_01"
    assert resp_after.json()["user_id"] == str(student_user.id)


def test_student_can_patch_me(client, create_user, create_department, auth_headers):
    """
    13. STUDENT can PATCH /students/me.
    """
    student_user = create_user(email="test_patch_me@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="PatchMe Dept", code="TEST_PATCHME")

    client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_ORIG",
            "first_name": "David",
            "last_name": "Miller",
            "admission_year": 2024,
        },
        headers=auth_headers(student_user),
    )

    # Update profile attributes
    patch_resp = client.patch(
        "/students/me",
        json={
            "first_name": "Dave",
            "last_name": "Miller Jr.",
            "roll_number": "CSE_MODIFIED",
            "graduation_year": 2028,
        },
        headers=auth_headers(student_user),
    )
    assert patch_resp.status_code == 200
    data = patch_resp.json()
    assert data["first_name"] == "Dave"
    assert data["last_name"] == "Miller Jr."
    assert data["roll_number"] == "CSE_MODIFIED"
    assert data["graduation_year"] == 2028


def test_student_cannot_modify_department_through_patch(
    client, create_user, create_department, auth_headers
):
    """
    14. Student cannot modify department through PATCH /students/me.
    """
    student_user = create_user(email="test_dept_lock@test.cddp.internal", role=UserRole.STUDENT.value)
    dept_a = create_department(name="Original Dept A", code="TEST_LOCK_A")
    dept_b = create_department(name="Target Dept B", code="TEST_LOCK_B")

    client.post(
        "/students/profile",
        json={
            "department_id": str(dept_a.id),
            "roll_number": "CSE_LOCK_01",
            "first_name": "Eve",
            "last_name": "Adams",
            "admission_year": 2024,
        },
        headers=auth_headers(student_user),
    )

    # Attempt to change department_id via PATCH
    patch_resp = client.patch(
        "/students/me",
        json={"department_id": str(dept_b.id)},
        headers=auth_headers(student_user),
    )
    assert patch_resp.status_code == 200
    # department_id MUST remain dept_a.id
    assert patch_resp.json()["department_id"] == str(dept_a.id)
    assert patch_resp.json()["department_id"] != str(dept_b.id)


def test_invalid_academic_years_rejected(client, create_user, create_department, auth_headers):
    """
    15. Invalid academic years (graduation_year < admission_year) -> HTTP 422.
    """
    student_user = create_user(email="test_invalid_yr@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="Chronology Dept", code="TEST_CHRON")

    # On profile creation
    bad_create = client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_BAD_YR",
            "first_name": "Frank",
            "last_name": "Castle",
            "admission_year": 2027,
            "graduation_year": 2024,  # Earlier than admission year
        },
        headers=auth_headers(student_user),
    )
    assert bad_create.status_code == 422


def test_duplicate_roll_number_in_department_fails(
    client, create_user, create_department, auth_headers
):
    """
    16. Duplicate roll number within department -> HTTP 409.
    """
    dept = create_department(name="Roll Collision Dept", code="TEST_ROLL")
    student_1 = create_user(email="test_roll_1@test.cddp.internal", role=UserRole.STUDENT.value)
    student_2 = create_user(email="test_roll_2@test.cddp.internal", role=UserRole.STUDENT.value)

    # Student 1 creates profile
    resp1 = client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_SHARED_ROLL",
            "first_name": "Grace",
            "last_name": "Hopper",
            "admission_year": 2025,
        },
        headers=auth_headers(student_1),
    )
    assert resp1.status_code == 201

    # Student 2 attempts to claim the same roll number in the same department
    resp2 = client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_SHARED_ROLL",
            "first_name": "Helen",
            "last_name": "Keller",
            "admission_year": 2025,
        },
        headers=auth_headers(student_2),
    )
    assert resp2.status_code == 409
    assert "already registered" in resp2.json()["detail"].lower()


def test_admin_hod_faculty_can_retrieve_student(
    client, create_user, create_department, auth_headers
):
    """
    17, 18, 19. ADMIN, HOD, and FACULTY can retrieve student by student_id.
    """
    dept = create_department(name="Lookup Dept", code="TEST_LOOKUP")
    student_user = create_user(email="test_lookup_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    admin_user = create_user(email="test_lookup_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    hod_user = create_user(email="test_lookup_hod@test.cddp.internal", role=UserRole.HOD.value)
    faculty_user = create_user(email="test_lookup_fac@test.cddp.internal", role=UserRole.FACULTY.value)

    create_resp = client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_LOOKUP_01",
            "first_name": "Ivy",
            "last_name": "Taylor",
            "admission_year": 2024,
        },
        headers=auth_headers(student_user),
    )
    student_id = create_resp.json()["id"]

    # 17. ADMIN lookup
    adm_resp = client.get(f"/students/{student_id}", headers=auth_headers(admin_user))
    assert adm_resp.status_code == 200
    assert adm_resp.json()["id"] == student_id

    # 18. HOD lookup
    hod_resp = client.get(f"/students/{student_id}", headers=auth_headers(hod_user))
    assert hod_resp.status_code == 200
    assert hod_resp.json()["id"] == student_id

    # 19. FACULTY lookup
    fac_resp = client.get(f"/students/{student_id}", headers=auth_headers(faculty_user))
    assert fac_resp.status_code == 200
    assert fac_resp.json()["id"] == student_id


def test_student_cannot_retrieve_another_student_by_id(
    client, create_user, create_department, auth_headers
):
    """
    20. STUDENT cannot retrieve another student using /students/{student_id} -> HTTP 403.
    """
    dept = create_department(name="Student RBAC Dept", code="TEST_STU_RBAC")
    student_1 = create_user(email="test_peer_1@test.cddp.internal", role=UserRole.STUDENT.value)
    student_2 = create_user(email="test_peer_2@test.cddp.internal", role=UserRole.STUDENT.value)

    create_resp = client.post(
        "/students/profile",
        json={
            "department_id": str(dept.id),
            "roll_number": "CSE_PEER_01",
            "first_name": "Jack",
            "last_name": "Sparrow",
            "admission_year": 2025,
        },
        headers=auth_headers(student_1),
    )
    student_1_id = create_resp.json()["id"]

    # Student 2 attempts to access Student 1's profile via direct ID lookup
    peer_resp = client.get(f"/students/{student_1_id}", headers=auth_headers(student_2))
    assert peer_resp.status_code == 403
    assert "forbidden" in peer_resp.json()["detail"].lower()
