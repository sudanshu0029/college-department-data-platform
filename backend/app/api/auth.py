from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.user import User, UserRole
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserRegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
)
def register_user(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    """
    Public registration endpoint. Creates a new STUDENT user.
    Enforces email uniqueness, hashes password with Argon2, and returns safe user data.
    """
    # Check whether the email is already registered
    existing_user_stmt = select(User).where(User.email == payload.email)
    existing_user = db.execute(existing_user_stmt).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        )

    # Hash password using Argon2id
    hashed_pwd = hash_password(payload.password)

    # Instantiate student user (role defaults strictly to STUDENT)
    new_user = User(
        email=payload.email,
        password_hash=hashed_pwd,
        role=UserRole.STUDENT.value,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT bearer token",
)
def login_user(
    credentials: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Authenticates a user by email and password.
    Returns a signed JWT bearer token on success.
    Returns a generic 401 error on invalid credentials without exposing user existence.
    """
    stmt = select(User).where(User.email == credentials.email)
    user = db.execute(stmt).scalar_one_or_none()

    # Generic validation check protecting against enumeration attacks
    if user is None or not verify_password(credentials.password, user.password_hash):
        create_audit_log(
            db=db,
            action=AuditAction.LOGIN_FAILURE.value,
            resource_type=AuditResourceType.USER.value,
            resource_id=user.id if user else None,
            actor_user_id=user.id if user else None,
            result=AuditResult.FAILURE.value,
            reason="Invalid credentials",
            context={"attempted_email": credentials.email},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Reject inactive accounts
    if not user.is_active:
        create_audit_log(
            db=db,
            action=AuditAction.LOGIN_FAILURE.value,
            resource_type=AuditResourceType.USER.value,
            resource_id=user.id,
            actor_user_id=user.id,
            result=AuditResult.FAILURE.value,
            reason="User account is inactive",
            context={"attempted_email": credentials.email},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive. Please contact your department administrator.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Log successful login
    create_audit_log(
        db=db,
        action=AuditAction.LOGIN_SUCCESS.value,
        resource_type=AuditResourceType.USER.value,
        resource_id=user.id,
        actor_user_id=user.id,
        result=AuditResult.SUCCESS.value,
        context={"email": user.email, "role": user.role},
        request=request,
        commit=True,
    )

    # Generate JWT access token
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
        email=user.email,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    """
    Returns the profile metadata of the currently authenticated user.
    Requires a valid JWT Bearer token.
    Never exposes passwords or sensitive credentials.
    """
    return current_user
