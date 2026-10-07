import io
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log, sanitize_value
from app.models.academic_year import AcademicYear
from app.models.audit_log import (
    AuditAction,
    AuditLog,
    AuditResourceType,
    AuditResult,
)
from app.models.category import Category
from app.models.department import Department
from app.models.faculty import Faculty
from app.models.semester import Semester
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import User, UserRole


# ==============================================================================
# 1. Model & Schema Tests
# ==============================================================================


def test_audit_log_model_creation(db_session, create_user):
    """1. AuditLog model instantiates properly with UUID, timestamp, and fields."""
    user = create_user(email="audit_model_test@test.cddp.internal", role=UserRole.ADMIN.value)
    log = AuditLog(
        actor_user_id=user.id,
        action=AuditAction.LOGIN_SUCCESS.value,
        resource_type=AuditResourceType.USER.value,
        resource_id=user.id,
        ip_address="127.0.0.1",
        user_agent="pytest-client",
        result=AuditResult.SUCCESS.value,
        reason=None,
        before_data=None,
        after_data={"email": user.email},
        context={"login_method": "password"},
    )
    db_session.add(log)
    db_session.commit()
    db_session.refresh(log)

    assert isinstance(log.id, uuid.UUID)
    assert log.actor_user_id == user.id
    assert log.action == "LOGIN_SUCCESS"
    assert log.resource_type == "USER"
    assert log.timestamp is not None
    assert log.created_at is not None
    assert log.result == "SUCCESS"
    assert log.after_data == {"email": user.email}
    assert log.context == {"login_method": "password"}


def test_audit_log_model_nullable_fields(db_session):
    """2. AuditLog allows nullable fields for unauthenticated or system events."""
    log = AuditLog(
        actor_user_id=None,
        action=AuditAction.LOGIN_FAILURE.value,
        resource_type=AuditResourceType.USER.value,
        resource_id=None,
        result=AuditResult.FAILURE.value,
        reason="Invalid credentials",
    )
    db_session.add(log)
    db_session.commit()
    db_session.refresh(log)

    assert log.actor_user_id is None
    assert log.resource_id is None
    assert log.before_data is None
    assert log.after_data is None
    assert log.context is None
    assert log.reason == "Invalid credentials"


def test_audit_log_indexes_configuration():
    """3. Verify table indexes exist on required columns."""
    index_names = [idx.name for idx in getattr(AuditLog.__table__, "indexes")]
    assert "ix_cddp_core_audit_logs_actor_user_id" in index_names
    assert "ix_cddp_core_audit_logs_action" in index_names
    assert "ix_cddp_core_audit_logs_resource_type" in index_names
    assert "ix_cddp_core_audit_logs_resource_id" in index_names
    assert "ix_cddp_core_audit_logs_timestamp" in index_names
    assert "ix_cddp_core_audit_logs_result" in index_names


# ==============================================================================
# 2. Authentication Auditing Tests
# ==============================================================================


def test_audit_login_success(client, create_user, db_session):
    """4. POST /auth/login success generates a LOGIN_SUCCESS audit entry."""
    user = create_user(
        email="audit_login_succ@test.cddp.internal",
        password="ValidPassword123!",
        role=UserRole.STUDENT.value,
    )
    res = client.post(
        "/auth/login",
        json={"email": "audit_login_succ@test.cddp.internal", "password": "ValidPassword123!"},
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog)
        .where(
            AuditLog.actor_user_id == user.id,
            AuditLog.action == AuditAction.LOGIN_SUCCESS.value,
        )
        .order_by(AuditLog.timestamp.desc())
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.result == AuditResult.SUCCESS.value
    assert audit_entry.resource_type == AuditResourceType.USER.value
    assert audit_entry.resource_id == user.id


def test_audit_login_failure(client, create_user, db_session):
    """5. POST /auth/login failure generates a LOGIN_FAILURE audit entry."""
    create_user(
        email="audit_login_fail@test.cddp.internal",
        password="CorrectPassword123!",
        role=UserRole.STUDENT.value,
    )
    res = client.post(
        "/auth/login",
        json={"email": "audit_login_fail@test.cddp.internal", "password": "WrongPassword999!"},
    )
    assert res.status_code == 401

    audit_entry = db_session.execute(
        select(AuditLog)
        .where(
            AuditLog.action == AuditAction.LOGIN_FAILURE.value,
            AuditLog.result == AuditResult.FAILURE.value,
        )
        .order_by(AuditLog.timestamp.desc())
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.reason == "Invalid credentials"


def test_audit_login_password_never_stored(client, create_user, db_session):
    """6. Password is never logged during successful or failed login."""
    secret_pass = "SuperSecretPassword123!"
    create_user(
        email="audit_secret_pass@test.cddp.internal",
        password=secret_pass,
        role=UserRole.FACULTY.value,
    )
    # Attempt failure and success
    client.post(
        "/auth/login",
        json={"email": "audit_secret_pass@test.cddp.internal", "password": "WrongPassword!"},
    )
    client.post(
        "/auth/login",
        json={"email": "audit_secret_pass@test.cddp.internal", "password": secret_pass},
    )

    logs = db_session.execute(select(AuditLog)).scalars().all()
    for log in logs:
        log_str = f"{log.before_data} {log.after_data} {log.context} {log.reason}"
        assert secret_pass not in log_str
        assert "password" not in (log.context or {})
        assert "password" not in (log.after_data or {})


def test_audit_login_jwt_never_stored(client, create_user, db_session):
    """7. JWT tokens are never logged in audit data."""
    user = create_user(
        email="audit_token_test@test.cddp.internal",
        password="ValidPassword123!",
        role=UserRole.ADMIN.value,
    )
    res = client.post(
        "/auth/login",
        json={"email": "audit_token_test@test.cddp.internal", "password": "ValidPassword123!"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]

    logs = db_session.execute(select(AuditLog)).scalars().all()
    for log in logs:
        log_str = f"{log.before_data} {log.after_data} {log.context}"
        assert token not in log_str


# ==============================================================================
# 3. Submission Workflow Auditing Tests
# ==============================================================================


def test_audit_submission_creation(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """8. Submission creation generates SUBMISSION_CREATED audit log."""
    dept = create_department(name="Aud Dept 1", code="TEST_AUD_D1")
    user = create_user(email="aud_sub_create@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="AUD_STU_01")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Cat 1", code="TEST_AUD_C1")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "National Hackathon Winner",
        "description": "Won 1st prize in national level coding hackathon",
    }
    res = client.post("/submissions", json=payload, headers=auth_headers(user))
    assert res.status_code == 201
    sub_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == sub_id,
            AuditLog.action == AuditAction.SUBMISSION_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == user.id
    assert audit_entry.resource_type == AuditResourceType.SUBMISSION.value
    assert audit_entry.after_data["title"] == "National Hackathon Winner"
    assert audit_entry.after_data["status"] == "DRAFT"
    assert audit_entry.context["student_id"] == str(stu.id)
    assert audit_entry.context["department_id"] == str(dept.id)


def test_audit_submission_update(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """9. Submission update generates SUBMISSION_UPDATED with before/after state."""
    dept = create_department(name="Aud Dept 2", code="TEST_AUD_D2")
    user = create_user(email="aud_sub_upd@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="AUD_STU_02")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Cat 2", code="TEST_AUD_C2")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Original Title",
        "description": "Original Description",
    }
    res = client.post("/submissions", json=payload, headers=auth_headers(user))
    sub_id = res.json()["id"]

    res_patch = client.patch(
        f"/submissions/{sub_id}",
        json={"title": "Updated Title", "description": "Updated Description"},
        headers=auth_headers(user),
    )
    assert res_patch.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == uuid.UUID(sub_id),
            AuditLog.action == AuditAction.SUBMISSION_UPDATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["title"] == "Original Title"
    assert audit_entry.after_data["title"] == "Updated Title"


def test_audit_submission_submitted_for_review(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """10. Submitting for review logs SUBMISSION_SUBMITTED and status transition."""
    dept = create_department(name="Aud Dept 3", code="TEST_AUD_D3")
    user = create_user(email="aud_sub_submit@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="AUD_STU_03")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Cat 3", code="TEST_AUD_C3")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Submitting Review Test",
        "description": "Description",
    }
    res = client.post("/submissions", json=payload, headers=auth_headers(user))
    sub_id = res.json()["id"]

    res_submit = client.post(f"/submissions/{sub_id}/submit", headers=auth_headers(user))
    assert res_submit.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == uuid.UUID(sub_id),
            AuditLog.action == AuditAction.SUBMISSION_SUBMITTED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data == {"status": "DRAFT"}
    assert audit_entry.after_data == {"status": "PENDING_REVIEW"}
    assert "DRAFT -> PENDING_REVIEW" in audit_entry.context["submission_status_transition"]


def test_audit_submission_approved(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """11. Approving submission logs SUBMISSION_APPROVED and before/after state."""
    dept = create_department(name="Aud Dept 4", code="TEST_AUD_D4")
    stu_user = create_user(email="aud_sub_appr_s@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=stu_user, department=dept, roll_number="AUD_STU_04")
    fac_user = create_user(email="aud_sub_appr_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="AUD_FAC_04")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Cat 4", code="TEST_AUD_C4")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Approval Test",
        "description": "Description",
    }
    res = client.post("/submissions", json=payload, headers=auth_headers(stu_user))
    sub_id = res.json()["id"]
    client.post(f"/submissions/{sub_id}/submit", headers=auth_headers(stu_user))

    res_appr = client.post(f"/submissions/{sub_id}/approve", headers=auth_headers(fac_user))
    assert res_appr.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == uuid.UUID(sub_id),
            AuditLog.action == AuditAction.SUBMISSION_APPROVED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == fac_user.id
    assert audit_entry.before_data == {"status": "PENDING_REVIEW"}
    assert audit_entry.after_data == {"status": "APPROVED"}
    assert audit_entry.context["submission_status_transition"] == "PENDING_REVIEW -> APPROVED"


def test_audit_submission_rejected(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_faculty_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """12. Rejecting submission logs SUBMISSION_REJECTED with reason and before/after state."""
    dept = create_department(name="Aud Dept 5", code="TEST_AUD_D5")
    stu_user = create_user(email="aud_sub_rej_s@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=stu_user, department=dept, roll_number="AUD_STU_05")
    fac_user = create_user(email="aud_sub_rej_f@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=dept, employee_id="AUD_FAC_05")

    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Cat 5", code="TEST_AUD_C5")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Rejection Test",
        "description": "Description",
    }
    res = client.post("/submissions", json=payload, headers=auth_headers(stu_user))
    sub_id = res.json()["id"]
    client.post(f"/submissions/{sub_id}/submit", headers=auth_headers(stu_user))

    rejection_reason = "Certificate is missing official seal and signature."
    res_rej = client.post(
        f"/submissions/{sub_id}/reject",
        json={"reason": rejection_reason},
        headers=auth_headers(fac_user),
    )
    assert res_rej.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == uuid.UUID(sub_id),
            AuditLog.action == AuditAction.SUBMISSION_REJECTED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == fac_user.id
    assert audit_entry.reason == rejection_reason
    assert audit_entry.before_data == {"status": "PENDING_REVIEW"}
    assert audit_entry.after_data == {"status": "REJECTED"}


# ==============================================================================
# 4. Document Auditing Tests
# ==============================================================================


def test_audit_document_upload(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """13. Document upload generates DOCUMENT_UPLOADED audit log."""
    dept = create_department(name="Aud Doc Dept 1", code="TEST_AUD_DD1")
    user = create_user(email="aud_doc_up@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="AUD_DOC_01")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Doc Cat 1", code="TEST_AUD_DC1")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Doc Upload Submission",
        "description": "Description",
    }
    res_sub = client.post("/submissions", json=payload, headers=auth_headers(user))
    sub_id = res_sub.json()["id"]

    pdf_bytes = b"%PDF-1.4 test document content for audit testing"
    files = {"file": ("cert.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res = client.post(
        f"/submissions/{sub_id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert res.status_code == 201
    doc_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == doc_id,
            AuditLog.action == AuditAction.DOCUMENT_UPLOADED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == user.id
    assert audit_entry.context["mime_type"] == "application/pdf"
    assert audit_entry.context["file_size"] == len(pdf_bytes)
    assert "sha256_hash" in audit_entry.context


def test_audit_document_download(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    create_submission_document,
    auth_headers,
    db_session,
):
    """14. Document download request generates DOCUMENT_DOWNLOADED audit log."""
    dept = create_department(name="Aud Doc Dept 2", code="TEST_AUD_DD2")
    user = create_user(email="aud_doc_down@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="AUD_DOC_02")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Doc Cat 2", code="TEST_AUD_DC2")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    sub = Submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Download Sub",
        description="Desc",
        status=SubmissionStatus.DRAFT.value,
    )
    db_session.add(sub)
    db_session.commit()

    doc = create_submission_document(submission=sub, user=user)

    res = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == doc.id,
            AuditLog.action == AuditAction.DOCUMENT_DOWNLOADED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == user.id


def test_audit_document_download_presigned_url_not_stored(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    create_submission_document,
    auth_headers,
    db_session,
):
    """15. Presigned URL is not stored anywhere in audit logs."""
    dept = create_department(name="Aud Doc Dept 3", code="TEST_AUD_DD3")
    user = create_user(email="aud_doc_nourl@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="AUD_DOC_03")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Doc Cat 3", code="TEST_AUD_DC3")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    sub = Submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="No Presigned Sub",
        description="Desc",
        status=SubmissionStatus.DRAFT.value,
    )
    db_session.add(sub)
    db_session.commit()

    doc = create_submission_document(submission=sub, user=user)

    res = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user),
    )
    assert res.status_code == 200
    presigned_url = res.json()["download_url"]

    logs = db_session.execute(select(AuditLog)).scalars().all()
    for l in logs:
        log_str = f"{l.before_data} {l.after_data} {l.context}"
        assert presigned_url not in log_str
        assert "X-Amz-Signature" not in log_str


def test_audit_document_delete(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    create_submission_document,
    auth_headers,
    db_session,
):
    """16. Deleting a document creates DOCUMENT_DELETED audit log with before_data."""
    dept = create_department(name="Aud Doc Dept 4", code="TEST_AUD_DD4")
    user = create_user(email="aud_doc_del@test.cddp.internal", role=UserRole.STUDENT.value)
    stu = create_student_profile(user=user, department=dept, roll_number="AUD_DOC_04")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Doc Cat 4", code="TEST_AUD_DC4")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    sub = Submission(
        student_id=stu.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Delete Doc Sub",
        description="Desc",
        status=SubmissionStatus.DRAFT.value,
    )
    db_session.add(sub)
    db_session.commit()

    doc = create_submission_document(submission=sub, user=user)

    res = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user),
    )
    assert res.status_code == 204

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == doc.id,
            AuditLog.action == AuditAction.DOCUMENT_DELETED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["original_filename"] == doc.original_filename
    assert audit_entry.before_data["mime_type"] == doc.mime_type


# ==============================================================================
# 5. Academic Year & Semester Auditing Tests
# ==============================================================================


def test_audit_academic_year_created(client, create_user, create_department, auth_headers, db_session):
    """17. Creating an academic year generates ACADEMIC_YEAR_CREATED audit log."""
    admin = create_user(email="aud_ay_cr@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud AY Dept 1", code="TEST_AUD_AY1")

    payload = {
        "department_id": str(dept.id),
        "name": "2027-28",
        "start_date": "2027-06-01",
        "end_date": "2028-05-31",
    }
    res = client.post("/academic-years", json=payload, headers=auth_headers(admin))
    assert res.status_code == 201
    ay_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == ay_id,
            AuditLog.action == AuditAction.ACADEMIC_YEAR_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.actor_user_id == admin.id
    assert audit_entry.after_data["name"] == "2027-28"


def test_audit_academic_year_updated(
    client, create_user, create_department, create_academic_year, auth_headers, db_session
):
    """18. Updating academic year generates ACADEMIC_YEAR_UPDATED audit log."""
    admin = create_user(email="aud_ay_up@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud AY Dept 2", code="TEST_AUD_AY2")
    ay = create_academic_year(department_id=dept.id, name="2027-28")

    res = client.patch(
        f"/academic-years/{ay.id}",
        json={"name": "2027-2028 Updated"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == ay.id,
            AuditLog.action == AuditAction.ACADEMIC_YEAR_UPDATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["name"] == "2027-28"
    assert audit_entry.after_data["name"] == "2027-2028 Updated"


def test_audit_academic_year_status_changed(
    client, create_user, create_department, create_academic_year, auth_headers, db_session
):
    """19. Updating status of academic year generates ACADEMIC_YEAR_STATUS_CHANGED."""
    admin = create_user(email="aud_ay_st@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud AY Dept 3", code="TEST_AUD_AY3")
    ay = create_academic_year(department_id=dept.id, name="2027-28", status="DRAFT")

    res = client.patch(
        f"/academic-years/{ay.id}/status",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == ay.id,
            AuditLog.action == AuditAction.ACADEMIC_YEAR_STATUS_CHANGED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["status"] == "DRAFT"
    assert audit_entry.after_data["status"] == "ACTIVE"


def test_audit_academic_year_next_created(
    client, create_user, create_department, create_academic_year, auth_headers, db_session
):
    """20. Creating next academic year generates ACADEMIC_YEAR_NEXT_CREATED."""
    admin = create_user(email="aud_ay_nxt@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud AY Dept 4", code="TEST_AUD_AY4")
    ay = create_academic_year(
        department_id=dept.id,
        name="2027-28",
        start_date=date(2027, 6, 1),
        end_date=date(2028, 5, 31),
        status="ACTIVE",
    )

    res = client.post(f"/academic-years/{ay.id}/create-next", headers=auth_headers(admin))
    assert res.status_code == 201
    next_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == next_id,
            AuditLog.action == AuditAction.ACADEMIC_YEAR_NEXT_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.context["source_academic_year_id"] == str(ay.id)


def test_audit_semester_created(
    client, create_user, create_department, create_academic_year, auth_headers, db_session
):
    """21. Creating a semester generates SEMESTER_CREATED audit log."""
    admin = create_user(email="aud_sem_cr@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud Sem Dept 1", code="TEST_AUD_SD1")
    ay = create_academic_year(department_id=dept.id, name="2027-28")

    payload = {
        "name": "Odd Semester",
        "code": "ODD",
        "start_date": "2027-06-01",
        "end_date": "2027-11-30",
    }
    res = client.post(f"/academic-years/{ay.id}/semesters", json=payload, headers=auth_headers(admin))
    assert res.status_code == 201
    sem_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == sem_id,
            AuditLog.action == AuditAction.SEMESTER_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.after_data["code"] == "ODD"


def test_audit_semester_updated(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers, db_session
):
    """22. Updating semester details generates SEMESTER_UPDATED audit log."""
    admin = create_user(email="aud_sem_up@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud Sem Dept 2", code="TEST_AUD_SD2")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD", name="Odd Sem Old")

    res = client.patch(
        f"/semesters/{sem.id}",
        json={"name": "Odd Sem New"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == sem.id,
            AuditLog.action == AuditAction.SEMESTER_UPDATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["name"] == "Odd Sem Old"
    assert audit_entry.after_data["name"] == "Odd Sem New"


def test_audit_semester_status_changed(
    client, create_user, create_department, create_academic_year, create_semester, auth_headers, db_session
):
    """23. Transitioning semester status generates SEMESTER_STATUS_CHANGED."""
    admin = create_user(email="aud_sem_st@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud Sem Dept 3", code="TEST_AUD_SD3")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD", status="UPCOMING")

    res = client.patch(
        f"/semesters/{sem.id}",
        json={"status": "ACTIVE"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == sem.id,
            AuditLog.action == AuditAction.SEMESTER_STATUS_CHANGED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["status"] == "UPCOMING"
    assert audit_entry.after_data["status"] == "ACTIVE"


# ==============================================================================
# 6. Category Auditing Tests
# ==============================================================================


def test_audit_category_created(client, create_user, auth_headers, db_session):
    """24. Creating a category generates CATEGORY_CREATED audit log."""
    admin = create_user(email="aud_cat_cr@test.cddp.internal", role=UserRole.ADMIN.value)
    payload = {
        "name": "Audit New Category",
        "code": "TEST_AUD_NC1",
        "description": "Category for auditing",
    }
    res = client.post("/categories", json=payload, headers=auth_headers(admin))
    assert res.status_code == 201
    cat_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == cat_id,
            AuditLog.action == AuditAction.CATEGORY_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.after_data["code"] == "TEST_AUD_NC1"


def test_audit_category_updated(client, create_user, create_category, auth_headers, db_session):
    """25. Updating category attributes generates CATEGORY_UPDATED audit log."""
    admin = create_user(email="aud_cat_up@test.cddp.internal", role=UserRole.ADMIN.value)
    cat = create_category(name="Audit Cat Initial", code="TEST_AUD_CI1")

    res = client.patch(
        f"/categories/{cat.id}",
        json={"name": "Audit Cat Renamed"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == cat.id,
            AuditLog.action == AuditAction.CATEGORY_UPDATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["name"] == "Audit Cat Initial"
    assert audit_entry.after_data["name"] == "Audit Cat Renamed"


def test_audit_category_status_changed(client, create_user, create_category, auth_headers, db_session):
    """26. Changing category is_active generates CATEGORY_STATUS_CHANGED audit log."""
    admin = create_user(email="aud_cat_st@test.cddp.internal", role=UserRole.ADMIN.value)
    cat = create_category(name="Audit Cat Toggle", code="TEST_AUD_CT1")

    res = client.patch(
        f"/categories/{cat.id}/status",
        json={"is_active": False},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == cat.id,
            AuditLog.action == AuditAction.CATEGORY_STATUS_CHANGED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["is_active"] is True
    assert audit_entry.after_data["is_active"] is False


def test_audit_academic_year_category_configured(
    client,
    create_user,
    create_department,
    create_academic_year,
    create_category,
    auth_headers,
    db_session,
):
    """27. Configuring category for academic year generates ACADEMIC_YEAR_CATEGORY_CONFIGURED."""
    admin = create_user(email="aud_ay_cat_cfg@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Aud Dept AYC", code="TEST_AUD_DAYC")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    cat = create_category(name="Configured Cat", code="TEST_AUD_CFGC")

    res = client.put(
        f"/academic-years/{ay.id}/categories",
        json={"categories": [{"category_id": str(cat.id), "is_enabled": True}]},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.action == AuditAction.ACADEMIC_YEAR_CATEGORY_CONFIGURED.value
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.resource_id == ay.id
    assert audit_entry.context["department_id"] == str(dept.id)
    assert audit_entry.after_data["categories"][0]["category_id"] == str(cat.id)
    assert audit_entry.after_data["categories"][0]["is_enabled"] is True


# ==============================================================================
# 7. Profile & Department Auditing Tests
# ==============================================================================


def test_audit_department_created(client, create_user, auth_headers, db_session):
    """28. Department creation generates DEPARTMENT_CREATED audit log."""
    admin = create_user(email="aud_dept_cr@test.cddp.internal", role=UserRole.ADMIN.value)
    res = client.post(
        "/departments",
        json={"name": "Audit New Dept", "code": "TEST_AUD_NDP1"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 201
    dept_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == dept_id,
            AuditLog.action == AuditAction.DEPARTMENT_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.after_data["code"] == "TEST_AUD_NDP1"


def test_audit_department_updated(client, create_user, create_department, auth_headers, db_session):
    """29. Department update generates DEPARTMENT_UPDATED audit log."""
    admin = create_user(email="aud_dept_up@test.cddp.internal", role=UserRole.ADMIN.value)
    dept = create_department(name="Audit Dept Initial", code="TEST_AUD_DI1")

    res = client.patch(
        f"/departments/{dept.id}",
        json={"name": "Audit Dept Renamed"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 200

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == dept.id,
            AuditLog.action == AuditAction.DEPARTMENT_UPDATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.before_data["name"] == "Audit Dept Initial"
    assert audit_entry.after_data["name"] == "Audit Dept Renamed"


def test_audit_student_profile_created(
    client, create_user, create_department, auth_headers, db_session
):
    """30. Student profile creation generates STUDENT_PROFILE_CREATED audit log."""
    stu_user = create_user(email="aud_stu_target@test.cddp.internal", role=UserRole.STUDENT.value)
    dept = create_department(name="Aud Dept Stu", code="TEST_AUD_DSTU")

    payload = {
        "department_id": str(dept.id),
        "roll_number": "AUD_ROLL_NEW",
        "first_name": "John",
        "last_name": "Doe",
        "admission_year": 2024,
    }
    res = client.post("/students/profile", json=payload, headers=auth_headers(stu_user))
    assert res.status_code == 201
    stu_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == stu_id,
            AuditLog.action == AuditAction.STUDENT_PROFILE_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.after_data["roll_number"] == "AUD_ROLL_NEW"


def test_audit_faculty_profile_created(
    client, create_user, create_department, auth_headers, db_session
):
    """31. Faculty profile creation generates FACULTY_PROFILE_CREATED audit log."""
    admin = create_user(email="aud_fac_cr_adm@test.cddp.internal", role=UserRole.ADMIN.value)
    fac_user = create_user(email="aud_fac_target@test.cddp.internal", role=UserRole.FACULTY.value)
    dept = create_department(name="Aud Dept Fac", code="TEST_AUD_DFAC")

    payload = {
        "user_id": str(fac_user.id),
        "department_id": str(dept.id),
        "employee_id": "AUD_EMP_NEW",
        "first_name": "Jane",
        "last_name": "Smith",
        "designation": "Associate Professor",
    }
    res = client.post("/faculty/profile", json=payload, headers=auth_headers(admin))
    assert res.status_code == 201
    fac_id = uuid.UUID(res.json()["id"])

    audit_entry = db_session.execute(
        select(AuditLog).where(
            AuditLog.resource_id == fac_id,
            AuditLog.action == AuditAction.FACULTY_PROFILE_CREATED.value,
        )
    ).scalar_one_or_none()

    assert audit_entry is not None
    assert audit_entry.after_data["employee_id"] == "AUD_EMP_NEW"


# ==============================================================================
# 8. Authorization for Audit Read API
# ==============================================================================


def test_audit_student_cannot_read_audit_logs(client, create_user, auth_headers):
    """32. STUDENT role cannot read audit logs -> HTTP 403 Forbidden."""
    student = create_user(email="aud_stu_forbid@test.cddp.internal", role=UserRole.STUDENT.value)
    res = client.get("/audit-logs", headers=auth_headers(student))
    assert res.status_code == 403


def test_audit_faculty_cannot_read_audit_logs(client, create_user, auth_headers):
    """33. FACULTY role cannot read audit logs -> HTTP 403 Forbidden."""
    faculty = create_user(email="aud_fac_forbid@test.cddp.internal", role=UserRole.FACULTY.value)
    res = client.get("/audit-logs", headers=auth_headers(faculty))
    assert res.status_code == 403


def test_audit_hod_can_read_own_department_logs(
    client, create_user, create_department, create_faculty_profile, auth_headers, db_session
):
    """34. HOD can query audit logs for their own department."""
    dept = create_department(name="Aud HOD Dept", code="TEST_AUD_DHOD")
    hod_user = create_user(email="aud_hod_read@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user, department=dept, employee_id="AUD_HOD_EMP")

    # Insert an audit log in HOD department context
    log = AuditLog(
        action=AuditAction.SUBMISSION_APPROVED.value,
        resource_type=AuditResourceType.SUBMISSION.value,
        actor_user_id=hod_user.id,
        context={"department_id": str(dept.id)},
        result=AuditResult.SUCCESS.value,
    )
    db_session.add(log)
    db_session.commit()

    res = client.get("/audit-logs", headers=auth_headers(hod_user))
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any(item["action"] == "SUBMISSION_APPROVED" for item in data["items"])


def test_audit_hod_cannot_read_other_department_logs(
    client, create_user, create_department, create_faculty_profile, auth_headers, db_session
):
    """35. HOD cannot view audit logs belonging to another department."""
    dept1 = create_department(name="Aud Dept One", code="TEST_AUD_DO1")
    dept2 = create_department(name="Aud Dept Two", code="TEST_AUD_DO2")

    hod_user1 = create_user(email="aud_hod_d1@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user1, department=dept1, employee_id="AUD_HOD_E1")

    other_user = create_user(email="aud_other_d2@test.cddp.internal", role=UserRole.STUDENT.value)

    # Insert log for Dept Two only
    log = AuditLog(
        action=AuditAction.SUBMISSION_APPROVED.value,
        resource_type=AuditResourceType.SUBMISSION.value,
        actor_user_id=other_user.id,
        context={"department_id": str(dept2.id)},
        result=AuditResult.SUCCESS,
    )
    db_session.add(log)
    db_session.commit()

    res = client.get("/audit-logs", headers=auth_headers(hod_user1))
    assert res.status_code == 200
    data = res.json()
    assert not any(item["context"] and item["context"].get("department_id") == str(dept2.id) for item in data["items"])


def test_audit_admin_can_read_global_logs(
    client, create_user, create_department, auth_headers, db_session
):
    """36. ADMIN can read audit logs globally across all departments."""
    admin = create_user(email="aud_adm_global@test.cddp.internal", role=UserRole.ADMIN.value)
    dept1 = create_department(name="Aud Global D1", code="TEST_AUD_GD1")
    dept2 = create_department(name="Aud Global D2", code="TEST_AUD_GD2")

    log1 = AuditLog(
        action=AuditAction.DEPARTMENT_CREATED.value,
        resource_type=AuditResourceType.DEPARTMENT.value,
        resource_id=dept1.id,
        context={"department_id": str(dept1.id)},
        result=AuditResult.SUCCESS.value,
    )
    log2 = AuditLog(
        action=AuditAction.DEPARTMENT_CREATED.value,
        resource_type=AuditResourceType.DEPARTMENT.value,
        resource_id=dept2.id,
        context={"department_id": str(dept2.id)},
        result=AuditResult.SUCCESS.value,
    )
    db_session.add_all([log1, log2])
    db_session.commit()

    res = client.get("/audit-logs", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    returned_res_ids = [item["resource_id"] for item in data["items"]]
    assert str(dept1.id) in returned_res_ids
    assert str(dept2.id) in returned_res_ids


def test_audit_no_modification_or_deletion_endpoints(client, create_user, auth_headers):
    """37. Verify PUT, PATCH, DELETE /audit-logs do not exist (HTTP 405 Method Not Allowed)."""
    admin = create_user(email="aud_adm_crud@test.cddp.internal", role=UserRole.ADMIN.value)
    test_id = uuid.uuid4()

    assert client.put(f"/audit-logs/{test_id}", headers=auth_headers(admin)).status_code in (404, 405)
    assert client.patch(f"/audit-logs/{test_id}", headers=auth_headers(admin)).status_code in (404, 405)
    assert client.delete(f"/audit-logs/{test_id}", headers=auth_headers(admin)).status_code in (404, 405)


# ==============================================================================
# 9. Append-Only Database Protection Tests
# ==============================================================================


def test_audit_append_only_update_fails(db_session, create_user):
    """38. PostgreSQL trigger prevents UPDATE on cddp_core.audit_logs."""
    admin = create_user(email="audit_trg_u@test.cddp.internal", role=UserRole.ADMIN.value)
    log = AuditLog(
        action=AuditAction.LOGIN_SUCCESS.value,
        resource_type=AuditResourceType.USER.value,
        actor_user_id=admin.id,
        result=AuditResult.SUCCESS.value,
    )
    db_session.add(log)
    db_session.commit()

    with pytest.raises(Exception) as exc_info:
        db_session.execute(
            text(f"UPDATE cddp_core.audit_logs SET reason = 'tampered' WHERE id = '{log.id}'")
        )
        db_session.commit()

    db_session.rollback()
    assert "append-only" in str(exc_info.value).lower()


def test_audit_append_only_delete_fails(db_session, create_user):
    """39. PostgreSQL trigger prevents DELETE on cddp_core.audit_logs."""
    admin = create_user(email="audit_trg_d@test.cddp.internal", role=UserRole.ADMIN.value)
    log = AuditLog(
        action=AuditAction.LOGIN_SUCCESS.value,
        resource_type=AuditResourceType.USER.value,
        actor_user_id=admin.id,
        result=AuditResult.SUCCESS.value,
    )
    db_session.add(log)
    db_session.commit()

    with pytest.raises(Exception) as exc_info:
        db_session.execute(
            text(f"DELETE FROM cddp_core.audit_logs WHERE id = '{log.id}'")
        )
        db_session.commit()

    db_session.rollback()
    assert "append-only" in str(exc_info.value).lower()


# ==============================================================================
# 10. Atomic Transaction Semantics Tests
# ==============================================================================


def test_transaction_rollback_when_audit_fails(
    client,
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    auth_headers,
    db_session,
):
    """40. Critical business operation rolls back completely if audit write fails."""
    dept = create_department(name="Aud Rollback Dept", code="TEST_AUD_RBD")
    user = create_user(email="aud_rollback_stu@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user, department=dept, roll_number="AUD_STU_RB")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Aud Rollback Cat", code="TEST_AUD_RBC")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    payload = {
        "academic_year_id": str(ay.id),
        "semester_id": str(sem.id),
        "category_id": str(cat.id),
        "title": "Will Rollback Title",
        "description": "Will Rollback Description",
    }

    # Simulate unexpected failure during audit generation
    with patch("app.api.submissions.create_audit_log", side_effect=RuntimeError("Audit system down")):
        with pytest.raises(RuntimeError):
            client.post("/submissions", json=payload, headers=auth_headers(user))

    # Verify that the submission was NOT committed to the database
    sub = db_session.execute(
        select(Submission).where(Submission.title == "Will Rollback Title")
    ).scalar_one_or_none()
    assert sub is None


# ==============================================================================
# 11. Security Redaction Tests
# ==============================================================================


def test_sanitize_value_redacts_sensitive_keys():
    """41. sanitize_value redacts passwords, tokens, secrets, credentials, and API keys."""
    raw_data = {
        "user_email": "test@example.com",
        "password": "CleartextPassword123",
        "jwt_token": "eyJhbGciOi...",
        "access_token": "secret_access_token",
        "aws_secret": "my-aws-secret-key",
        "api_key": "some-api-key",
        "nested": {
            "credentials": {"secret_code": 1234},
            "safe_field": "safe_value",
        },
    }
    cleaned = sanitize_value(raw_data)
    assert cleaned["user_email"] == "test@example.com"
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["jwt_token"] == "[REDACTED]"
    assert cleaned["access_token"] == "[REDACTED]"
    assert cleaned["aws_secret"] == "[REDACTED]"
    assert cleaned["api_key"] == "[REDACTED]"
    assert cleaned["nested"]["credentials"] == "[REDACTED]"
    assert cleaned["nested"]["safe_field"] == "safe_value"


def test_sanitize_value_redacts_presigned_urls():
    """42. sanitize_value redacts AWS S3 presigned URL strings."""
    url = "https://minio.internal/bucket/doc.pdf?AWSAccessKeyId=KEY&X-Amz-Signature=SIG"
    cleaned = sanitize_value(url)
    assert cleaned == "[PRESIGNED URL REDACTED]"


# ==============================================================================
# 12. Filtering & Pagination Tests
# ==============================================================================


def test_audit_logs_action_filter(client, create_user, auth_headers, db_session):
    """43. Filter audit logs by action."""
    admin = create_user(email="aud_filt_act@test.cddp.internal", role=UserRole.ADMIN.value)
    log1 = AuditLog(action="ACTION_A", resource_type="USER", result="SUCCESS")
    log2 = AuditLog(action="ACTION_B", resource_type="USER", result="SUCCESS")
    db_session.add_all([log1, log2])
    db_session.commit()

    res = client.get("/audit-logs?action=ACTION_A", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    assert all(item["action"] == "ACTION_A" for item in data["items"])


def test_audit_logs_resource_type_filter(client, create_user, auth_headers, db_session):
    """44. Filter audit logs by resource_type."""
    admin = create_user(email="aud_filt_res@test.cddp.internal", role=UserRole.ADMIN.value)
    log1 = AuditLog(action="TEST_ACTION", resource_type="DEPARTMENT", result="SUCCESS")
    log2 = AuditLog(action="TEST_ACTION", resource_type="SEMESTER", result="SUCCESS")
    db_session.add_all([log1, log2])
    db_session.commit()

    res = client.get("/audit-logs?resource_type=DEPARTMENT", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    assert all(item["resource_type"] == "DEPARTMENT" for item in data["items"])


def test_audit_logs_actor_filter(client, create_user, auth_headers, db_session):
    """45. Filter audit logs by actor_user_id."""
    admin = create_user(email="aud_filt_actor@test.cddp.internal", role=UserRole.ADMIN.value)
    user_x = create_user(email="aud_user_x@test.cddp.internal", role=UserRole.STUDENT.value)
    log1 = AuditLog(action="ACTION_X", resource_type="USER", actor_user_id=user_x.id, result="SUCCESS")
    log2 = AuditLog(action="ACTION_Y", resource_type="USER", actor_user_id=admin.id, result="SUCCESS")
    db_session.add_all([log1, log2])
    db_session.commit()

    res = client.get(f"/audit-logs?actor_user_id={user_x.id}", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    assert all(item["actor_user_id"] == str(user_x.id) for item in data["items"])


def test_audit_logs_result_filter(client, create_user, auth_headers, db_session):
    """46. Filter audit logs by result (SUCCESS / FAILURE)."""
    admin = create_user(email="aud_filt_reslt@test.cddp.internal", role=UserRole.ADMIN.value)
    log1 = AuditLog(action="AUTH_TRY", resource_type="USER", result="SUCCESS")
    log2 = AuditLog(action="AUTH_TRY", resource_type="USER", result="FAILURE")
    db_session.add_all([log1, log2])
    db_session.commit()

    res = client.get("/audit-logs?result=FAILURE", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    assert all(item["result"] == "FAILURE" for item in data["items"])


def test_audit_logs_date_range_filter(client, create_user, auth_headers, db_session):
    """47. Filter audit logs by date range."""
    admin = create_user(email="aud_filt_dates@test.cddp.internal", role=UserRole.ADMIN.value)
    now = datetime.now(timezone.utc)
    log_past = AuditLog(action="PAST_ACT", resource_type="USER", timestamp=now - timedelta(days=5), result="SUCCESS")
    log_recent = AuditLog(action="RECENT_ACT", resource_type="USER", timestamp=now, result="SUCCESS")
    db_session.add_all([log_past, log_recent])
    db_session.commit()

    start_date_str = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = client.get("/audit-logs", params={"start_date": start_date_str}, headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    actions = [item["action"] for item in data["items"]]
    assert "RECENT_ACT" in actions
    assert "PAST_ACT" not in actions


def test_audit_logs_pagination_and_newest_first(client, create_user, auth_headers, db_session):
    """48. Audit logs are returned newest-first with pagination support."""
    admin = create_user(email="aud_pag_test@test.cddp.internal", role=UserRole.ADMIN.value)
    now = datetime.now(timezone.utc)
    for i in range(5):
        db_session.add(
            AuditLog(
                action=f"PAGE_ACTION_{i}",
                resource_type="USER",
                timestamp=now + timedelta(seconds=i),
                result="SUCCESS",
            )
        )
    db_session.commit()

    res = client.get("/audit-logs?page=1&page_size=2", headers=auth_headers(admin))
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["total"] >= 5
    assert data["total_pages"] >= 3

    # Check newest-first order
    first_time = datetime.fromisoformat(data["items"][0]["timestamp"])
    second_time = datetime.fromisoformat(data["items"][1]["timestamp"])
    assert first_time >= second_time
