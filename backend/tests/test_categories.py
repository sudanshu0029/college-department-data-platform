import uuid
from datetime import date
from unittest.mock import patch

from app.models.academic_year_category import AcademicYearCategory
from app.models.user import UserRole


# ==============================================================================
# Category CRUD Tests
# ==============================================================================


def test_admin_can_create_category(client, create_user, auth_headers):
    """
    1. Admin can create category -> HTTP 201.
    """
    admin = create_user(email="test_cat_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    payload = {
        "name": "Test Hackathon",
        "code": "TEST_HACKATHON",
        "description": "Hackathon and coding competition awards",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(admin))
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Hackathon"
    assert data["code"] == "TEST_HACKATHON"
    assert data["is_active"] is True
    assert "id" in data


def test_hod_can_create_category(client, create_user, auth_headers):
    """
    2. HOD can create category -> HTTP 201.
    """
    hod = create_user(email="test_cat_hod@test.cddp.internal", role=UserRole.HOD.value)
    payload = {
        "name": "Test Sports",
        "code": "TEST_SPORTS",
        "description": "Inter-college and university sports meets",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(hod))
    assert response.status_code == 201
    assert response.json()["code"] == "TEST_SPORTS"


def test_student_cannot_create_category(client, create_user, auth_headers):
    """
    3. Student cannot create category -> HTTP 403.
    """
    student = create_user(email="test_cat_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    payload = {
        "name": "Test Workshop",
        "code": "TEST_WORKSHOP",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(student))
    assert response.status_code == 403


def test_faculty_cannot_create_category(client, create_user, auth_headers):
    """
    4. Faculty cannot create category -> HTTP 403.
    """
    faculty = create_user(email="test_cat_fac@test.cddp.internal", role=UserRole.FACULTY.value)
    payload = {
        "name": "Test Internship",
        "code": "TEST_INTERNSHIP",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(faculty))
    assert response.status_code == 403


def test_authenticated_users_can_list_categories(
    client, create_user, create_category, auth_headers
):
    """
    5. Authenticated users can list categories.
    """
    create_category(name="Test Paper", code="TEST_PAPER")
    student = create_user(email="test_cat_list_stu@test.cddp.internal", role=UserRole.STUDENT.value)

    response = client.get("/categories", headers=auth_headers(student))
    assert response.status_code == 200
    data = response.json()
    assert any(c["code"] == "TEST_PAPER" for c in data)


def test_authenticated_users_can_retrieve_category(
    client, create_user, create_category, auth_headers
):
    """
    6. Authenticated users can retrieve category by ID.
    """
    cat = create_category(name="Test Project", code="TEST_PROJECT")
    faculty = create_user(email="test_cat_get_fac@test.cddp.internal", role=UserRole.FACULTY.value)

    response = client.get(f"/categories/{cat.id}", headers=auth_headers(faculty))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(cat.id)
    assert data["code"] == "TEST_PROJECT"


def test_admin_can_update_category(client, create_user, create_category, auth_headers):
    """
    7. Admin can update category -> HTTP 200.
    """
    admin = create_user(email="test_cat_upd_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    cat = create_category(name="Test Seminar Old", code="TEST_SEMINAR_OLD")

    payload = {
        "name": "Test Seminar Updated",
        "code": "TEST_SEMINAR_NEW",
        "description": "Updated description",
    }
    response = client.patch(f"/categories/{cat.id}", json=payload, headers=auth_headers(admin))
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Seminar Updated"
    assert data["code"] == "TEST_SEMINAR_NEW"
    assert data["description"] == "Updated description"


def test_hod_can_update_category(client, create_user, create_category, auth_headers):
    """
    8. HOD can update category -> HTTP 200.
    """
    hod = create_user(email="test_cat_upd_hod@test.cddp.internal", role=UserRole.HOD.value)
    cat = create_category(name="Test Conference", code="TEST_CONFERENCE")

    payload = {
        "description": "National and international conferences",
    }
    response = client.patch(f"/categories/{cat.id}", json=payload, headers=auth_headers(hod))
    assert response.status_code == 200
    assert response.json()["description"] == "National and international conferences"


def test_faculty_cannot_update_category(client, create_user, create_category, auth_headers):
    """
    9. Faculty cannot update category -> HTTP 403.
    """
    faculty = create_user(email="test_cat_no_fac@test.cddp.internal", role=UserRole.FACULTY.value)
    cat = create_category(name="Test Award", code="TEST_AWARD")

    response = client.patch(
        f"/categories/{cat.id}",
        json={"name": "Hacked Award"},
        headers=auth_headers(faculty),
    )
    assert response.status_code == 403


def test_student_cannot_update_category(client, create_user, create_category, auth_headers):
    """
    10. Student cannot update category -> HTTP 403.
    """
    student = create_user(email="test_cat_no_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    cat = create_category(name="Test Placement", code="TEST_PLACEMENT")

    response = client.patch(
        f"/categories/{cat.id}",
        json={"name": "Hacked Placement"},
        headers=auth_headers(student),
    )
    assert response.status_code == 403


# ==============================================================================
# Category Validation Tests
# ==============================================================================


def test_duplicate_category_name_returns_409(client, create_user, create_category, auth_headers):
    """
    11. Duplicate category name returns HTTP 409 Conflict.
    """
    admin = create_user(email="test_cat_dup_n@test.cddp.internal", role=UserRole.ADMIN.value)
    create_category(name="Duplicate Name Category", code="TEST_DUP_N1")

    payload = {
        "name": "Duplicate Name Category",
        "code": "TEST_DUP_N2",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(admin))
    assert response.status_code == 409


def test_duplicate_category_code_returns_409(client, create_user, create_category, auth_headers):
    """
    12. Duplicate category code returns HTTP 409 Conflict.
    """
    admin = create_user(email="test_cat_dup_c@test.cddp.internal", role=UserRole.ADMIN.value)
    create_category(name="Original Category", code="TEST_DUP_CODE")

    payload = {
        "name": "Different Name Category",
        "code": "TEST_DUP_CODE",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(admin))
    assert response.status_code == 409


def test_category_code_is_normalized_to_uppercase(client, create_user, auth_headers):
    """
    13. Lowercase code is automatically normalized to uppercase.
    """
    admin = create_user(email="test_cat_norm@test.cddp.internal", role=UserRole.ADMIN.value)
    payload = {
        "name": "Test Lowercase Code",
        "code": "test_lowercase_code",
    }
    response = client.post("/categories", json=payload, headers=auth_headers(admin))
    assert response.status_code == 201
    assert response.json()["code"] == "TEST_LOWERCASE_CODE"


def test_invalid_category_code_rejected(client, create_user, auth_headers):
    """
    14. Malformed codes (special characters, spaces) are rejected -> HTTP 422.
    """
    admin = create_user(email="test_cat_bad_c@test.cddp.internal", role=UserRole.ADMIN.value)

    # Spaces in code
    res1 = client.post(
        "/categories",
        json={"name": "Bad Code 1", "code": "bad code with spaces"},
        headers=auth_headers(admin),
    )
    assert res1.status_code == 422

    # Punctuation / symbols in code
    res2 = client.post(
        "/categories",
        json={"name": "Bad Code 2", "code": "BAD@CODE!!!"},
        headers=auth_headers(admin),
    )
    assert res2.status_code == 422


def test_blank_category_name_rejected(client, create_user, auth_headers):
    """
    15. Blank or whitespace-only name is rejected -> HTTP 422.
    """
    admin = create_user(email="test_cat_blank_n@test.cddp.internal", role=UserRole.ADMIN.value)
    response = client.post(
        "/categories",
        json={"name": "   ", "code": "TEST_BLANK_N"},
        headers=auth_headers(admin),
    )
    assert response.status_code == 422


def test_blank_category_code_rejected(client, create_user, auth_headers):
    """
    16. Blank or whitespace-only code is rejected -> HTTP 422.
    """
    admin = create_user(email="test_cat_blank_c@test.cddp.internal", role=UserRole.ADMIN.value)
    response = client.post(
        "/categories",
        json={"name": "Valid Name", "code": "   "},
        headers=auth_headers(admin),
    )
    assert response.status_code == 422


# ==============================================================================
# Category Activation & Soft-Deactivation Tests
# ==============================================================================


def test_category_can_be_deactivated(client, create_user, create_category, auth_headers):
    """
    17. Category can be soft-deactivated via PATCH /categories/{id}/status.
    """
    admin = create_user(email="test_cat_deact@test.cddp.internal", role=UserRole.ADMIN.value)
    cat = create_category(name="Test Deact Category", code="TEST_DEACT")

    response = client.patch(
        f"/categories/{cat.id}/status",
        json={"is_active": False},
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_category_can_be_reactivated(client, create_user, create_category, auth_headers):
    """
    18. Soft-deactivated category can be reactivated.
    """
    admin = create_user(email="test_cat_react@test.cddp.internal", role=UserRole.ADMIN.value)
    cat = create_category(name="Test React Category", code="TEST_REACT", is_active=False)

    response = client.patch(
        f"/categories/{cat.id}/status",
        json={"is_active": True},
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is True


def test_default_listing_excludes_inactive_categories(
    client, create_user, create_category, auth_headers
):
    """
    19. Default GET /categories excludes inactive categories.
    """
    cat_active = create_category(name="Active Cat", code="TEST_ACT_LIST", is_active=True)
    cat_inactive = create_category(name="Inactive Cat", code="TEST_INACT_LIST", is_active=False)

    user = create_user(email="test_cat_filter@test.cddp.internal", role=UserRole.STUDENT.value)
    response = client.get("/categories", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()

    codes = [c["code"] for c in data]
    assert "TEST_ACT_LIST" in codes
    assert "TEST_INACT_LIST" not in codes


def test_active_only_false_includes_inactive_categories(
    client, create_user, create_category, auth_headers
):
    """
    20. GET /categories?active_only=false includes inactive categories for historical views.
    """
    create_category(name="Inactive Hist Cat", code="TEST_INACT_HIST", is_active=False)

    user = create_user(email="test_cat_all@test.cddp.internal", role=UserRole.FACULTY.value)
    response = client.get("/categories?active_only=false", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()
    assert any(c["code"] == "TEST_INACT_HIST" for c in data)


def test_inactive_category_remains_retrievable_by_id(
    client, create_user, create_category, auth_headers
):
    """
    21. Inactive category remains retrievable by ID for historical referencing.
    """
    cat = create_category(name="Inactive Retrievable", code="TEST_INACT_GET", is_active=False)

    user = create_user(email="test_cat_inact_get@test.cddp.internal", role=UserRole.STUDENT.value)
    response = client.get(f"/categories/{cat.id}", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(cat.id)
    assert data["is_active"] is False


# ==============================================================================
# Security & Error Handling Tests
# ==============================================================================


def test_unauthenticated_request_returns_401(client):
    """
    22. Unauthenticated request to categories returns HTTP 401 Unauthorized.
    """
    res1 = client.get("/categories")
    assert res1.status_code == 401

    res2 = client.post("/categories", json={"name": "No Auth", "code": "NO_AUTH"})
    assert res2.status_code == 401


def test_cross_role_modification_attempts_are_blocked(
    client, create_user, create_category, auth_headers
):
    """
    23. Non-privileged roles (STUDENT, FACULTY) cannot modify categories or status.
    """
    cat = create_category(name="Test Role Security", code="TEST_ROLE_SEC")
    student = create_user(email="test_role_sec_stu@test.cddp.internal", role=UserRole.STUDENT.value)

    res_patch = client.patch(
        f"/categories/{cat.id}",
        json={"name": "Student Exploit"},
        headers=auth_headers(student),
    )
    assert res_patch.status_code == 403

    res_status = client.patch(
        f"/categories/{cat.id}/status",
        json={"is_active": False},
        headers=auth_headers(student),
    )
    assert res_status.status_code == 403


def test_raw_database_errors_are_not_exposed(client, create_user, auth_headers):
    """
    24. Raw database errors are not leaked; clean HTTP errors are returned.
    """
    admin = create_user(email="test_cat_err_clean@test.cddp.internal", role=UserRole.ADMIN.value)

    # Missing category returns clean 404
    non_existent_id = uuid.uuid4()
    response = client.get(f"/categories/{non_existent_id}", headers=auth_headers(admin))
    assert response.status_code == 404
    assert "detail" in response.json()
    assert "sqlalchemy" not in response.text.lower()
    assert "postgres" not in response.text.lower()


# ==============================================================================
# AcademicYearCategory Association Tests
# ==============================================================================


def test_admin_and_hod_can_configure_categories_for_academic_year(
    client, create_user, create_department, create_academic_year, create_category, auth_headers
):
    """
    25. Admin/HOD can configure categories for an academic year -> HTTP 200.
    """
    admin = create_user(email="test_aycat_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat Dept", code="TEST_AYCAT_D")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    cat1 = create_category(name="AYCat Sports", code="TEST_AYC_SPORTS")
    cat2 = create_category(name="AYCat Hackathon", code="TEST_AYC_HACK")

    payload = {
        "categories": [
            {"category_id": str(cat1.id), "is_enabled": True},
            {"category_id": str(cat2.id), "is_enabled": False},
        ]
    }
    response = client.put(
        f"/academic-years/{year.id}/categories",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    enabled_map = {item["category_id"]: item["is_enabled"] for item in data}
    assert enabled_map[str(cat1.id)] is True
    assert enabled_map[str(cat2.id)] is False


def test_student_and_faculty_can_view_configuration(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_category,
    create_student_profile,
    auth_headers,
):
    """
    26. Student/faculty can view academic year configuration, seeing only enabled categories.
    """
    admin = create_user(email="test_aycat_cfg_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat View Dept", code="TEST_AYCAT_VD")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    cat_enabled = create_category(name="AYCat Enabled", code="TEST_AYC_EN")
    cat_disabled = create_category(name="AYCat Disabled", code="TEST_AYC_DIS")

    # Configure via Admin
    client.put(
        f"/academic-years/{year.id}/categories",
        json={
            "categories": [
                {"category_id": str(cat_enabled.id), "is_enabled": True},
                {"category_id": str(cat_disabled.id), "is_enabled": False},
            ]
        },
        headers=auth_headers(admin),
    )

    # Student views categories
    student = create_user(email="test_aycat_view_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=student, department=dept, roll_number="AYC_STU_001")

    res_stu = client.get(f"/academic-years/{year.id}/categories", headers=auth_headers(student))
    assert res_stu.status_code == 200
    stu_cats = res_stu.json()
    # Student only sees enabled categories
    assert len(stu_cats) == 1
    assert stu_cats[0]["category_id"] == str(cat_enabled.id)
    assert stu_cats[0]["is_enabled"] is True


def test_cross_department_configuration_access_is_blocked(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_category,
    create_faculty_profile,
    auth_headers,
):
    """
    27. Cross-department configuration access is blocked -> HTTP 404 (hides resource).
    """
    dept_a = create_department(name="AYCat Dept A", code="TEST_AYC_DA")
    dept_b = create_department(name="AYCat Dept B", code="TEST_AYC_DB")
    year_b = create_academic_year(department_id=dept_b.id, name="2027-28")
    cat = create_category(name="AYCat Iso", code="TEST_AYC_ISO")

    # HOD in Dept A attempts to configure Dept B's academic year
    hod_a = create_user(email="test_aycat_hod_a@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_a, department=dept_a, employee_id="AYC_HOD_A")

    response = client.put(
        f"/academic-years/{year_b.id}/categories",
        json={"categories": [{"category_id": str(cat.id), "is_enabled": True}]},
        headers=auth_headers(hod_a),
    )
    assert response.status_code == 404


def test_archived_academic_year_category_configuration_cannot_be_modified(
    client, create_user, create_department, create_academic_year, create_category, auth_headers
):
    """
    28. Archived academic year cannot be modified -> HTTP 423 Locked.
    """
    admin = create_user(email="test_aycat_arc_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat Arc Dept", code="TEST_AYC_ARC")
    year = create_academic_year(department_id=dept.id, name="2027-28", status="ARCHIVED")
    cat = create_category(name="AYCat Arc", code="TEST_AYC_ARC_CAT")

    response = client.put(
        f"/academic-years/{year.id}/categories",
        json={"categories": [{"category_id": str(cat.id), "is_enabled": True}]},
        headers=auth_headers(admin),
    )
    assert response.status_code == 423


def test_duplicate_category_ids_in_configuration_are_rejected(
    client, create_user, create_department, create_academic_year, create_category, auth_headers
):
    """
    29. Duplicate category IDs in configuration request are rejected.
    """
    admin = create_user(email="test_aycat_dup_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat Dup Dept", code="TEST_AYC_DUP")
    year = create_academic_year(department_id=dept.id, name="2027-28")
    cat = create_category(name="AYCat Dup Cat", code="TEST_AYC_D_CAT")

    payload = {
        "categories": [
            {"category_id": str(cat.id), "is_enabled": True},
            {"category_id": str(cat.id), "is_enabled": False},
        ]
    }
    response = client.put(
        f"/academic-years/{year.id}/categories",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code in (400, 422)


def test_unknown_category_ids_in_configuration_are_rejected(
    client, create_user, create_department, create_academic_year, auth_headers
):
    """
    30. Unknown category IDs in configuration request return HTTP 404.
    """
    admin = create_user(email="test_aycat_unk_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat Unk Dept", code="TEST_AYC_UNK")
    year = create_academic_year(department_id=dept.id, name="2027-28")

    fake_cat_id = str(uuid.uuid4())
    payload = {
        "categories": [
            {"category_id": fake_cat_id, "is_enabled": True},
        ]
    }
    response = client.put(
        f"/academic-years/{year.id}/categories",
        json=payload,
        headers=auth_headers(admin),
    )
    assert response.status_code == 404


def test_configuration_operation_is_transactional(
    client,
    db_session,
    create_user,
    create_department,
    create_academic_year,
    create_category,
    auth_headers,
):
    """
    31. Configuration operation is transactional: rollbacks on any unhandled error.
    """
    admin = create_user(email="test_aycat_tx_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="AYCat Tx Dept", code="TEST_AYC_TX")
    year = create_academic_year(department_id=dept.id, name="2027-28")
    cat = create_category(name="AYCat Tx Cat", code="TEST_AYC_TX_CAT")

    from sqlalchemy.orm import Session

    with patch.object(
        Session,
        "commit",
        side_effect=RuntimeError("Simulated DB error"),
    ):
        try:
            client.put(
                f"/academic-years/{year.id}/categories",
                json={"categories": [{"category_id": str(cat.id), "is_enabled": True}]},
                headers=auth_headers(admin),
            )
        except RuntimeError:
            pass

    # Ensure nothing was committed
    uncommitted = (
        db_session.query(AcademicYearCategory)
        .filter(AcademicYearCategory.academic_year_id == year.id)
        .first()
    )
    assert uncommitted is None
