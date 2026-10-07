import uuid
from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.analytics.database import AnalyticsSessionLocal
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.fact_submissions import FactSubmissions
from app.analytics.services import (
    get_academic_year_summary,
    get_category_participation,
    get_department_comparison,
    get_semester_comparison,
    get_student_participation,
    get_submission_summary,
    get_submission_trends,
    get_submissions_by_category,
    get_submissions_by_department,
    get_submissions_by_semester,
    get_submissions_by_status,
)
from app.core.security import create_access_token
from app.models.user import User


@pytest.fixture(scope="module")
def seeded_users(client: TestClient):
    """
    Fetches development-seeded users from cddp_core.users for authenticated analytics testing.
    """
    from app.core.database import SessionLocal

    db = SessionLocal()
    try:
        admin = db.query(User).filter_by(email="dev.admin@cddp.edu").first()
        cse_hod = db.query(User).filter_by(email="dr.alan.turing@cddp.edu").first()
        cse_faculty = db.query(User).filter_by(email="dr.grace.hopper@cddp.edu").first()
        ise_hod = db.query(User).filter_by(email="dr.claude.shannon@cddp.edu").first()
        ise_faculty = db.query(User).filter_by(email="dr.tim.berners@cddp.edu").first()
        student_alice = db.query(User).filter_by(email="dev.alice.smith@cddp.edu").first()

        assert admin is not None, "Admin user must be seeded"
        assert cse_hod is not None, "CSE HOD user must be seeded"
        assert cse_faculty is not None, "CSE Faculty user must be seeded"
        assert ise_hod is not None, "ISE HOD user must be seeded"
        assert ise_faculty is not None, "ISE Faculty user must be seeded"
        assert student_alice is not None, "Student Alice must be seeded"

        return {
            "admin": admin,
            "cse_hod": cse_hod,
            "cse_faculty": cse_faculty,
            "ise_hod": ise_hod,
            "ise_faculty": ise_faculty,
            "student_alice": student_alice,
        }
    finally:
        db.close()


def get_headers(user: User):
    token = create_access_token(str(user.id), user.role, user.email)
    return {"Authorization": f"Bearer {token}"}


# 1. AUTHENTICATED ACCESS
def test_analytics_requires_authentication(client: TestClient):
    response = client.get("/analytics/submissions/summary")
    assert response.status_code == 401

    response = client.get(
        "/analytics/submissions/summary",
        headers={"Authorization": "Bearer invalid_or_expired_jwt_token"},
    )
    assert response.status_code == 401


def test_analytics_authenticated_access(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    response = client.get("/analytics/submissions/summary", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert "total_submissions" in data
    assert "approval_rate" in data


# 2. STUDENT ACCESS RESTRICTIONS
def test_student_forbidden_from_department_wide_analytics(client: TestClient, seeded_users):
    student_headers = get_headers(seeded_users["student_alice"])

    # 1. Department submission stats forbidden
    res1 = client.get("/analytics/submissions/by-department", headers=student_headers)
    assert res1.status_code == 403

    # 2. Department comparison forbidden
    res2 = client.get("/analytics/departments/comparison", headers=student_headers)
    assert res2.status_code == 403

    # 3. Student peer participation rankings forbidden
    res3 = client.get("/analytics/students/participation", headers=student_headers)
    assert res3.status_code == 403

    # 4. Explicit department filter on summary forbidden for students
    res4 = client.get("/analytics/submissions/summary?department=CSE", headers=student_headers)
    assert res4.status_code == 403


def test_student_safe_summary_scoped_to_self(client: TestClient, seeded_users):
    student_headers = get_headers(seeded_users["student_alice"])
    response = client.get("/analytics/submissions/summary", headers=student_headers)
    assert response.status_code == 200
    data = response.json()

    # Alice has 3 submissions in the seed dataset
    assert data["total_submissions"] == 3
    assert data["approved_submissions"] == 1
    assert data["rejected_submissions"] == 1
    assert data["draft_submissions"] == 1
    assert data["pending_submissions"] == 0
    assert data["total_documents"] == 3
    assert data["approval_rate"] == 0.3333


# 3. FACULTY DEPARTMENT ISOLATION
def test_faculty_department_isolation(client: TestClient, seeded_users):
    faculty_headers = get_headers(seeded_users["cse_faculty"])

    # Auto-scoped to CSE
    res = client.get("/analytics/submissions/summary", headers=faculty_headers)
    assert res.status_code == 200
    assert res.json()["total_submissions"] == 10
    assert res.json()["total_documents"] == 8

    # Querying own department code succeeds
    res_cse = client.get("/analytics/submissions/summary?department=CSE", headers=faculty_headers)
    assert res_cse.status_code == 200
    assert res_cse.json()["total_submissions"] == 10

    # Querying other department (ISE) forbidden
    res_ise = client.get("/analytics/submissions/summary?department=ISE", headers=faculty_headers)
    assert res_ise.status_code == 403
    assert "Cross-department analytics access is not permitted" in res_ise.json()["detail"]


# 4. HOD DEPARTMENT ISOLATION
def test_hod_department_isolation(client: TestClient, seeded_users):
    hod_headers = get_headers(seeded_users["cse_hod"])

    # Auto-scoped to CSE (10 submissions)
    res = client.get("/analytics/submissions/summary", headers=hod_headers)
    assert res.status_code == 200
    assert res.json()["total_submissions"] == 10

    # Querying cross-department ISE forbidden
    res_ise = client.get("/analytics/submissions/summary?department=ISE", headers=hod_headers)
    assert res_ise.status_code == 403

    # Cross-department comparison forbidden for HOD
    res_comp = client.get("/analytics/departments/comparison", headers=hod_headers)
    assert res_comp.status_code == 403


# 5. ADMIN GLOBAL ACCESS
def test_admin_global_access(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])

    # Global summary
    res = client.get("/analytics/submissions/summary", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["total_submissions"] == 20

    # Admin filtering CSE
    res_cse = client.get("/analytics/submissions/summary?department=CSE", headers=admin_headers)
    assert res_cse.status_code == 200
    assert res_cse.json()["total_submissions"] == 10

    # Admin filtering ISE
    res_ise = client.get("/analytics/submissions/summary?department=ISE", headers=admin_headers)
    assert res_ise.status_code == 200
    assert res_ise.json()["total_submissions"] == 10

    # Admin cross-department comparison
    res_comp = client.get("/analytics/departments/comparison", headers=admin_headers)
    assert res_comp.status_code == 200
    assert len(res_comp.json()) == 2


# 6. SUMMARY TOTALS
def test_summary_totals(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/summary", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_submissions"] == 20
    assert data["approved_submissions"] == 6
    assert data["rejected_submissions"] == 6
    assert data["pending_submissions"] == 4
    assert data["draft_submissions"] == 4
    assert data["total_documents"] == 10
    assert (
        data["approved_submissions"]
        + data["rejected_submissions"]
        + data["pending_submissions"]
        + data["draft_submissions"]
        == 20
    )


# 7. STATUS AGGREGATION
def test_status_aggregation(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/by-status", headers=admin_headers)
    assert res.status_code == 200
    items = res.json()

    status_map = {item["status"]: item["submission_count"] for item in items}
    assert status_map["APPROVED"] == 6
    assert status_map["REJECTED"] == 6
    assert status_map["PENDING_REVIEW"] == 4
    assert status_map["DRAFT"] == 4
    assert sum(status_map.values()) == 20


# 8. CATEGORY AGGREGATION
def test_category_aggregation(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/by-category", headers=admin_headers)
    assert res.status_code == 200
    categories = res.json()

    assert len(categories) == 7
    total_submissions = sum(c["submission_count"] for c in categories)
    total_approved = sum(c["approved_count"] for c in categories)
    assert total_submissions == 20
    assert total_approved == 6


# 9. SEMESTER AGGREGATION
def test_semester_aggregation(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/by-semester", headers=admin_headers)
    assert res.status_code == 200
    semesters = res.json()

    assert len(semesters) > 0
    total_submissions = sum(s["submission_count"] for s in semesters)
    assert total_submissions == 20


# 10. DEPARTMENT AGGREGATION
def test_department_aggregation(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/by-department", headers=admin_headers)
    assert res.status_code == 200
    depts = res.json()

    assert len(depts) == 2
    dept_map = {d["department_code"]: d for d in depts}
    assert dept_map["CSE"]["submission_count"] == 10
    assert dept_map["CSE"]["total_documents"] == 8
    assert dept_map["ISE"]["submission_count"] == 10
    assert dept_map["ISE"]["total_documents"] == 2
    assert sum(d["submission_count"] for d in depts) == 20
    assert sum(d["total_documents"] for d in depts) == 10


# 11. STUDENT PARTICIPATION
def test_student_participation(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/students/participation", headers=admin_headers)
    assert res.status_code == 200
    students = res.json()

    assert len(students) == 8
    total_subs = sum(s["submission_count"] for s in students)
    assert total_subs == 20

    # Test limit parameter
    res_limited = client.get("/analytics/students/participation?limit=3", headers=admin_headers)
    assert res_limited.status_code == 200
    assert len(res_limited.json()) == 3

    # Test order_by parameter
    res_ordered = client.get(
        "/analytics/students/participation?order_by=name_asc", headers=admin_headers
    )
    assert res_ordered.status_code == 200
    names = [s["student_name"] for s in res_ordered.json()]
    assert names == sorted(names)


# 12. FILTERS
def test_analytics_filters(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])

    # 1. Filter by academic_year "2026-27"
    res_ay = client.get(
        "/analytics/submissions/summary?academic_year=2026-27", headers=admin_headers
    )
    assert res_ay.status_code == 200
    assert res_ay.json()["total_submissions"] == 14

    # 2. Filter by academic_year "2025-26"
    res_ay_old = client.get(
        "/analytics/submissions/summary?academic_year=2025-26", headers=admin_headers
    )
    assert res_ay_old.status_code == 200
    assert res_ay_old.json()["total_submissions"] == 6

    # 3. Filter by category "DEV_HACKATHON"
    res_cat = client.get(
        "/analytics/submissions/summary?category=DEV_HACKATHON", headers=admin_headers
    )
    assert res_cat.status_code == 200
    assert res_cat.json()["total_submissions"] == 4

    # 4. Filter by semester "EVEN"
    res_sem = client.get(
        "/analytics/submissions/summary?semester=EVEN", headers=admin_headers
    )
    assert res_sem.status_code == 200
    assert res_sem.json()["total_submissions"] == 2

    # 5. Filter by date range
    res_date = client.get(
        "/analytics/submissions/summary?date_from=2026-10-01&date_to=2026-10-02",
        headers=admin_headers,
    )
    assert res_date.status_code == 200
    assert res_date.json()["total_submissions"] == 16


# 13. ZERO-RESULT FILTERS
def test_zero_result_filters(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get(
        "/analytics/submissions/summary?category=NON_EXISTENT_CAT", headers=admin_headers
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_submissions"] == 0
    assert data["approved_submissions"] == 0
    assert data["approval_rate"] == 0.0
    assert data["rejection_rate"] == 0.0

    res_status = client.get(
        "/analytics/submissions/by-status?category=NON_EXISTENT_CAT", headers=admin_headers
    )
    assert res_status.status_code == 200
    assert res_status.json() == []


# 14. APPROVAL & REJECTION RATES
def test_approval_and_rejection_rates(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get("/analytics/submissions/summary", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()

    # 6 approved / 20 total = 0.3
    assert data["approval_rate"] == 0.3
    # 6 rejected / 20 total = 0.3
    assert data["rejection_rate"] == 0.3


# 15. DIVISION-BY-ZERO SAFETY
def test_division_by_zero_safety():
    """Direct service test ensuring division by zero safely returns 0.0 without errors."""
    db: Session = AnalyticsSessionLocal()
    try:
        # Filter for a non-existent department to force total = 0
        summary = get_submission_summary(db, department="NON_EXISTENT_DEPT")
        assert summary.total_submissions == 0
        assert summary.approval_rate == 0.0
        assert summary.rejection_rate == 0.0
    finally:
        db.close()


# 16. APPROVED-ONLY REPORTING
def test_approved_only_reporting(client: TestClient, seeded_users):
    admin_headers = get_headers(seeded_users["admin"])
    res = client.get(
        "/analytics/submissions/summary?approved_only=true", headers=admin_headers
    )
    assert res.status_code == 200
    data = res.json()

    assert data["total_submissions"] == 6
    assert data["approved_submissions"] == 6
    assert data["rejected_submissions"] == 0
    assert data["pending_submissions"] == 0
    assert data["draft_submissions"] == 0
    assert data["approval_rate"] == 1.0
    assert data["rejection_rate"] == 0.0


# 17. SCD2 CORRECTNESS
def test_scd2_join_correctness():
    """
    Validates that joins across fact_submissions and dim_student use surrogate foreign key
    student_key, ensuring each fact row joins to exactly one point-in-time dimension record.
    """
    db: Session = AnalyticsSessionLocal()
    try:
        # Count facts directly
        total_facts = db.execute(
            select(func.count(FactSubmissions.submission_fact_key))
        ).scalar()
        assert total_facts == 20

        # Query participation via student_key join
        participation = get_student_participation(db)
        total_participation_subs = sum(p.submission_count for p in participation)
        assert total_participation_subs == total_facts
    finally:
        db.close()


# 18. NO ACCIDENTAL FACT MULTIPLICATION
def test_no_accidental_fact_multiplication():
    """
    Verifies that multi-dimensional joins in academic and department analytics
    do not duplicate or multiply fact rows.
    """
    db: Session = AnalyticsSessionLocal()
    try:
        dept_comparison = get_department_comparison(db)
        total_across_depts = sum(d.total_submissions for d in dept_comparison)
        assert total_across_depts == 20

        sem_comparison = get_semester_comparison(db)
        total_across_sems = sum(s.submission_count for s in sem_comparison)
        assert total_across_sems == 20

        cat_participation = get_category_participation(db)
        total_across_cats = sum(c.total_submissions for c in cat_participation)
        assert total_across_cats == 20

        ay_summary = get_academic_year_summary(db)
        total_across_ays = sum(y.submission_count for y in ay_summary)
        assert total_across_ays == 20
    finally:
        db.close()


# 19. READ-ONLY BEHAVIOR
def test_analytics_layer_is_strictly_read_only(client: TestClient, seeded_users):
    """
    Validates that executing analytics queries does not modify warehouse or transactional records.
    """
    db: Session = AnalyticsSessionLocal()
    try:
        count_before = db.execute(
            select(func.count(FactSubmissions.submission_fact_key))
        ).scalar()

        admin_headers = get_headers(seeded_users["admin"])
        # Hit all major analytics endpoints
        client.get("/analytics/submissions/summary", headers=admin_headers)
        client.get("/analytics/submissions/by-status", headers=admin_headers)
        client.get("/analytics/submissions/by-category", headers=admin_headers)
        client.get("/analytics/submissions/by-semester", headers=admin_headers)
        client.get("/analytics/submissions/trend", headers=admin_headers)
        client.get("/analytics/submissions/by-department", headers=admin_headers)
        client.get("/analytics/students/participation", headers=admin_headers)
        client.get("/analytics/academic-years/summary", headers=admin_headers)
        client.get("/analytics/semesters/comparison", headers=admin_headers)
        client.get("/analytics/categories/participation", headers=admin_headers)
        client.get("/analytics/departments/comparison", headers=admin_headers)

        count_after = db.execute(
            select(func.count(FactSubmissions.submission_fact_key))
        ).scalar()
        assert count_before == count_after == 20
    finally:
        db.close()


# 20. CROSS-DEPARTMENT ACCESS DENIAL
def test_cross_department_access_denial(client: TestClient, seeded_users):
    cse_faculty_headers = get_headers(seeded_users["cse_faculty"])
    ise_faculty_headers = get_headers(seeded_users["ise_faculty"])

    # 1. CSE Faculty accessing ISE by code
    res1 = client.get("/analytics/submissions/summary?department=ISE", headers=cse_faculty_headers)
    assert res1.status_code == 403

    # 2. ISE Faculty accessing CSE by code
    res2 = client.get("/analytics/submissions/summary?department=CSE", headers=ise_faculty_headers)
    assert res2.status_code == 403

    # 3. Accessing using ISE UUID from CSE account
    db: Session = AnalyticsSessionLocal()
    try:
        ise_dept = db.execute(
            select(DimDepartment).where(DimDepartment.department_code == "ISE")
        ).scalars().first()
        assert ise_dept is not None
        ise_uuid = str(ise_dept.department_id)

        res3 = client.get(
            f"/analytics/submissions/summary?department={ise_uuid}",
            headers=cse_faculty_headers,
        )
        assert res3.status_code == 403
    finally:
        db.close()
