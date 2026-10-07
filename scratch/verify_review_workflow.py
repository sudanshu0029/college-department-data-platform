import io
import os
import sys
import uuid
import requests

# Ensure backend package is in python search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.core.database import SessionLocal
from app.models.submission import Submission as SubmissionModel
from app.models.submission_document import SubmissionDocument as SubDocModel
from app.core.storage import StorageService

API_BASE = "http://127.0.0.1:8000"
FE_BASE = "http://localhost:3000"

print("--- 1. Testing Frontend Static / SSR Routes for Review Queue ---")
res = requests.get(f"{FE_BASE}/dashboard/review")
assert res.status_code == 200, f"Route /dashboard/review failed with {res.status_code}"
print("✓ Frontend route /dashboard/review returned 200 OK")

print("\n--- 2. Authenticating as CSE Faculty (Dr. Grace Hopper) & HOD (Dr. Alan Turing) ---")
# 1. Faculty Login
fac_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dr.grace.hopper@cddp.edu", "password": "DevPassword123!"},
)
assert fac_res.status_code == 200, f"Faculty login failed: {fac_res.text}"
fac_token = fac_res.json()["access_token"]
fac_headers = {"Authorization": f"Bearer {fac_token}"}
print("✓ Faculty (Grace Hopper) authenticated successfully")

fac_me = requests.get(f"{API_BASE}/auth/me", headers=fac_headers).json()
assert fac_me["role"] == "FACULTY"
print(f"✓ Role confirmed: {fac_me['email']} (Role: {fac_me['role']})")

# 2. HOD Login
hod_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dr.alan.turing@cddp.edu", "password": "DevPassword123!"},
)
assert hod_res.status_code == 200, f"HOD login failed: {hod_res.text}"
hod_token = hod_res.json()["access_token"]
hod_headers = {"Authorization": f"Bearer {hod_token}"}
print("✓ HOD (Alan Turing) authenticated successfully")

hod_me = requests.get(f"{API_BASE}/auth/me", headers=hod_headers).json()
assert hod_me["role"] == "HOD"
print(f"✓ Role confirmed: {hod_me['email']} (Role: {hod_me['role']})")

print("\n--- 3. Testing Access to /submissions/review ---")
fac_queue_res = requests.get(f"{API_BASE}/submissions/review", headers=fac_headers)
assert fac_queue_res.status_code == 200, f"Faculty review queue failed: {fac_queue_res.text}"
fac_queue = fac_queue_res.json()
print(f"✓ Faculty review queue returned {len(fac_queue)} submissions for review")

hod_queue_res = requests.get(f"{API_BASE}/submissions/review", headers=hod_headers)
assert hod_queue_res.status_code == 200, f"HOD review queue failed: {hod_queue_res.text}"
hod_queue = hod_queue_res.json()
print(f"✓ HOD review queue returned {len(hod_queue)} submissions for review")

print("\n--- 4. Creating Transient Submissions by Alice (Student) for Live Review Flow ---")
alice_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dev.alice.smith@cddp.edu", "password": "DevPassword123!"},
)
assert alice_res.status_code == 200
alice_token = alice_res.json()["access_token"]
alice_headers = {"Authorization": f"Bearer {alice_token}"}

ay_list = requests.get(f"{API_BASE}/academic-years", headers=alice_headers).json()
ay_id = ay_list[0]["id"]
sem_list = requests.get(f"{API_BASE}/academic-years/{ay_id}/semesters", headers=alice_headers).json()
sem_id = sem_list[0]["id"]
cat_list = requests.get(f"{API_BASE}/academic-years/{ay_id}/categories", headers=alice_headers).json()
cat_id = cat_list[0]["category_id"]

# Submission A: For Approval testing
sub_a_res = requests.post(
    f"{API_BASE}/submissions",
    json={
        "title": "Edge AI Inference Acceleration on FPGA",
        "description": "Hardware accelerated CNN architecture verification.",
        "academic_year_id": ay_id,
        "semester_id": sem_id,
        "category_id": cat_id,
    },
    headers=alice_headers,
)
assert sub_a_res.status_code == 201
sub_a = sub_a_res.json()
sub_a_id = sub_a["id"]

# Upload PDF doc to Submission A
fake_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
doc_a_res = requests.post(
    f"{API_BASE}/submissions/{sub_a_id}/documents",
    headers=alice_headers,
    files={"file": ("fpga_paper.pdf", io.BytesIO(fake_pdf), "application/pdf")},
)
assert doc_a_res.status_code == 201
doc_a_id = doc_a_res.json()["id"]

# Submit A for review
submit_a = requests.post(f"{API_BASE}/submissions/{sub_a_id}/submit", headers=alice_headers)
assert submit_a.status_code == 200
assert submit_a.json()["status"] == "PENDING_REVIEW"
print(f"✓ Submission A created and submitted for review: ID {sub_a_id}")

# Verify frontend review detail route responds 200
fe_detail = requests.get(f"{FE_BASE}/dashboard/review/{sub_a_id}")
assert fe_detail.status_code == 200
print(f"✓ Frontend detail route /dashboard/review/{sub_a_id} returned 200 OK")

print("\n--- 5. Faculty Inspects Evidence & Approves Submission A ---")
# Faculty inspects details
detail_res = requests.get(f"{API_BASE}/submissions/{sub_a_id}", headers=fac_headers)
assert detail_res.status_code == 200
sub_details = detail_res.json()
assert sub_details["status"] == "PENDING_REVIEW"

# Faculty inspects documents
docs_res = requests.get(f"{API_BASE}/submissions/{sub_a_id}/documents", headers=fac_headers)
assert docs_res.status_code == 200
docs = docs_res.json()
assert len(docs) == 1
assert docs[0]["id"] == doc_a_id
print(f"✓ Faculty verified attached document: {docs[0]['original_filename']}")

# Faculty downloads document presigned URL
dl_res = requests.get(f"{API_BASE}/submission-documents/{doc_a_id}/download", headers=fac_headers)
assert dl_res.status_code == 200
assert "download_url" in dl_res.json()
print("✓ Faculty generated secure presigned download URL for evidence")

# Faculty approves Submission A
approve_res = requests.post(f"{API_BASE}/submissions/{sub_a_id}/approve", headers=fac_headers)
assert approve_res.status_code == 200
approved_sub = approve_res.json()
assert approved_sub["status"] == "APPROVED"
assert approved_sub["approved_at"] is not None
print(f"✓ Faculty successfully approved Submission A (Status: APPROVED)")

# Verify Submission A is now immutable (attempting to approve or reject again returns 409)
re_approve = requests.post(f"{API_BASE}/submissions/{sub_a_id}/approve", headers=fac_headers)
assert re_approve.status_code == 409, f"Expected 409, got {re_approve.status_code}"
re_reject = requests.post(
    f"{API_BASE}/submissions/{sub_a_id}/reject",
    json={"reason": "Attempting reject after approval."},
    headers=fac_headers,
)
assert re_reject.status_code == 409, f"Expected 409, got {re_reject.status_code}"
print("✓ Approved submission is strictly immutable (re-approval / re-rejection rejected with 409)")

print("\n--- 6. Rejection Workflow Testing (Submission B) ---")
# Submission B: For Rejection testing
sub_b_res = requests.post(
    f"{API_BASE}/submissions",
    json={
        "title": "Quantum Computing Simulation Draft",
        "description": "Simulation scripts for Qiskit circuit optimization.",
        "academic_year_id": ay_id,
        "semester_id": sem_id,
        "category_id": cat_id,
    },
    headers=alice_headers,
)
assert sub_b_res.status_code == 201
sub_b_id = sub_b_res.json()["id"]

# Submit B for review
submit_b = requests.post(f"{API_BASE}/submissions/{sub_b_id}/submit", headers=alice_headers)
assert submit_b.status_code == 200
assert submit_b.json()["status"] == "PENDING_REVIEW"
print(f"✓ Submission B created and submitted for review: ID {sub_b_id}")

# Faculty rejects Submission B with a reason >= 10 chars
rejection_reason_text = "The uploaded simulation report lacks official faculty advisor endorsement."
reject_res = requests.post(
    f"{API_BASE}/submissions/{sub_b_id}/reject",
    json={"reason": rejection_reason_text},
    headers=fac_headers,
)
assert reject_res.status_code == 200
rejected_sub = reject_res.json()
assert rejected_sub["status"] == "REJECTED"
assert rejected_sub["rejection_reason"] == rejection_reason_text
print(f"✓ Faculty successfully rejected Submission B (Status: REJECTED)")

# Verify Student Alice sees the rejection reason
alice_view_b = requests.get(f"{API_BASE}/submissions/{sub_b_id}", headers=alice_headers).json()
assert alice_view_b["status"] == "REJECTED"
assert alice_view_b["rejection_reason"] == rejection_reason_text
print(f"✓ Student Alice sees persisted rejection reason: '{alice_view_b['rejection_reason']}'")

# Student Alice can edit and resubmit
alice_edit_b = requests.patch(
    f"{API_BASE}/submissions/{sub_b_id}",
    json={"description": "Updated simulation scripts with advisor signature."},
    headers=alice_headers,
)
assert alice_edit_b.status_code == 200

alice_resubmit_b = requests.post(f"{API_BASE}/submissions/{sub_b_id}/submit", headers=alice_headers)
assert alice_resubmit_b.status_code == 200
assert alice_resubmit_b.json()["status"] == "PENDING_REVIEW"
print("✓ Student Alice edited and resubmitted B (Status returned to PENDING_REVIEW)")

print("\n--- 7. Faculty Department Isolation Verification ---")
# ISE Faculty (Tim Berners)
ise_fac_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dr.tim.berners@cddp.edu", "password": "DevPassword123!"},
)
assert ise_fac_res.status_code == 200
ise_token = ise_fac_res.json()["access_token"]
ise_headers = {"Authorization": f"Bearer {ise_token}"}

# ISE faculty attempts to access CSE Submission A or B -> Expected 404
cross_dept_res = requests.get(f"{API_BASE}/submissions/{sub_a_id}", headers=ise_headers)
assert cross_dept_res.status_code == 404, f"Expected 404 cross-dept, got {cross_dept_res.status_code}"
print("✓ Cross-department submission access by faculty correctly rejected with HTTP 404 Not Found")

cross_dept_approve = requests.post(f"{API_BASE}/submissions/{sub_b_id}/approve", headers=ise_headers)
assert cross_dept_approve.status_code == 404, f"Expected 404 cross-dept approve, got {cross_dept_approve.status_code}"
print("✓ Cross-department approval attempt correctly rejected with HTTP 404 Not Found")

print("\n--- 8. Role Protection Verification ---")
# Student cannot access /submissions/review
student_review_res = requests.get(f"{API_BASE}/submissions/review", headers=alice_headers)
assert student_review_res.status_code == 403, f"Expected 403 for student review access, got {student_review_res.status_code}"
print("✓ Student access to /submissions/review correctly rejected with HTTP 403 Forbidden")

# Admin cannot access /submissions/review
admin_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dev.admin@cddp.edu", "password": "DevPassword123!"},
)
assert admin_res.status_code == 200
admin_token = admin_res.json()["access_token"]
admin_headers = {"Authorization": f"Bearer {admin_token}"}

admin_review_res = requests.get(f"{API_BASE}/submissions/review", headers=admin_headers)
assert admin_review_res.status_code == 403, f"Expected 403 for admin review access, got {admin_review_res.status_code}"
print("✓ Admin access to /submissions/review correctly rejected with HTTP 403 Forbidden")

print("\n--- 9. Cleaning Up Transient Verification Submissions ---")
db = SessionLocal()
try:
    storage = StorageService()
    for sid in [sub_a_id, sub_b_id]:
        docs = db.query(SubDocModel).filter(SubDocModel.submission_id == uuid.UUID(sid)).all()
        for d in docs:
            try:
                storage.delete_file(d.object_key)
            except Exception:
                pass
            db.delete(d)
        s = db.query(SubmissionModel).filter(SubmissionModel.id == uuid.UUID(sid)).first()
        if s:
            db.delete(s)
    db.commit()
    print("✓ Transient verification records safely cleaned up from DB and storage")
finally:
    db.close()

print("\n=======================================================")
print("ALL LIVE MANUAL END-TO-END VERIFICATIONS PASSED 100%!")
print("=======================================================")
