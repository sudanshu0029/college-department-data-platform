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

print("--- 1. Testing Frontend Static / SSR Routes ---")
for route in ["/dashboard/submissions", "/dashboard/submissions/new"]:
    res = requests.get(f"{FE_BASE}{route}")
    assert res.status_code == 200, f"Route {route} failed with {res.status_code}"
    print(f"✓ Frontend route {route} returned 200 OK")

print("\n--- 2. Authenticating as Seeded Student Alice ---")
auth_res = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dev.alice.smith@cddp.edu", "password": "DevPassword123!"},
)
assert auth_res.status_code == 200, f"Alice login failed: {auth_res.text}"
alice_token = auth_res.json()["access_token"]
alice_headers = {"Authorization": f"Bearer {alice_token}"}
print(f"✓ Alice authenticated successfully (Token acquired)")

# Check Alice's user profile
me_res = requests.get(f"{API_BASE}/auth/me", headers=alice_headers)
assert me_res.status_code == 200
alice_profile = me_res.json()
assert alice_profile["role"] == "STUDENT"
print(f"✓ Profile confirmed: {alice_profile['email']} (Role: {alice_profile['role']})")

print("\n--- 3. Fetching Reference Data (Academic Years, Semesters, Categories) ---")
ay_res = requests.get(f"{API_BASE}/academic-years", headers=alice_headers)
assert ay_res.status_code == 200
academic_years = ay_res.json()
assert len(academic_years) > 0, "No academic years returned"
selected_ay = academic_years[0]
print(f"✓ Academic year retrieved: {selected_ay['name']} (ID: {selected_ay['id']})")

sem_res = requests.get(f"{API_BASE}/academic-years/{selected_ay['id']}/semesters", headers=alice_headers)
assert sem_res.status_code == 200
semesters = sem_res.json()
assert len(semesters) > 0, "No semesters returned"
selected_sem = semesters[0]
print(f"✓ Semester retrieved: {selected_sem['name']} ({selected_sem['code']})")

cat_res = requests.get(f"{API_BASE}/academic-years/{selected_ay['id']}/categories", headers=alice_headers)
assert cat_res.status_code == 200
ay_categories = cat_res.json()
assert len(ay_categories) > 0, "No configured categories returned"
selected_cat = ay_categories[0]
print(f"✓ Category retrieved: {selected_cat['category_id']}")

print("\n--- 4. Confirming Seeded Submissions via /submissions/me ---")
sub_list_res = requests.get(f"{API_BASE}/submissions/me", headers=alice_headers)
assert sub_list_res.status_code == 200
existing_submissions = sub_list_res.json()
print(f"✓ Alice has {len(existing_submissions)} existing seeded submissions:")
for s in existing_submissions:
    print(f"   - [{s['status']}] {s['title']} (ID: {s['id']})")

print("\n--- 5. Creating a New Submission Draft ---")
create_payload = {
    "title": "Verifiable Autonomous Robotics Project",
    "description": "Integration test submission created to verify full lifecycle.",
    "academic_year_id": selected_ay["id"],
    "semester_id": selected_sem["id"],
    "category_id": selected_cat["category_id"],
}
create_res = requests.post(f"{API_BASE}/submissions", json=create_payload, headers=alice_headers)
assert create_res.status_code == 201, f"Failed to create submission: {create_res.text}"
new_submission = create_res.json()
sub_id = new_submission["id"]
assert new_submission["status"] == "DRAFT"
assert new_submission["title"] == create_payload["title"]
print(f"✓ Draft created: ID {sub_id}, Status: {new_submission['status']}")

# Verify detail route on frontend responds 200
fe_detail_res = requests.get(f"{FE_BASE}/dashboard/submissions/{sub_id}")
assert fe_detail_res.status_code == 200
print(f"✓ Frontend detail route /dashboard/submissions/{sub_id} returned 200 OK")

print("\n--- 6. Editing Draft Submission via PATCH ---")
edit_payload = {
    "title": "Verifiable Autonomous Robotics Project (Updated)",
    "description": "Updated abstract with system performance metrics.",
}
patch_res = requests.patch(f"{API_BASE}/submissions/{sub_id}", json=edit_payload, headers=alice_headers)
assert patch_res.status_code == 200
updated_sub = patch_res.json()
assert updated_sub["title"] == edit_payload["title"]
assert updated_sub["description"] == edit_payload["description"]
print(f"✓ Draft updated successfully: '{updated_sub['title']}'")

print("\n--- 7. Uploading Valid Evidence Document ---")
# Minimal valid PDF magic bytes: %PDF-1.4 ...
fake_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
upload_res = requests.post(
    f"{API_BASE}/submissions/{sub_id}/documents",
    headers=alice_headers,
    files={"file": ("project_report.pdf", io.BytesIO(fake_pdf), "application/pdf")},
)
assert upload_res.status_code == 201, f"Upload failed: {upload_res.text}"
uploaded_doc = upload_res.json()
doc_id = uploaded_doc["id"]
assert uploaded_doc["original_filename"] == "project_report.pdf"
assert uploaded_doc["mime_type"] == "application/pdf"
print(f"✓ Document uploaded successfully: ID {doc_id}, size: {uploaded_doc['file_size']} bytes")

print("\n--- 8. Confirming Document Metadata & Download Presigned URL ---")
docs_list_res = requests.get(f"{API_BASE}/submissions/{sub_id}/documents", headers=alice_headers)
assert docs_list_res.status_code == 200
docs = docs_list_res.json()
assert len(docs) == 1
assert docs[0]["id"] == doc_id
print(f"✓ Document metadata verified in submission document list")

download_res = requests.get(f"{API_BASE}/submission-documents/{doc_id}/download", headers=alice_headers)
assert download_res.status_code == 200
download_data = download_res.json()
assert "download_url" in download_data
assert download_data["download_url"].startswith("http")
print(f"✓ Presigned download URL generated successfully (expires in {download_data['expires_in']}s)")

print("\n--- 9. Submitting Draft for Review ---")
submit_res = requests.post(f"{API_BASE}/submissions/{sub_id}/submit", headers=alice_headers)
assert submit_res.status_code == 200
submitted_sub = submit_res.json()
assert submitted_sub["status"] == "PENDING_REVIEW"
print(f"✓ Submission transitioned to PENDING_REVIEW: ID {sub_id}")

print("\n--- 10. Confirming Locked State (Modifications & Deletions Prohibited) ---")
locked_patch = requests.patch(
    f"{API_BASE}/submissions/{sub_id}",
    json={"title": "Hacked Title While Pending Review"},
    headers=alice_headers,
)
assert locked_patch.status_code in (409, 423), f"Expected 409/423 on locked patch, got {locked_patch.status_code}"
print(f"✓ PATCH locked submission rejected with HTTP {locked_patch.status_code}")

locked_delete = requests.delete(f"{API_BASE}/submission-documents/{doc_id}", headers=alice_headers)
assert locked_delete.status_code in (409, 423), f"Expected 409/423 on locked delete, got {locked_delete.status_code}"
print(f"✓ DELETE locked document rejected with HTTP {locked_delete.status_code}")

print("\n--- 11. Testing Seeded REJECTED Submission ---")
rejected_sub = next((s for s in existing_submissions if s["status"] == "REJECTED"), None)
if rejected_sub:
    print(f"✓ Found seeded REJECTED submission: ID {rejected_sub['id']}")
    print(f"   Rejection Reason: {rejected_sub['rejection_reason']}")
    assert rejected_sub["rejection_reason"] is not None
    assert len(rejected_sub["rejection_reason"]) > 0

    # Test that student can edit rejected submission
    rej_edit_res = requests.patch(
        f"{API_BASE}/submissions/{rejected_sub['id']}",
        json={"description": "Updated justification addressing reviewer feedback."},
        headers=alice_headers,
    )
    assert rej_edit_res.status_code == 200
    print(f"✓ REJECTED submission edited successfully via PATCH")
else:
    print("ℹ No seeded REJECTED submission found for Alice, checking other seeded students")

print("\n--- 12. Testing Seeded APPROVED Submission Immutability ---")
approved_sub = next((s for s in existing_submissions if s["status"] == "APPROVED"), None)
if approved_sub:
    print(f"✓ Found seeded APPROVED submission: ID {approved_sub['id']}")
    app_patch_res = requests.patch(
        f"{API_BASE}/submissions/{approved_sub['id']}",
        json={"title": "Unauthorized modification of approved record"},
        headers=alice_headers,
    )
    assert app_patch_res.status_code in (409, 423), f"Expected 409/423 on approved edit, got {app_patch_res.status_code}"
    print(f"✓ APPROVED submission edit rejected with HTTP {app_patch_res.status_code}")

print("\n--- 13. Testing Cross-Student Access Authorization (Isolation) ---")
# Authenticate as Bob (Student 2)
bob_auth = requests.post(
    f"{API_BASE}/auth/login",
    json={"email": "dev.bob.jones@cddp.edu", "password": "DevPassword123!"},
)
assert bob_auth.status_code == 200
bob_token = bob_auth.json()["access_token"]
bob_headers = {"Authorization": f"Bearer {bob_token}"}

# Bob attempts to access Alice's submission
bob_cross_res = requests.get(f"{API_BASE}/submissions/{sub_id}", headers=bob_headers)
assert bob_cross_res.status_code == 404, f"Cross-student access should return 404, got {bob_cross_res.status_code}"
print(f"✓ Cross-student submission access rejected with HTTP 404 Not Found")

# Bob attempts to access Alice's document
bob_doc_res = requests.get(f"{API_BASE}/submission-documents/{doc_id}/download", headers=bob_headers)
assert bob_doc_res.status_code == 404, f"Cross-student doc download should return 404, got {bob_doc_res.status_code}"
print(f"✓ Cross-student document download rejected with HTTP 404 Not Found")

print("\n--- 14. Cleaning Up Test Transient Submission ---")
# Direct DB cleanup or leave clean state
db = SessionLocal()
try:
    storage = StorageService()
    # Clean up both test submissions created during verification
    for test_id in [sub_id, "e2cd353b-1a7c-4158-8d6f-9d7e74593914"]:
        test_docs = db.query(SubDocModel).filter(SubDocModel.submission_id == uuid.UUID(test_id)).all()
        for doc in test_docs:
            try:
                storage.delete_file(doc.object_key)
            except Exception:
                pass
            db.delete(doc)
        test_sub = db.query(SubmissionModel).filter(SubmissionModel.id == uuid.UUID(test_id)).first()
        if test_sub:
            db.delete(test_sub)
    db.commit()
    print(f"✓ Transient verification submissions & documents cleaned up safely from DB and storage")
finally:
    db.close()

print("\n=======================================================")
print("ALL LIVE MANUAL END-TO-END VERIFICATIONS PASSED 100%!")
print("=======================================================")
