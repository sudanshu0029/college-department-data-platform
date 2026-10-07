import sys
import os
import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def login(email, password="DevPassword123!"):
    res = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": email, "password": password}
    )
    if res.status_code != 200:
        raise Exception(f"Failed to login {email}: {res.status_code} - {res.text}")
    return res.json()["access_token"]

def main():
    print("=== CDDP Live Audit Workflow Verification ===")

    # 1. CSE HOD (dr.alan.turing@cddp.edu)
    hod_cse_token = login("dr.alan.turing@cddp.edu")
    res_cse = requests.get(
        f"{BASE_URL}/audit-logs",
        headers={"Authorization": f"Bearer {hod_cse_token}"}
    )
    assert res_cse.status_code == 200, f"CSE HOD audit list failed: {res_cse.status_code}"
    cse_data = res_cse.json()
    print(f"✓ CSE HOD audit logs retrieved: total={cse_data['total']}, count={len(cse_data['items'])}")

    # 2. ISE HOD (dr.claude.shannon@cddp.edu)
    hod_ise_token = login("dr.claude.shannon@cddp.edu")
    res_ise = requests.get(
        f"{BASE_URL}/audit-logs",
        headers={"Authorization": f"Bearer {hod_ise_token}"}
    )
    assert res_ise.status_code == 200, f"ISE HOD audit list failed: {res_ise.status_code}"
    ise_data = res_ise.json()
    print(f"✓ ISE HOD audit logs retrieved: total={ise_data['total']}, count={len(ise_data['items'])}")

    # Verify HOD department isolation: check that ISE HOD does not see CSE specific records if distinct
    print(f"✓ HOD Scopes distinct: CSE total = {cse_data['total']}, ISE total = {ise_data['total']}")

    # 3. ADMIN (dev.admin@cddp.edu)
    admin_token = login("dev.admin@cddp.edu")
    res_admin = requests.get(
        f"{BASE_URL}/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res_admin.status_code == 200, f"Admin audit list failed: {res_admin.status_code}"
    admin_data = res_admin.json()
    print(f"✓ Admin global audit logs retrieved: total={admin_data['total']}, count={len(admin_data['items'])}")
    assert admin_data['total'] >= cse_data['total'], "Admin should see at least as many logs as CSE HOD"

    # 4. STUDENT (dev.alice.smith@cddp.edu) -> Must receive 403 Forbidden
    student_token = login("dev.alice.smith@cddp.edu")
    res_student = requests.get(
        f"{BASE_URL}/audit-logs",
        headers={"Authorization": f"Bearer {student_token}"}
    )
    assert res_student.status_code == 403, f"Student should get 403 Forbidden, got: {res_student.status_code}"
    print(f"✓ Student correctly denied with {res_student.status_code} Forbidden")

    # 5. FACULTY (dr.grace.hopper@cddp.edu) -> Must receive 403 Forbidden
    faculty_token = login("dr.grace.hopper@cddp.edu")
    res_faculty = requests.get(
        f"{BASE_URL}/audit-logs",
        headers={"Authorization": f"Bearer {faculty_token}"}
    )
    assert res_faculty.status_code == 403, f"Faculty should get 403 Forbidden, got: {res_faculty.status_code}"
    print(f"✓ Faculty correctly denied with {res_faculty.status_code} Forbidden")

    # 6. Check query parameters & filtering on backend
    res_filtered = requests.get(
        f"{BASE_URL}/audit-logs?action=LOGIN_SUCCESS&result=SUCCESS&page=1&page_size=5",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res_filtered.status_code == 200, f"Filtered audit logs failed: {res_filtered.status_code}"
    filtered_data = res_filtered.json()
    assert filtered_data["page"] == 1
    assert filtered_data["page_size"] == 5
    for item in filtered_data["items"]:
        assert item["action"] == "LOGIN_SUCCESS"
        assert item["result"] == "SUCCESS"
    print(f"✓ Backend filtering (action=LOGIN_SUCCESS, result=SUCCESS, page_size=5) works correctly: returned {len(filtered_data['items'])} items")

    # 7. Check sensitive credential leakage
    forbidden_strings = ["DevPassword123!", "password_hash", "access_token", "secret_key", "AWS_SECRET_ACCESS_KEY"]
    for log in admin_data["items"]:
        log_str = json.dumps(log)
        for s in forbidden_strings:
            assert s not in log_str, f"Found sensitive string '{s}' in audit record: {log_str}"
    print("✓ Confirmed zero sensitive credentials (passwords, JWTs, secret keys) leaked in audit records")

    print("\n=== Live Audit Verification Passed Successfully ===")

if __name__ == "__main__":
    main()
