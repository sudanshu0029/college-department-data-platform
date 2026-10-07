import io
import uuid
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.core.storage import StorageService, get_storage_service
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import UserRole


# Helper fixture to setup a standard student submission context
@pytest.fixture
def submission_setup(
    create_user,
    create_department,
    create_student_profile,
    create_academic_year,
    create_semester,
    create_category,
    enable_category_for_academic_year,
    create_submission,
):
    dept = create_department(name="CS Dept", code="TEST_CS_DOCS")
    user = create_user(email="doc_student@test.cddp.internal", role=UserRole.STUDENT.value)
    student = create_student_profile(user=user, department=dept, roll_number="DOC_001")
    ay = create_academic_year(department_id=dept.id, name="2027-28")
    sem = create_semester(academic_year_id=ay.id, code="ODD")
    cat = create_category(name="Doc Cat", code="TEST_DOC_CAT")
    enable_category_for_academic_year(academic_year_id=ay.id, category_id=cat.id)

    submission = create_submission(
        student_id=student.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        category_id=cat.id,
        title="Hackathon Certificate Submission",
        status=SubmissionStatus.DRAFT.value,
    )

    return {
        "dept": dept,
        "user": user,
        "student": student,
        "ay": ay,
        "sem": sem,
        "cat": cat,
        "submission": submission,
    }


# ==============================================================================
# 1. Upload Tests (1-9)
# ==============================================================================


def test_student_can_upload_pdf(client, auth_headers, submission_setup, mock_s3_storage):
    """1. Student can upload valid PDF -> HTTP 201."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 test document content representing a certificate"
    files = {"file": ("certificate.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["submission_id"] == str(sub.id)
    assert data["original_filename"] == "certificate.pdf"
    assert data["mime_type"] == "application/pdf"
    assert data["file_size"] == len(pdf_bytes)
    assert "sha256_hash" in data
    assert "id" in data
    # Ensure S3 object exists
    assert mock_s3_storage.check_object_exists(f"submissions/{sub.id}/documents/{data['id']}")


def test_student_can_upload_png(client, auth_headers, submission_setup, mock_s3_storage):
    """2. Student can upload valid PNG -> HTTP 201."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + b"image_payload"
    files = {"file": ("screenshot.png", io.BytesIO(png_bytes), "image/png")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["mime_type"] == "image/png"
    assert data["original_filename"] == "screenshot.png"


def test_student_can_upload_jpeg(client, auth_headers, submission_setup, mock_s3_storage):
    """3. Student can upload valid JPEG -> HTTP 201."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"photo_payload"
    files = {"file": ("award.jpg", io.BytesIO(jpeg_bytes), "image/jpeg")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["mime_type"] == "image/jpeg"
    assert data["original_filename"] == "award.jpg"


def test_student_cannot_upload_unsupported_mime_type(client, auth_headers, submission_setup):
    """4. Unsupported MIME type rejected -> HTTP 400."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    txt_bytes = b"echo 'malicious script'"
    files = {"file": ("script.sh", io.BytesIO(txt_bytes), "application/x-sh")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 400
    assert "Unsupported MIME type" in response.json()["detail"]


def test_magic_byte_mismatch_rejected(client, auth_headers, submission_setup):
    """5. Magic-byte mismatch rejected -> HTTP 400."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    # Declares application/pdf but bytes are PNG
    spoofed_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00"
    files = {"file": ("fake.pdf", io.BytesIO(spoofed_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 400
    assert "magic bytes" in response.json()["detail"].lower()


def test_file_larger_than_10mb_rejected(client, auth_headers, submission_setup):
    """6. File larger than 10 MB rejected -> HTTP 413."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    # 10 MB + 100 bytes starting with PDF header
    oversized_bytes = b"%PDF-1.4 " + (b"A" * (10 * 1024 * 1024 + 100))
    files = {"file": ("large.pdf", io.BytesIO(oversized_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 413
    assert "exceeds" in response.json()["detail"]


def test_empty_file_rejected(client, auth_headers, submission_setup):
    """7. Empty file (0 bytes) rejected -> HTTP 400."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    files = {"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_duplicate_sha256_for_same_submission_returns_409(client, auth_headers, submission_setup):
    """8. Duplicate SHA-256 for same submission returns 409 Conflict."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 identical certificate document content"
    files1 = {"file": ("cert1.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    res1 = client.post(
        f"/submissions/{sub.id}/documents",
        files=files1,
        headers=auth_headers(user),
    )
    assert res1.status_code == 201

    # Second upload with same bytes
    files2 = {"file": ("cert1_renamed.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res2 = client.post(
        f"/submissions/{sub.id}/documents",
        files=files2,
        headers=auth_headers(user),
    )
    assert res2.status_code == 409
    assert "identical content" in res2.json()["detail"]


def test_same_file_can_be_uploaded_to_different_submissions(
    client, auth_headers, submission_setup, create_submission
):
    """9. Same file can be uploaded to different submissions -> HTTP 201 each."""
    sub1 = submission_setup["submission"]
    user = submission_setup["user"]
    student = submission_setup["student"]

    sub2 = create_submission(
        student_id=student.id,
        academic_year_id=submission_setup["ay"].id,
        semester_id=submission_setup["sem"].id,
        category_id=submission_setup["cat"].id,
        title="Second Submission",
        status=SubmissionStatus.DRAFT.value,
    )

    pdf_bytes = b"%PDF-1.4 shared content allowed across submissions"

    res1 = client.post(
        f"/submissions/{sub1.id}/documents",
        files={"file": ("shared.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=auth_headers(user),
    )
    assert res1.status_code == 201

    res2 = client.post(
        f"/submissions/{sub2.id}/documents",
        files={"file": ("shared.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=auth_headers(user),
    )
    assert res2.status_code == 201


# ==============================================================================
# 2. Ownership & IDOR Tests (10-13)
# ==============================================================================


def test_student_cannot_upload_to_another_student_submission(
    client, auth_headers, submission_setup, create_user, create_student_profile
):
    """10. Student cannot upload to another student's submission -> HTTP 404."""
    sub = submission_setup["submission"]

    # Student 2
    user2 = create_user(email="other_student@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_002")

    pdf_bytes = b"%PDF-1.4 certificate data"
    files = {"file": ("cert.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user2),
    )
    assert response.status_code == 404


def test_student_cannot_list_another_student_documents(
    client, auth_headers, submission_setup, create_user, create_student_profile, create_submission_document
):
    """11. Student cannot list another student's documents -> HTTP 404."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    create_submission_document(submission=sub, user=user)

    user2 = create_user(email="other_stu_list@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_003")

    response = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(user2),
    )
    assert response.status_code == 404


def test_student_cannot_download_another_student_document(
    client, auth_headers, submission_setup, create_user, create_student_profile, create_submission_document
):
    """12. Student cannot download another student's document -> HTTP 404."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    user2 = create_user(email="other_stu_dl@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_004")

    response = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user2),
    )
    assert response.status_code == 404


def test_student_cannot_delete_another_student_document(
    client, auth_headers, submission_setup, create_user, create_student_profile, create_submission_document
):
    """13. Student cannot delete another student's document -> HTTP 404."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    user2 = create_user(email="other_stu_del@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_005")

    response = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user2),
    )
    assert response.status_code == 404


# ==============================================================================
# 3. Reviewer & Department Isolation Tests (14-19)
# ==============================================================================


def test_faculty_can_list_department_documents(
    client, auth_headers, submission_setup, create_user, create_faculty_profile, create_submission_document
):
    """14. Faculty can list department documents -> HTTP 200."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    fac_user = create_user(email="fac_dept@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=submission_setup["dept"], employee_id="FAC_D1")

    response = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(fac_user),
    )
    assert response.status_code == 200
    docs = response.json()
    assert len(docs) == 1
    assert docs[0]["id"] == str(doc.id)


def test_faculty_can_download_department_documents(
    client, auth_headers, submission_setup, create_user, create_faculty_profile, create_submission_document
):
    """15. Faculty can download department documents -> HTTP 200."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    fac_user = create_user(email="fac_dl@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac_user, department=submission_setup["dept"], employee_id="FAC_D2")

    response = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(fac_user),
    )
    assert response.status_code == 200
    data = response.json()
    assert "download_url" in data
    assert data["expires_in"] == 900


def test_faculty_cannot_access_another_department(
    client, auth_headers, submission_setup, create_user, create_department, create_faculty_profile, create_submission_document
):
    """16. Faculty cannot access another department's documents -> HTTP 404."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    # Faculty in Department 2
    dept2 = create_department(name="ECE Dept", code="TEST_ECE_DOCS")
    fac2_user = create_user(email="fac_ece@test.cddp.internal", role=UserRole.FACULTY.value)
    create_faculty_profile(user=fac2_user, department=dept2, employee_id="FAC_ECE1")

    # Cannot list
    res_list = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(fac2_user),
    )
    assert res_list.status_code == 404

    # Cannot download
    res_dl = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(fac2_user),
    )
    assert res_dl.status_code == 404


def test_hod_can_access_department_documents(
    client, auth_headers, submission_setup, create_user, create_faculty_profile, create_submission_document
):
    """17. HOD can access department documents -> HTTP 200."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    hod_user = create_user(email="hod_dept@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod_user, department=submission_setup["dept"], employee_id="HOD_D1")

    res_list = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(hod_user),
    )
    assert res_list.status_code == 200

    res_dl = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(hod_user),
    )
    assert res_dl.status_code == 200


def test_hod_cannot_access_another_department(
    client, auth_headers, submission_setup, create_user, create_department, create_faculty_profile, create_submission_document
):
    """18. HOD cannot access another department's documents -> HTTP 404."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    dept2 = create_department(name="Mech Dept", code="TEST_MECH_DOCS")
    hod2_user = create_user(email="hod_mech@test.cddp.internal", role=UserRole.HOD.value)
    create_faculty_profile(user=hod2_user, department=dept2, employee_id="HOD_M1")

    res_list = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(hod2_user),
    )
    assert res_list.status_code == 404

    res_dl = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(hod2_user),
    )
    assert res_dl.status_code == 404


def test_admin_can_access_globally(
    client, auth_headers, submission_setup, create_user, create_submission_document
):
    """19. Admin can access documents globally -> HTTP 200."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    admin_user = create_user(email="admin_doc@test.cddp.internal", role=UserRole.ADMIN.value)

    res_list = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(admin_user),
    )
    assert res_list.status_code == 200

    res_dl = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(admin_user),
    )
    assert res_dl.status_code == 200


# ==============================================================================
# 4. Submission Lifecycle & Immutability Tests (20-27)
# ==============================================================================


def test_upload_allowed_for_draft(client, auth_headers, submission_setup):
    """20. Upload allowed for DRAFT -> HTTP 201."""
    sub = submission_setup["submission"]
    assert sub.status == SubmissionStatus.DRAFT.value

    files = {"file": ("cert.pdf", io.BytesIO(b"%PDF-1.4 draft upload"), "application/pdf")}
    res = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(submission_setup["user"]),
    )
    assert res.status_code == 201


def test_upload_allowed_for_rejected(client, db_session, auth_headers, submission_setup):
    """21. Upload allowed for REJECTED -> HTTP 201."""
    sub = submission_setup["submission"]
    from datetime import datetime, timezone
    sub.status = SubmissionStatus.REJECTED.value
    sub.rejection_reason = "Please upload a clearer copy of your certificate."
    sub.rejected_at = datetime.now(timezone.utc)
    db_session.commit()

    files = {"file": ("cert_fixed.pdf", io.BytesIO(b"%PDF-1.4 fixed certificate"), "application/pdf")}
    res = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(submission_setup["user"]),
    )
    assert res.status_code == 201


def test_upload_blocked_for_pending_review(client, db_session, auth_headers, submission_setup):
    """22. Upload blocked for PENDING_REVIEW -> HTTP 423 Locked."""
    sub = submission_setup["submission"]
    sub.status = SubmissionStatus.PENDING_REVIEW.value
    db_session.commit()

    files = {"file": ("cert.pdf", io.BytesIO(b"%PDF-1.4 pending upload"), "application/pdf")}
    res = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(submission_setup["user"]),
    )
    assert res.status_code == 423
    assert "locked" in res.json()["detail"].lower()


def test_upload_blocked_for_approved(client, db_session, auth_headers, submission_setup):
    """23. Upload blocked for APPROVED -> HTTP 423 Locked."""
    sub = submission_setup["submission"]
    sub.status = SubmissionStatus.APPROVED.value
    from datetime import datetime, timezone
    sub.approved_at = datetime.now(timezone.utc)
    db_session.commit()

    files = {"file": ("cert.pdf", io.BytesIO(b"%PDF-1.4 approved upload"), "application/pdf")}
    res = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(submission_setup["user"]),
    )
    assert res.status_code == 423
    assert "immutable" in res.json()["detail"].lower()


def test_delete_allowed_for_draft(client, auth_headers, submission_setup, create_submission_document, mock_s3_storage):
    """24. Delete allowed for DRAFT -> HTTP 204."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    res = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user),
    )
    assert res.status_code == 204
    # Ensure deleted from S3 as well
    assert not mock_s3_storage.check_object_exists(doc.object_key)


def test_delete_allowed_for_rejected(client, db_session, auth_headers, submission_setup, create_submission_document):
    """25. Delete allowed for REJECTED -> HTTP 204."""
    sub = submission_setup["submission"]
    from datetime import datetime, timezone
    sub.status = SubmissionStatus.REJECTED.value
    sub.rejection_reason = "Certificate invalid."
    sub.rejected_at = datetime.now(timezone.utc)
    db_session.commit()

    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    res = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user),
    )
    assert res.status_code == 204


def test_delete_blocked_for_pending_review(client, db_session, auth_headers, submission_setup, create_submission_document):
    """26. Delete blocked for PENDING_REVIEW -> HTTP 423 Locked."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    sub.status = SubmissionStatus.PENDING_REVIEW.value
    db_session.commit()

    res = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user),
    )
    assert res.status_code == 423
    assert "locked" in res.json()["detail"].lower()


def test_delete_blocked_for_approved(client, db_session, auth_headers, submission_setup, create_submission_document):
    """27. Delete blocked for APPROVED -> HTTP 423 Locked."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    from datetime import datetime, timezone
    sub.status = SubmissionStatus.APPROVED.value
    sub.approved_at = datetime.now(timezone.utc)
    db_session.commit()

    res = client.delete(
        f"/submission-documents/{doc.id}",
        headers=auth_headers(user),
    )
    assert res.status_code == 423
    assert "immutable" in res.json()["detail"].lower()


# ==============================================================================
# 5. Download & Presigned URL Tests (28-30)
# ==============================================================================


def test_download_endpoint_returns_signed_url(client, auth_headers, submission_setup, create_submission_document):
    """28. Download endpoint returns signed URL -> HTTP 200."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    res = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user),
    )
    assert res.status_code == 200
    data = res.json()
    assert "download_url" in data
    assert data["download_url"].startswith("http")


def test_signed_url_expiration_is_15_minutes(client, auth_headers, submission_setup, create_submission_document):
    """29. Signed URL expiration is 15 minutes (900 seconds)."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    res = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user),
    )
    assert res.status_code == 200
    data = res.json()
    assert data["expires_in"] == 900
    # Signature v4 presigned URLs encode X-Amz-Expires=900
    assert "X-Amz-Expires=900" in data["download_url"] or "Expires=" in data["download_url"]


def test_bucket_object_not_publicly_accessible(client, auth_headers, submission_setup, create_submission_document):
    """30. Bucket/object is not publicly accessible (requires authenticated download)."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    # 1. Anonymous access is rejected
    res_anon = client.get(f"/submission-documents/{doc.id}/download")
    assert res_anon.status_code == 401

    # 2. Metadata responses never expose public or internal S3 URLs
    res_list = client.get(
        f"/submissions/{sub.id}/documents",
        headers=auth_headers(user),
    )
    assert res_list.status_code == 200
    doc_meta = res_list.json()[0]
    assert "s3" not in doc_meta
    assert "url" not in doc_meta
    assert "download_url" not in doc_meta


# ==============================================================================
# 6. Security Tests (31-35)
# ==============================================================================


def test_path_traversal_filename_sanitized(client, auth_headers, submission_setup):
    """31. Path traversal filename safely sanitized."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 path traversal test"
    traversal_filename = "../../../../etc/passwd.pdf"
    files = {"file": (traversal_filename, io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    data = response.json()
    # The filename must be sanitized to exclude directory traversal components
    assert ".." not in data["original_filename"]
    assert "/" not in data["original_filename"]
    assert "\\" not in data["original_filename"]
    assert data["original_filename"] == "passwd.pdf"


def test_client_cannot_specify_object_key(client, auth_headers, submission_setup, db_session):
    """32. Client cannot specify object key."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 object key injection test"
    files = {"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    data = {"object_key": "custom/injected/evil_key.pdf"}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        data=data,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    doc_id = response.json()["id"]

    # Verify actual object key in DB follows server-controlled format
    db_doc = db_session.execute(
        select(SubmissionDocument).where(SubmissionDocument.id == doc_id)
    ).scalar_one()
    assert db_doc.object_key == f"submissions/{sub.id}/documents/{doc_id}"
    assert "custom/injected" not in db_doc.object_key


def test_client_cannot_specify_student_id(
    client, auth_headers, submission_setup, create_user, create_student_profile, db_session
):
    """33. Client cannot specify student_id / uploader."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    other_user = create_user(email="other_stu_spoof@test.cddp.internal", role=UserRole.STUDENT.value)
    other_student = create_student_profile(
        user=other_user, department=submission_setup["dept"], roll_number="DOC_SPOOF"
    )

    pdf_bytes = b"%PDF-1.4 spoofing test"
    files = {"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    data = {"student_id": str(other_student.id), "uploaded_by": str(other_user.id)}

    response = client.post(
        f"/submissions/{sub.id}/documents",
        files=files,
        data=data,
        headers=auth_headers(user),
    )
    assert response.status_code == 201
    doc_id = response.json()["id"]

    db_doc = db_session.execute(
        select(SubmissionDocument).where(SubmissionDocument.id == doc_id)
    ).scalar_one()
    # Server-derived uploader is strictly current_user
    assert db_doc.uploaded_by == user.id


def test_client_cannot_specify_arbitrary_submission_ownership(
    client, auth_headers, submission_setup, create_user, create_student_profile, create_submission
):
    """34. Client cannot specify arbitrary submission ownership."""
    # Another student's submission
    user2 = create_user(email="owner2@test.cddp.internal", role=UserRole.STUDENT.value)
    stu2 = create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_008")
    sub2 = create_submission(
        student_id=stu2.id,
        academic_year_id=submission_setup["ay"].id,
        semester_id=submission_setup["sem"].id,
        category_id=submission_setup["cat"].id,
        title="Owner 2 Submission",
        status=SubmissionStatus.DRAFT.value,
    )

    # Student 1 attempts to upload to Student 2's submission
    pdf_bytes = b"%PDF-1.4 unauthorized target"
    files = {"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post(
        f"/submissions/{sub2.id}/documents",
        files=files,
        headers=auth_headers(submission_setup["user"]),
    )
    assert response.status_code == 404


def test_unauthorized_download_does_not_reveal_existence(
    client, auth_headers, submission_setup, create_user, create_student_profile, create_submission_document
):
    """35. Unauthorized download does not reveal whether object exists (both return 404)."""
    sub = submission_setup["submission"]
    doc = create_submission_document(submission=sub, user=submission_setup["user"])

    # Unauthorized student
    user2 = create_user(email="unauth_dl@test.cddp.internal", role=UserRole.STUDENT.value)
    create_student_profile(user=user2, department=submission_setup["dept"], roll_number="DOC_009")

    # Access real doc from another student -> 404
    res_real = client.get(
        f"/submission-documents/{doc.id}/download",
        headers=auth_headers(user2),
    )
    # Access completely random UUID -> 404
    res_fake = client.get(
        f"/submission-documents/{uuid.uuid4()}/download",
        headers=auth_headers(user2),
    )

    assert res_real.status_code == 404
    assert res_fake.status_code == 404
    assert res_real.json() == res_fake.json()


# ==============================================================================
# 7. Failure Handling & Transaction Safety Tests (36-38)
# ==============================================================================


def test_db_failure_after_upload_triggers_cleanup(
    client, auth_headers, submission_setup, mock_s3_storage
):
    """36. DB failure after object upload triggers compensating object cleanup."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 database failure compensating cleanup test"
    files = {"file": ("cert.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    # Simulate DB commit failure
    with patch("sqlalchemy.orm.Session.commit", side_effect=RuntimeError("Simulated DB error")):
        response = client.post(
            f"/submissions/{sub.id}/documents",
            files=files,
            headers=auth_headers(user),
        )
        assert response.status_code == 500

    # Ensure no objects were left behind in mock S3
    # Check that any uploaded object was cleaned up
    all_objects = mock_s3_storage._client.list_objects_v2(
        Bucket=mock_s3_storage.bucket_name
    ).get("Contents", [])
    assert len(all_objects) == 0


def test_storage_failure_does_not_create_db_metadata(
    client, auth_headers, submission_setup, db_session
):
    """37. Storage failure does not create DB metadata."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]

    pdf_bytes = b"%PDF-1.4 storage failure test"
    files = {"file": ("cert.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    with patch.object(StorageService, "upload_file", side_effect=RuntimeError("MinIO connection down")):
        response = client.post(
            f"/submissions/{sub.id}/documents",
            files=files,
            headers=auth_headers(user),
        )
        assert response.status_code == 500

    # Verify no documents inserted in DB
    docs = db_session.execute(
        select(SubmissionDocument).where(SubmissionDocument.submission_id == sub.id)
    ).scalars().all()
    assert len(docs) == 0


def test_delete_failure_does_not_silently_report_success(
    client, auth_headers, submission_setup, create_submission_document, db_session
):
    """38. Delete failure does not silently report success."""
    sub = submission_setup["submission"]
    user = submission_setup["user"]
    doc = create_submission_document(submission=sub, user=user)

    with patch.object(StorageService, "delete_file", side_effect=RuntimeError("MinIO deletion error")):
        response = client.delete(
            f"/submission-documents/{doc.id}",
            headers=auth_headers(user),
        )
        assert response.status_code == 500

    # Verify DB metadata was NOT deleted
    remaining_doc = db_session.execute(
        select(SubmissionDocument).where(SubmissionDocument.id == doc.id)
    ).scalar_one_or_none()
    assert remaining_doc is not None
