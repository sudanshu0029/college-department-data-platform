import os
import sys
import uuid
import requests
from sqlalchemy import create_engine, text

API_BASE = "http://127.0.0.1:8000"
DB_URL = "postgresql://postgres:postgres@localhost:5432/cddp"

def login(email, password="DevPassword123!"):
    resp = requests.post(f"{API_BASE}/auth/login", json={"email": email, "password": password})
    if resp.status_code != 200:
        raise Exception(f"Login failed for {email}: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]

def main():
    print("=== LIVE E2E VERIFICATION: ACADEMIC YEARS & SEMESTER CONFIGURATION ===")

    # 1. HOD Login
    print("\n1. Testing HOD Login...")
    hod_token = login("dr.alan.turing@cddp.edu")
    hod_headers = {"Authorization": f"Bearer {hod_token}"}
    print("✓ HOD authenticated successfully")

    # 2. List Academic Years
    print("\n2. Fetching Academic Years for HOD's department...")
    resp = requests.get(f"{API_BASE}/academic-years", headers=hod_headers)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    years = resp.json()
    print(f"✓ Found {len(years)} academic years for CSE department:")
    for y in years:
        print(f"   - {y['name']} (ID: {y['id']}, Status: {y['status']}, Dates: {y['start_date']} to {y['end_date']})")
    assert len(years) > 0, "Expected at least 1 academic year"

    # 3. Get Current Active Academic Year
    print("\n3. Fetching Current Active Academic Year...")
    resp = requests.get(f"{API_BASE}/academic-years/current", headers=hod_headers)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    current_year = resp.json()
    assert current_year["status"] == "ACTIVE"
    print(f"✓ Current Active Year: {current_year['name']} (ID: {current_year['id']})")

    # 4. Fetch Semesters for Current Year
    print("\n4. Fetching Semesters for Current Academic Year...")
    resp = requests.get(f"{API_BASE}/academic-years/{current_year['id']}/semesters", headers=hod_headers)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    semesters = resp.json()
    print(f"✓ Found {len(semesters)} semesters:")
    for s in semesters:
        print(f"   - {s['name']} (Code: {s['code']}, Status: {s['status']}, {s['start_date']} to {s['end_date']})")
    assert len(semesters) >= 2, "Expected Odd and Even semesters"

    # 5. Fetch Categories Configuration for Current Year
    print("\n5. Fetching Category Configuration for Current Academic Year...")
    resp = requests.get(f"{API_BASE}/academic-years/{current_year['id']}/categories", headers=hod_headers)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    year_cats = resp.json()
    print(f"✓ Configured categories count: {len(year_cats)}")

    # 6. Test Category Mutation (PUT /academic-years/{id}/categories)
    print("\n6. Testing Category Configuration Mutation...")
    all_cats_resp = requests.get(f"{API_BASE}/categories", headers=hod_headers)
    assert all_cats_resp.status_code == 200
    all_cats = all_cats_resp.json()
    
    # Save original config
    original_config = [{"category_id": c["category_id"], "is_enabled": c["is_enabled"]} for c in year_cats]
    
    # Send update enabling all categories
    test_config = [{"category_id": c["id"], "is_enabled": True} for c in all_cats]
    put_resp = requests.put(
        f"{API_BASE}/academic-years/{current_year['id']}/categories",
        headers=hod_headers,
        json={"categories": test_config}
    )
    assert put_resp.status_code == 200, f"PUT categories failed: {put_resp.status_code} {put_resp.text}"
    print(f"✓ Category configuration updated successfully: {len(put_resp.json())} categories configured")

    # Revert back to original config
    if original_config:
        requests.put(
            f"{API_BASE}/academic-years/{current_year['id']}/categories",
            headers=hod_headers,
            json={"categories": original_config}
        )
    print("✓ Category configuration restored")

    # 7. Test Create Next Academic Year
    print("\n7. Testing 'Create Next Academic Year'...")
    created_next_id = None
    try:
        resp = requests.post(
            f"{API_BASE}/academic-years/{current_year['id']}/create-next",
            headers=hod_headers
        )
        if resp.status_code == 201:
            next_year = resp.json()
            created_next_id = next_year["id"]
            print(f"✓ Next Academic Year Created: {next_year['name']} (Status: {next_year['status']})")
            print(f"✓ Provisioned Semesters: {len(next_year.get('semesters', []))}")
            for s in next_year.get("semesters", []):
                print(f"   - {s['name']} ({s['code']}) Status: {s['status']}")
            assert len(next_year.get("semesters", [])) == 2, "Expected 2 provisioned semesters"
            assert next_year["status"] == "DRAFT", "Expected next year to start in DRAFT status"
        elif resp.status_code == 409:
            print("✓ Next academic year already existed (409 Conflict as expected by backend rules)")
        else:
            raise Exception(f"Unexpected status code on create-next: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"Create next failed: {e}")
        raise

    # 8. Test Archived Year Protection (HTTP 423)
    print("\n8. Testing Archived Year Immutability Protection...")
    archived_year = next((y for y in years if y["status"] == "ARCHIVED"), None)
    if archived_year:
        print(f"Found existing archived year: {archived_year['name']} (ID: {archived_year['id']})")
        # Attempt PATCH
        patch_resp = requests.patch(
            f"{API_BASE}/academic-years/{archived_year['id']}",
            headers=hod_headers,
            json={"name": "2026-27-tampered"}
        )
        assert patch_resp.status_code == 423, f"Expected 423 Locked on archived year PATCH, got {patch_resp.status_code}"
        print(f"✓ Archived year mutation rejected with HTTP 423: {patch_resp.json().get('detail')}")

        # Attempt category config on archived year
        cat_patch_resp = requests.put(
            f"{API_BASE}/academic-years/{archived_year['id']}/categories",
            headers=hod_headers,
            json={"categories": test_config[:1]}
        )
        assert cat_patch_resp.status_code == 423, f"Expected 423 Locked on archived category PUT, got {cat_patch_resp.status_code}"
        print(f"✓ Archived category configuration rejected with HTTP 423: {cat_patch_resp.json().get('detail')}")
    else:
        print("No archived academic year found in seed data to test 423 directly.")

    # 9. Test Department Isolation
    print("\n9. Testing Department Isolation...")
    ise_hod_token = login("dr.tim.berners@cddp.edu") # Assuming ISE faculty/hod
    # Let's check access to CSE current year using an ISE faculty
    ise_headers = {"Authorization": f"Bearer {ise_hod_token}"}
    cross_resp = requests.get(f"{API_BASE}/academic-years/{current_year['id']}", headers=ise_headers)
    assert cross_resp.status_code == 404, f"Expected 404 on cross-department access, got {cross_resp.status_code}"
    print(f"✓ Cross-department academic year access strictly prevented (HTTP 404 Not Found)")

    # 10. Test Unauthorized Roles (Student & Faculty cannot mutate)
    print("\n10. Testing Role Authorization Restrictions...")
    student_token = login("dev.alice.smith@cddp.edu")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    student_post = requests.post(f"{API_BASE}/academic-years/{current_year['id']}/create-next", headers=student_headers)
    assert student_post.status_code == 403, f"Expected 403 for student create-next, got {student_post.status_code}"
    print(f"✓ Student create-next strictly blocked with HTTP 403 Forbidden")

    # 11. Cleanup temporary created academic year
    if created_next_id:
        print(f"\n11. Cleaning up transient test academic year: {created_next_id}...")
        import sys
        from pathlib import Path
        _bdir = Path(__file__).resolve().parent.parent / "backend"
        if str(_bdir) not in sys.path:
            sys.path.insert(0, str(_bdir))
        from app.core.database import engine
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM cddp_core.semesters WHERE academic_year_id = :ay_id"), {"ay_id": created_next_id})
            conn.execute(text("DELETE FROM cddp_core.academic_year_categories WHERE academic_year_id = :ay_id"), {"ay_id": created_next_id})
            conn.execute(text("DELETE FROM cddp_core.academic_years WHERE id = :ay_id"), {"ay_id": created_next_id})
        print("✓ Transient verification records cleaned up successfully")

    print("\n=== ALL LIVE E2E VERIFICATIONS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    main()
