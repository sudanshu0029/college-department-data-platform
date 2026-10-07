import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from sqlalchemy.orm import Session

from app.models.submission import Submission, SubmissionStatus
from app.models.user import UserRole


# ==============================================================================
# 1. Creation Tests (1-10)
# ==============================================================================


def test_student_can_create_draft_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """1. Student can create a draft submission -> HTTP 201."""
    dept = create_department(name="Sub Dept 1", code="TEST_SUB_D1")
    user = create_user(email="test_sub1@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_001")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 1", code="TEST_SUB_C1")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "First Prize in Hackathon",
        "description": "National level coding hackathon win",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "First Prize in Hackathon"
    assert data["status"] == "DRAFT"
    assert data["student_id"] == str(stu.id)


def test_student_cannot_create_submission_for_another_student(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """2. Student cannot create submission for another student (student_id in body ignored)."""
    dept = create_department(name="Sub Dept 2", code="TEST_SUB_D2")
    user_a = create_user(email="test_sub_a@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_a = create_student_profile(user=user_a, department=dept, roll_number="SUB_A")

    user_b = create_user(email="test_sub_b@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_b = create_student_profile(user=user_b, department=dept, roll_number="SUB_B")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 2", code="TEST_SUB_C2")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    # Student A attempts to inject Student B's ID
    payload = {
        "student_id": str(stu_b.id),
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Spoofed Submission",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user_a))
    assert response.status_code == 201
    assert response.json()["student_id"] == str(stu_a.id)


def test_student_cannot_create_submission_for_another_department(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """3. Student cannot create submission for another department's academic year -> HTTP 422."""
    dept_own = create_department(name="Sub Dept Own", code="TEST_SUB_OWN")
    dept_other = create_department(name="Sub Dept Other", code="TEST_SUB_OTH")

    user = create_user(email="test_sub_iso_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept_own, roll_number="SUB_ISO")

    ay_other = create_academic_year(department_id=dept_other.id, name="2027-28")
    sem_other = create_semester(academic_year_id=ay_other.id, code="ODD")
    cat = create_category(name="Sub Cat 3", code="TEST_SUB_C3")
    enable_category_for_academic_year(academic_year_id=ay_other.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay_other.id),
        "semester_id": str(sem_other.id),
        "category_id": str(cat.id),
        "title": "Cross Department Attempt",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code in (403, 404, 422)


def test_missing_student_profile_is_handled_cleanly(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_semester,
    create_category,
    auth_headers,
):
    """4. Missing student profile is handled cleanly -> HTTP 400."""
    dept = create_department(name="Sub Dept NoProf", code="TEST_SUB_NOPROF")
    user_no_profile = create_user(email="test_sub_noprof@test.cddp.internal", role=UserRole.STUDENT.value)

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 4", code="TEST_SUB_C4")

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "No Profile Attempt",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user_no_profile))
    assert response.status_code == 400


def test_invalid_academic_year_returns_404(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_category,
    auth_headers,
):
    """5. Invalid academic year returns HTTP 404."""
    dept = create_department(name="Sub Dept InvAY", code="TEST_SUB_INVAY")
    user = create_user(email="test_sub_invay@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_INVAY")
    cat = create_category(name="Sub Cat 5", code="TEST_SUB_C5")

    payload = {
        "academic_year_id": str(uuid.uuid4()),
        "semester_id": str(uuid.uuid4()),
        "category_id": str(cat.id),
        "title": "Invalid AY",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 404


def test_archived_academic_year_blocks_submission_with_423(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """6. Archived academic year blocks submission with HTTP 423 Locked."""
    dept = create_department(name="Sub Dept ArcAY", code="TEST_SUB_ARCAY")
    user = create_user(email="test_sub_arcay@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_ARCAY")
    ay_archived = create_academic_year(department_id=dept.id, name="2026-27", status="ARCHIVED")
    sem = create_semester(academic_year_id=ay_archived.id, code="ODD")
    cat = create_category(name="Sub Cat 6", code="TEST_SUB_C6")
    enable_category_for_academic_year(academic_year_id=ay_archived.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay_archived.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Archived Year Attempt",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 423


def test_semester_belonging_to_another_academic_year_is_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """7. Semester belonging to another academic year is rejected -> HTTP 422."""
    dept = create_department(name="Sub Dept Mismatch", code="TEST_SUB_MIS")
    user = create_user(email="test_sub_mis@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_MIS")

    ay1 = create_academic_year(department_id=dept.id, name="2027-28")
    ay2 = create_academic_year(department_id=dept.id, name="2028-29")
    sem_of_ay2 = create_semester(academic_year_id=ay2.id, code="ODD")

    cat = create_category(name="Sub Cat 7", code="TEST_SUB_C7")
    enable_category_for_academic_year(academic_year_id=ay1.id, category_id=cat.id)

    # Submitting with AY1 and AY2's semester
    payload = {
        "academic_year_id": str(ay1.id),
        "semester_id": str(sem_of_ay2.id),
        "category_id": str(cat.id),
        "title": "Mismatch Semester",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 422


def test_category_disabled_for_academic_year_is_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """8. Category disabled for academic year is rejected -> HTTP 422."""
    dept = create_department(name="Sub Dept CatDis", code="TEST_SUB_CATDIS")
    user = create_user(email="test_sub_catdis@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_CATDIS")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 8", code="TEST_SUB_C8")
    # Explicitly disabled
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id, is_enabled=False)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Disabled Category Attempt",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 422


def test_invalid_category_is_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    auth_headers,
):
    """9. Non-existent category is rejected -> HTTP 404."""
    dept = create_department(name="Sub Dept FakeCat", code="TEST_SUB_FCAT")
    user = create_user(email="test_sub_fcat@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_FCAT")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(uuid.uuid4()),
        "title": "Fake Category Attempt",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 404


def test_invalid_title_is_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
):
    """10. Blank or whitespace-only title is rejected -> HTTP 422."""
    dept = create_department(name="Sub Dept BlankT", code="TEST_SUB_BLKT")
    user = create_user(email="test_sub_blkt@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="SUB_BLKT")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 10", code="TEST_SUB_C10")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "   ",
    }
    response = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert response.status_code == 422


# ==============================================================================
# 2. Ownership & Visibility Tests (11-18)
# ==============================================================================


def test_student_can_list_own_submissions(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """11. Student can list own submissions."""
    dept = create_department(name="Sub Dept ListOwn", code="TEST_SUB_LOWN")
    user = create_user(email="test_sub_lown@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_LOWN")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 11", code="TEST_SUB_C11")

    create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="My Submission 1",
    )

    response = client.get("/submissions/me", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "My Submission 1"


def test_student_cannot_see_another_students_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """12. Student cannot retrieve another student's submission -> HTTP 404."""
    dept = create_department(name="Sub Dept NoSee", code="TEST_SUB_NOSEE")
    user_a = create_user(email="test_sub_see_a@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_a = create_student_profile(user=user_a, department=dept, roll_number="SUB_SEE_A")

    user_b = create_user(email="test_sub_see_b@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user_b, department=dept, roll_number="SUB_SEE_B")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 12", code="TEST_SUB_C12")

    sub_a = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Student A's Secret Submission",
    )

    response = client.get(f"/submissions/{sub_a.id}", headers=auth_headers(user_b))
    assert response.status_code == 404


def test_student_cannot_patch_another_students_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """13. Student cannot patch another student's submission -> HTTP 404."""
    dept = create_department(name="Sub Dept NoPatch", code="TEST_SUB_NOPAT")
    user_a = create_user(email="test_sub_pat_a@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_a = create_student_profile(user=user_a, department=dept, roll_number="SUB_PAT_A")

    user_b = create_user(email="test_sub_pat_b@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user_b, department=dept, roll_number="SUB_PAT_B")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 13", code="TEST_SUB_C13")

    sub_a = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Student A Work",
    )

    response = client.patch(
        f"/submissions/{sub_a.id}",
        json={"title": "Hacked Title"},
        headers=auth_headers(user_b),
    )
    assert response.status_code == 404


def test_faculty_can_access_department_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """14. Faculty can access department submission by ID -> HTTP 200."""
    dept = create_department(name="Sub Dept FacAcc", code="TEST_SUB_FACC")
    stu_user = create_user(email="test_sub_fac_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_FACC_S")

    fac_user = create_user(email="test_sub_fac_u@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_FACC_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 14", code="TEST_SUB_C14")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Dept Submission",
    )

    response = client.get(f"/submissions/{sub.id}", headers=auth_headers(fac_user))
    assert response.status_code == 200
    assert response.json()["id"] == str(sub.id)


def test_faculty_cannot_access_another_department_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """15. Faculty cannot access another department submission -> HTTP 404."""
    dept_a = create_department(name="Sub Dept A", code="TEST_SUB_DA")
    dept_b = create_department(name="Sub Dept B", code="TEST_SUB_DB")

    stu_user = create_user(email="test_sub_da_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_a = create_student_profile(user=stu_user, department=dept_a, roll_number="SUB_DA_S")

    fac_user = create_user(email="test_sub_db_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept_b, employee_id="SUB_DB_F")

    ay_a = create_academic_year(department_id=dept_a.id, name="2027-28")
    sem_a = create_semester(academic_year_id=ay_a.id, code="ODD")
    cat = create_category(name="Sub Cat 15", code="TEST_SUB_C15")

    sub_a = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay_a.id,
        semester_id=sem_a.id,
        category_id=cat.id,
        title="Dept A Submission",
    )

    response = client.get(f"/submissions/{sub_a.id}", headers=auth_headers(fac_user))
    assert response.status_code == 404


def test_hod_can_access_department_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """16. HOD can access department submission -> HTTP 200."""
    dept = create_department(name="Sub Dept HODAcc", code="TEST_SUB_HACC")
    stu_user = create_user(email="test_sub_hod_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_HACC_S")

    hod_user = create_user(email="test_sub_hod_u@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user, department=dept, employee_id="SUB_HACC_H")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 16", code="TEST_SUB_C16")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="HOD Review Item",
    )

    response = client.get(f"/submissions/{sub.id}", headers=auth_headers(hod_user))
    assert response.status_code == 200
    assert response.json()["title"] == "HOD Review Item"


def test_hod_cannot_access_another_department_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """17. HOD cannot access another department submission -> HTTP 404."""
    dept_a = create_department(name="Sub Dept HOD A", code="TEST_SUB_HA")
    dept_b = create_department(name="Sub Dept HOD B", code="TEST_SUB_HB")

    stu_user = create_user(email="test_sub_ha_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu_a = create_student_profile(user=stu_user, department=dept_a, roll_number="SUB_HA_S")

    hod_b_user = create_user(email="test_sub_hb_h@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_b_user, department=dept_b, employee_id="SUB_HB_H")

    ay = create_academic_year(department_id=dept_a.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 17", code="TEST_SUB_C17")

    sub_a = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Dept A Item",
    )

    response = client.get(f"/submissions/{sub_a.id}", headers=auth_headers(hod_b_user))
    assert response.status_code == 404


def test_admin_can_access_global_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """18. Admin can access global submission -> HTTP 200."""
    dept = create_department(name="Sub Dept AdmGlb", code="TEST_SUB_AGLB")
    stu_user = create_user(email="test_sub_ag_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_AG_S")

    admin = create_user(email="test_sub_ag_adm@test.cddp.internal", role=UserRole.ADMIN.value)

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 18", code="TEST_SUB_C18")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Admin Global Item",
    )

    response = client.get(f"/submissions/{sub.id}", headers=auth_headers(admin))
    assert response.status_code == 200
    assert response.json()["title"] == "Admin Global Item"


# ==============================================================================
# 3. Editing Tests (19-23)
# ==============================================================================


def test_student_can_edit_draft_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """19. Student can edit DRAFT submission -> HTTP 200."""
    dept = create_department(name="Sub Dept EdDft", code="TEST_SUB_EDFT")
    user = create_user(email="test_sub_edft@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_EDFT")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 19", code="TEST_SUB_C19")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Draft Title",
        status="DRAFT",
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"title": "Updated Draft Title", "description": "Updated Description"},
        headers=auth_headers(user),
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Draft Title"


def test_student_can_edit_rejected_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """20. Student can edit REJECTED submission -> HTTP 200."""
    dept = create_department(name="Sub Dept EdRej", code="TEST_SUB_EREJ")
    user = create_user(email="test_sub_erej@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_EREJ")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 20", code="TEST_SUB_C20")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Rejected Work",
        status="REJECTED",
        rejection_reason="Please add more details to your abstract.",
        rejected_at=datetime.now(timezone.utc),
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"title": "Corrected Work Title"},
        headers=auth_headers(user),
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Corrected Work Title"


def test_student_cannot_edit_pending_review_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """21. Student cannot edit PENDING_REVIEW submission -> HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept EdPend", code="TEST_SUB_EPEND")
    user = create_user(email="test_sub_epend@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_EPEND")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 21", code="TEST_SUB_C21")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Pending Work",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"title": "Unauthorized Mid-Review Edit"},
        headers=auth_headers(user),
    )
    assert response.status_code == 409


def test_student_cannot_edit_approved_submission(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """22. Student cannot edit APPROVED submission -> HTTP 423 Locked."""
    dept = create_department(name="Sub Dept EdApp", code="TEST_SUB_EAPP")
    user = create_user(email="test_sub_eapp@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_EAPP")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 22", code="TEST_SUB_C22")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Approved Work",
        status="APPROVED",
        approved_at=datetime.now(timezone.utc),
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"title": "Tampered Approved Title"},
        headers=auth_headers(user),
    )
    assert response.status_code == 423


def test_academic_year_category_validation_reruns_during_edit(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    create_submission,
    auth_headers,
):
    """23. Academic year/category validation re-runs during edit."""
    dept = create_department(name="Sub Dept Rerun", code="TEST_SUB_RERUN")
    user = create_user(email="test_sub_rerun@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_RERUN")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat_enabled = create_category(name="Sub Cat Valid", code="TEST_SUB_CVAL")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat_enabled.id)

    cat_disabled = create_category(name="Sub Cat Invalid", code="TEST_SUB_CINVAL")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat_disabled.id, is_enabled=False)

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat_enabled.id,
        title="Original Valid",
        status="DRAFT",
    )

    # Edit targeting disabled category
    response = client.patch(
        f"/submissions/{sub.id}",
        json={"category_id": str(cat_disabled.id)},
        headers=auth_headers(user),
    )
    assert response.status_code == 422


# ==============================================================================
# 4. Workflow Tests (24-35)
# ==============================================================================


def test_student_can_submit_draft(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """24. Student can submit DRAFT -> HTTP 200, status PENDING_REVIEW."""
    dept = create_department(name="Sub Dept WfDft", code="TEST_SUB_WDFT")
    user = create_user(email="test_sub_wfdft@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_WDFT")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 24", code="TEST_SUB_C24")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Ready Draft",
        status="DRAFT",
    )

    response = client.post(f"/submissions/{sub.id}/submit", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PENDING_REVIEW"
    assert data["submitted_at"] is not None


def test_student_can_resubmit_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """25. Student can resubmit REJECTED -> HTTP 200, status PENDING_REVIEW."""
    dept = create_department(name="Sub Dept WfRej", code="TEST_SUB_WFREJ")
    user = create_user(email="test_sub_wfrej@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_WFREJ")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 25", code="TEST_SUB_C25")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Rejected to Resubmit",
        status="REJECTED",
        rejection_reason="Please provide a valid certificate ID number.",
        rejected_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/submit", headers=auth_headers(user))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PENDING_REVIEW"
    assert data["rejection_reason"] is None
    assert data["rejected_at"] is None


def test_student_cannot_submit_approved(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """26. Student cannot submit APPROVED -> HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept NoSubApp", code="TEST_SUB_NSAPP")
    user = create_user(email="test_sub_nsapp@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_NSAPP")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 26", code="TEST_SUB_C26")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Already Approved",
        status="APPROVED",
        approved_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/submit", headers=auth_headers(user))
    assert response.status_code == 409


def test_student_cannot_submit_pending_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """27. Student cannot submit PENDING_REVIEW -> HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept NoSubPend", code="TEST_SUB_NSPEND")
    user = create_user(email="test_sub_nspend@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="SUB_NSPEND")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 27", code="TEST_SUB_C27")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Already Pending",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/submit", headers=auth_headers(user))
    assert response.status_code == 409


def test_faculty_can_approve_pending_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """28. Faculty can approve PENDING_REVIEW -> HTTP 200, status APPROVED."""
    dept = create_department(name="Sub Dept FacApp", code="TEST_SUB_FAPP")
    stu_user = create_user(email="test_sub_fapp_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_FAPP_S")

    fac_user = create_user(email="test_sub_fapp_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_FAPP_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 28", code="TEST_SUB_C28")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Pending Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(fac_user))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "APPROVED"
    assert data["approved_at"] is not None


def test_hod_can_approve_pending_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """29. HOD can approve PENDING_REVIEW -> HTTP 200."""
    dept = create_department(name="Sub Dept HODApp", code="TEST_SUB_HAPP")
    stu_user = create_user(email="test_sub_happ_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_HAPP_S")

    hod_user = create_user(email="test_sub_happ_h@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user, department=dept, employee_id="SUB_HAPP_H")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 29", code="TEST_SUB_C29")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item to HOD Approve",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(hod_user))
    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"


def test_admin_cannot_approve(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """30. Admin cannot approve submissions -> HTTP 403 Forbidden."""
    dept = create_department(name="Sub Dept NoAdmApp", code="TEST_SUB_NAAPP")
    stu_user = create_user(email="test_sub_naapp_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NAAPP_S")

    admin = create_user(email="test_sub_naapp_adm@test.cddp.internal", role=UserRole.ADMIN.value)

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 30", code="TEST_SUB_C30")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Admin Attempt Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(admin))
    assert response.status_code == 403


def test_student_cannot_approve(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """31. Student cannot approve submissions -> HTTP 403 Forbidden."""
    dept = create_department(name="Sub Dept NoStuApp", code="TEST_SUB_NSAPP2")
    stu_user = create_user(email="test_sub_nsapp2@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NSAPP2")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 31", code="TEST_SUB_C31")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Self Approve Attempt",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(stu_user))
    assert response.status_code == 403


def test_faculty_can_reject_pending_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """32. Faculty can reject PENDING_REVIEW -> HTTP 200, status REJECTED."""
    dept = create_department(name="Sub Dept FacRej", code="TEST_SUB_FREJ")
    stu_user = create_user(email="test_sub_frej_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_FREJ_S")

    fac_user = create_user(email="test_sub_frej_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_FREJ_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 32", code="TEST_SUB_C32")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Pending Item to Reject",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    payload = {"reason": "Please attach the official certificate issued by the organizers."}
    response = client.post(f"/submissions/{sub.id}/reject", json=payload, headers=auth_headers(fac_user))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "REJECTED"
    assert data["rejection_reason"] == payload["reason"]
    assert data["rejected_at"] is not None


def test_hod_can_reject_pending_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """33. HOD can reject PENDING_REVIEW -> HTTP 200."""
    dept = create_department(name="Sub Dept HODRej", code="TEST_SUB_HREJ")
    stu_user = create_user(email="test_sub_hrej_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_HREJ_S")

    hod_user = create_user(email="test_sub_hrej_h@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user, department=dept, employee_id="SUB_HREJ_H")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 33", code="TEST_SUB_C33")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="HOD Reject Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    payload = {"reason": "The abstract does not meet the necessary technical requirements."}
    response = client.post(f"/submissions/{sub.id}/reject", json=payload, headers=auth_headers(hod_user))
    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"


def test_admin_cannot_reject(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """34. Admin cannot reject submissions -> HTTP 403 Forbidden."""
    dept = create_department(name="Sub Dept NoAdmRej", code="TEST_SUB_NAREJ")
    stu_user = create_user(email="test_sub_narej_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NAREJ_S")

    admin = create_user(email="test_sub_narej_adm@test.cddp.internal", role=UserRole.ADMIN.value)

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 34", code="TEST_SUB_C34")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item Adm Rej Attempt",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "Admin trying to reject this item."},
        headers=auth_headers(admin),
    )
    assert response.status_code == 403


def test_student_cannot_reject(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """35. Student cannot reject submissions -> HTTP 403 Forbidden."""
    dept = create_department(name="Sub Dept NoStuRej", code="TEST_SUB_NSREJ")
    stu_user = create_user(email="test_sub_nsrej@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NSREJ")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 35", code="TEST_SUB_C35")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item Stu Rej Attempt",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "Self rejection is not permitted."},
        headers=auth_headers(stu_user),
    )
    assert response.status_code == 403


# ==============================================================================
# 5. Rejection & Resubmission Tests (36-39)
# ==============================================================================


def test_rejection_reason_is_required(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """36. Rejection reason is required -> HTTP 422."""
    dept = create_department(name="Sub Dept RejReq", code="TEST_SUB_RREQ")
    stu_user = create_user(email="test_sub_rreq_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_RREQ_S")

    fac_user = create_user(email="test_sub_rreq_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_RREQ_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 36", code="TEST_SUB_C36")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item Empty Reason",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/reject", json={}, headers=auth_headers(fac_user))
    assert response.status_code == 422


def test_rejection_reason_must_contain_at_least_10_characters(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """37. Rejection reason must contain at least 10 non-whitespace characters -> HTTP 422."""
    dept = create_department(name="Sub Dept ShortR", code="TEST_SUB_SHORTR")
    stu_user = create_user(email="test_sub_sr_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_SR_S")

    fac_user = create_user(email="test_sub_sr_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_SR_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 37", code="TEST_SUB_C37")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item Short Reason",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    # 4 characters: "bad"
    response = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "bad"},
        headers=auth_headers(fac_user),
    )
    assert response.status_code == 422


def test_rejection_stores_reason_and_timestamp(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """38. Rejection stores reason and timestamp accurately."""
    dept = create_department(name="Sub Dept StoreR", code="TEST_SUB_STORER")
    stu_user = create_user(email="test_sub_st_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_ST_S")

    fac_user = create_user(email="test_sub_st_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_ST_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 38", code="TEST_SUB_C38")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Item Store Rejection",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    reason = "The certificate resolution is too low. Please re-upload."
    response = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": reason},
        headers=auth_headers(fac_user),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["rejection_reason"] == reason
    assert data["rejected_at"] is not None


def test_resubmission_clears_previous_rejection_state(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """39. Resubmission clears previous rejection state."""
    dept = create_department(name="Sub Dept ResubClr", code="TEST_SUB_RCLR")
    stu_user = create_user(email="test_sub_rclr@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_RCLR")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 39", code="TEST_SUB_C39")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Previously Rejected Item",
        status="REJECTED",
        rejection_reason="Detailed rejection note that meets length criteria.",
        rejected_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/submit", headers=auth_headers(stu_user))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PENDING_REVIEW"
    assert data["rejection_reason"] is None
    assert data["rejected_at"] is None


# ==============================================================================
# 6. Immutability Tests (40-42)
# ==============================================================================


def test_approved_submission_cannot_be_edited(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """40. Approved submission cannot be edited -> HTTP 423 Locked."""
    dept = create_department(name="Sub Dept AppImm", code="TEST_SUB_AIMM")
    stu_user = create_user(email="test_sub_aimm@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_AIMM")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 40", code="TEST_SUB_C40")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Permanent Record",
        status="APPROVED",
        approved_at=datetime.now(timezone.utc),
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"title": "Illegal Edit"},
        headers=auth_headers(stu_user),
    )
    assert response.status_code == 423


def test_approved_submission_cannot_be_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """41. Approved submission cannot be rejected -> HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept AppNoRej", code="TEST_SUB_ANREJ")
    stu_user = create_user(email="test_sub_anrej_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_ANREJ_S")

    fac_user = create_user(email="test_sub_anrej_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_ANREJ_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 41", code="TEST_SUB_C41")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Immutable Approved Record",
        status="APPROVED",
        approved_at=datetime.now(timezone.utc),
    )

    response = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "Attempting to invalidate verified submission."},
        headers=auth_headers(fac_user),
    )
    assert response.status_code == 409


def test_approved_submission_cannot_be_approved_again(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """42. Approved submission cannot be approved again -> HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept AppNoApp", code="TEST_SUB_ANAPP")
    stu_user = create_user(email="test_sub_anapp_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_ANAPP_S")

    fac_user = create_user(email="test_sub_anapp_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_ANAPP_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 42", code="TEST_SUB_C42")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Verified Claim",
        status="APPROVED",
        approved_at=datetime.now(timezone.utc),
    )

    response = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(fac_user))
    assert response.status_code == 409


# ==============================================================================
# 7. Security Tests (43-48)
# ==============================================================================


def test_unauthenticated_submission_request_returns_401(client):
    """43. Unauthenticated submission requests return HTTP 401."""
    res1 = client.get("/submissions/me")
    assert res1.status_code == 401

    res2 = client.post("/submissions", json={})
    assert res2.status_code == 401


def test_cross_department_faculty_review_blocked(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """44. Cross-department faculty review is blocked -> HTTP 404."""
    dept_a = create_department(name="Sub Dept Blk FA", code="TEST_SUB_BFA")
    dept_b = create_department(name="Sub Dept Blk FB", code="TEST_SUB_BFB")

    stu_a = create_student_profile(
        user=create_user(email="test_bfa_s@test.cddp.internal", role=UserRole.STUDENT.value),
        department=dept_a,
        roll_number="SUB_BFA_S",
    )
    fac_b = create_user(email="test_bfb_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_b, department=dept_b, employee_id="SUB_BFB_F")

    ay = create_academic_year(department_id=dept_a.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 44", code="TEST_SUB_C44")

    sub = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Dept A Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    res_app = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(fac_b))
    assert res_app.status_code == 404

    res_rej = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "Illegal cross-department review attempt."},
        headers=auth_headers(fac_b),
    )
    assert res_rej.status_code == 404


def test_cross_department_hod_review_blocked(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """45. Cross-department HOD review is blocked -> HTTP 404."""
    dept_a = create_department(name="Sub Dept Blk HA", code="TEST_SUB_BHA")
    dept_b = create_department(name="Sub Dept Blk HB", code="TEST_SUB_BHB")

    stu_a = create_student_profile(
        user=create_user(email="test_bha_s@test.cddp.internal", role=UserRole.STUDENT.value),
        department=dept_a,
        roll_number="SUB_BHA_S",
    )
    hod_b = create_user(email="test_bhb_h@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_b, department=dept_b, employee_id="SUB_BHB_H")

    ay = create_academic_year(department_id=dept_a.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 45", code="TEST_SUB_C45")

    sub = create_submission(
        student_id=stu_a.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Dept A Claim",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    res_app = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(hod_b))
    assert res_app.status_code == 404

    res_rej = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "HOD cross department review not allowed."},
        headers=auth_headers(hod_b),
    )
    assert res_rej.status_code == 404


def test_student_cannot_manipulate_status_through_patch(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """46. Student cannot manipulate status directly via PATCH."""
    dept = create_department(name="Sub Dept NoStatP", code="TEST_SUB_NSP")
    stu_user = create_user(email="test_sub_nsp@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NSP")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 46", code="TEST_SUB_C46")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Draft Self Bypass",
        status="DRAFT",
    )

    # Attempt to inject status="APPROVED" in PATCH
    response = client.patch(
        f"/submissions/{sub.id}",
        json={"status": "APPROVED", "title": "Bypass Attempt"},
        headers=auth_headers(stu_user),
    )
    assert response.status_code == 200
    # Status remains DRAFT because schema ignores status
    assert response.json()["status"] == "DRAFT"


def test_student_cannot_manipulate_approval_timestamps(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """47. Student cannot manipulate approval timestamps via PATCH."""
    dept = create_department(name="Sub Dept NoTimeP", code="TEST_SUB_NTP")
    stu_user = create_user(email="test_sub_ntp@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NTP")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 47", code="TEST_SUB_C47")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Draft Time Bypass",
        status="DRAFT",
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"approved_at": "2027-01-01T00:00:00Z"},
        headers=auth_headers(stu_user),
    )
    assert response.status_code == 200
    assert response.json()["approved_at"] is None


def test_student_cannot_manipulate_rejection_reason_through_patch(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """48. Student cannot alter or clear rejection reason directly via PATCH."""
    dept = create_department(name="Sub Dept NoRejP", code="TEST_SUB_NRP")
    stu_user = create_user(email="test_sub_nrp@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_NRP")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 48", code="TEST_SUB_C48")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Rejected Claim",
        status="REJECTED",
        rejection_reason="Original Faculty Review Comment.",
        rejected_at=datetime.now(timezone.utc),
    )

    response = client.patch(
        f"/submissions/{sub.id}",
        json={"rejection_reason": "Cleared by student."},
        headers=auth_headers(stu_user),
    )
    assert response.status_code == 200
    assert response.json()["rejection_reason"] == "Original Faculty Review Comment."


# ==============================================================================
# 8. Concurrency & Transactionality Tests (49-50)
# ==============================================================================


def test_double_approval_rejection_race_prevention(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """49. Once approved or rejected, a secondary attempt returns HTTP 409 Conflict."""
    dept = create_department(name="Sub Dept Race", code="TEST_SUB_RACE")
    stu_user = create_user(email="test_sub_race_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_RACE_S")

    fac_user_1 = create_user(email="test_sub_race_f1@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user_1, department=dept, employee_id="SUB_RACE_F1")

    fac_user_2 = create_user(email="test_sub_race_f2@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user_2, department=dept, employee_id="SUB_RACE_F2")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 49", code="TEST_SUB_C49")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Concurrent Review Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    # Reviewer 1 approves first
    res1 = client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(fac_user_1))
    assert res1.status_code == 200

    # Reviewer 2 attempts concurrent rejection
    res2 = client.post(
        f"/submissions/{sub.id}/reject",
        json={"reason": "Conflict rejection attempt on approved item."},
        headers=auth_headers(fac_user_2),
    )
    assert res2.status_code == 409


def test_failed_workflow_transaction_rolls_back_cleanly(
    client,
    db_session,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    create_submission,
    auth_headers,
):
    """50. Failed workflow transaction rolls back cleanly."""
    dept = create_department(name="Sub Dept TxRoll", code="TEST_SUB_TXR")
    stu_user = create_user(email="test_sub_txr_s@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=stu_user, department=dept, roll_number="SUB_TXR_S")

    fac_user = create_user(email="test_sub_txr_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="SUB_TXR_F")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Sub Cat 50", code="TEST_SUB_C50")

    sub = create_submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Rollback Test Item",
        status="PENDING_REVIEW",
        submitted_at=datetime.now(timezone.utc),
    )

    with patch.object(Session, "commit", side_effect=RuntimeError("Simulated DB Crash")):
        try:
            client.post(f"/submissions/{sub.id}/approve", headers=auth_headers(fac_user))
        except RuntimeError:
            pass

    # Verify status remained PENDING_REVIEW in database
    db_session.expire_all()
    reloaded_sub = db_session.query(Submission).filter(Submission.id == sub.id).first()
    assert reloaded_sub.status == "PENDING_REVIEW"
    assert reloaded_sub.approved_at is None
