from datetime import timedelta

from sqlalchemy import select

from app.core.security import create_access_token
from app.models.user import User, UserRole


def test_successful_student_registration(client, db_session):
    """
    1. Test successful student registration via POST /auth/register.
    """
    payload = {
        "email": "test_student_reg@test.cddp.internal",
        "password": "StrongPassword123!",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert data["email"] == payload["email"]
    assert data["role"] == UserRole.STUDENT.value
    assert data["is_active"] is True
    assert "id" in data
    # Ensure sensitive credentials are never returned
    assert "password" not in data
    assert "password_hash" not in data


def test_duplicate_email_registration_fails(client, create_user):
    """
    2. Test duplicate email registration returns HTTP 409 Conflict.
    """
    existing_email = "test_duplicate@test.cddp.internal"
    create_user(email=existing_email, password="ExistingPass123!")

    # Attempt to register with the exact same email
    payload = {
        "email": existing_email,
        "password": "NewPassword123!",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"].lower()


def test_password_stored_as_hash_never_plaintext(client, db_session):
    """
    3. Test that passwords are stored as Argon2 hashes, never plaintext in PostgreSQL.
    """
    plain_password = "MySecurePlainPassword123!"
    payload = {
        "email": "test_hash_check@test.cddp.internal",
        "password": plain_password,
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201

    stmt = select(User).where(User.email == payload["email"])
    stored_user = db_session.execute(stmt).scalar_one_or_none()
    assert stored_user is not None
    # Verify password hash format and absence of plaintext
    assert stored_user.password_hash != plain_password
    assert stored_user.password_hash.startswith("$argon2id$")


def test_successful_login(client, create_user):
    """
    4. Test successful user login returns bearer JWT access token.
    """
    email = "test_login_success@test.cddp.internal"
    password = "CorrectPassword123!"
    create_user(email=email, password=password)

    login_payload = {
        "email": email,
        "password": password,
    }
    response = client.post("/auth/login", json=login_payload)
    assert response.status_code == 200

    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20


def test_invalid_password_returns_401(client, create_user):
    """
    5. Test login with wrong password returns HTTP 401 with generic error.
    """
    email = "test_wrong_pwd@test.cddp.internal"
    create_user(email=email, password="RealPassword123!")

    login_payload = {
        "email": email,
        "password": "WrongPassword123!",
    }
    response = client.post("/auth/login", json=login_payload)
    assert response.status_code == 401
    assert "invalid email or password" in response.json()["detail"].lower()


def test_inactive_user_cannot_login(client, create_user):
    """
    6. Test inactive user login is rejected with HTTP 401.
    """
    email = "test_inactive_login@test.cddp.internal"
    password = "ValidPassword123!"
    create_user(email=email, password=password, is_active=False)

    login_payload = {
        "email": email,
        "password": password,
    }
    response = client.post("/auth/login", json=login_payload)
    assert response.status_code == 401
    assert "inactive" in response.json()["detail"].lower()


def test_auth_me_without_token_returns_401(client):
    """
    7. Test GET /auth/me without Bearer token returns HTTP 401.
    """
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_auth_me_with_valid_token_returns_200(client, create_user):
    """
    8. Test GET /auth/me with valid Bearer token returns safe user profile.
    """
    email = "test_me_profile@test.cddp.internal"
    user = create_user(email=email)
    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == email
    assert data["role"] == UserRole.STUDENT.value
    assert data["id"] == str(user.id)
    assert "password" not in data
    assert "password_hash" not in data


def test_student_can_access_student_only_endpoint(client, create_user):
    """
    9. Test authenticated student can access /dev/student-only.
    """
    email = "test_student_access@test.cddp.internal"
    user = create_user(email=email, role=UserRole.STUDENT.value)
    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)

    response = client.get(
        "/dev/student-only",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert "STUDENT role verified" in response.json()["message"]


def test_student_cannot_access_admin_only_endpoint(client, create_user):
    """
    10. Test authenticated student receives HTTP 403 on /dev/admin-only.
    """
    email = "test_student_denied@test.cddp.internal"
    user = create_user(email=email, role=UserRole.STUDENT.value)
    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)

    response = client.get(
        "/dev/admin-only",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert "forbidden" in response.json()["detail"].lower()


def test_admin_can_access_admin_only_endpoint(client, create_user):
    """
    11. Test authenticated admin can access /dev/admin-only.
    """
    email = "test_admin_access@test.cddp.internal"
    user = create_user(email=email, role=UserRole.ADMIN.value)
    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)

    response = client.get(
        "/dev/admin-only",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert "ADMIN role verified" in response.json()["message"]


def test_expired_or_invalid_jwt_returns_401(client, create_user):
    """
    12. Test expired and tampered JWT tokens are rejected with HTTP 401.
    """
    email = "test_expired_token@test.cddp.internal"
    user = create_user(email=email)

    # 1. Test expired token (-5 minutes)
    expired_token = create_access_token(
        subject=str(user.id),
        role=user.role,
        email=user.email,
        expires_delta=timedelta(minutes=-5),
    )
    resp_expired = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp_expired.status_code == 401
    assert "expired" in resp_expired.json()["detail"].lower()

    # 2. Test tampered / invalid token
    tampered_token = expired_token[:-4] + "fake"
    resp_tampered = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert resp_tampered.status_code == 401


def test_public_registration_blocks_admin_role_escalation(client):
    """
    Bonus: Ensure public registration rejects privilege escalation (e.g. requesting ADMIN role).
    """
    payload = {
        "email": "test_escalate@test.cddp.internal",
        "password": "Password123!",
        "role": "ADMIN",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 422
