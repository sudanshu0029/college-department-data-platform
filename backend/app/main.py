import logging
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import app.models  # Ensures all models are registered with Base.metadata
from app.api.academic_years import router as academic_years_router
from app.api.auth import router as auth_router
from app.api.categories import router as categories_router
from app.api.departments import router as departments_router
from app.api.faculty import router as faculty_router
from app.api.semesters import router as semesters_router
from app.api.students import router as students_router
from app.api.submission_documents import router as submission_documents_router
from app.api.submissions import router as submissions_router
from app.api.audit_logs import router as audit_logs_router
from app.api.analytics import router as analytics_router
from app.core.config import settings
from app.core.database import Base, engine, get_db
from app.core.dependencies import require_roles
from app.models.user import User, UserRole

# Configure logger for core application events
logger = logging.getLogger(__name__)

# Initialize the FastAPI application with metadata and documentation paths
app = FastAPI(
    title="College Departmental Data Platform",
    description="Backend API foundation for managing departmental records, student submissions, and accreditation workflows.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS for local Next.js frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Domain Routers
app.include_router(auth_router)
app.include_router(departments_router)
app.include_router(students_router)
app.include_router(faculty_router)
app.include_router(academic_years_router)
app.include_router(semesters_router)
app.include_router(categories_router)
app.include_router(submissions_router)
app.include_router(submission_documents_router)
app.include_router(audit_logs_router)
app.include_router(analytics_router)


@app.get("/", tags=["General"])
def root():
    """
    Root endpoint returning service identity and status.
    """
    return {
        "message": "College Departmental Data Platform API",
        "status": "running",
    }


@app.get("/health", tags=["Monitoring"])
def health_check():
    """
    Health check endpoint to verify that the application server is responsive.
    """
    return {
        "status": "healthy",
    }


@app.get("/health/db", tags=["Monitoring"])
def database_health_check(db: Session = Depends(get_db)):
    """
    Database health check endpoint.
    Executes a test query (SELECT 1) against PostgreSQL.
    Returns 200 with connection confirmation, or 503 if disconnected.
    Credentials and internal connection strings are never exposed.
    """
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
        }
    except SQLAlchemyError:
        logger.error("Database connection failure encountered during health check.")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unhealthy",
                "database": "disconnected",
            },
        )


# ==============================================================================
# Development Database Helpers (Strictly Active in Development Environment)
# ==============================================================================


@app.post("/dev/init-db", tags=["Development"])
def initialize_development_database():
    """
    Development-only endpoint to initialize core PostgreSQL tables locally.
    Restricted strictly to APP_ENV='development'.
    In production environments, schema management is strictly executed via Alembic.
    """
    if settings.APP_ENV != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Development endpoints are disabled outside of the development environment.",
        )

    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS cddp_core;"))
            Base.metadata.create_all(bind=conn)
            conn.execute(
                text(
                    """
                    CREATE OR REPLACE FUNCTION cddp_core.prevent_audit_log_modification()
                    RETURNS TRIGGER AS $$
                    BEGIN
                        IF current_setting('cddp.allow_audit_cleanup', true) = 'on' THEN
                            RETURN OLD;
                        END IF;
                        RAISE EXCEPTION 'Audit logs are immutable and append-only. Modification and deletion are prohibited.';
                    END;
                    $$ LANGUAGE plpgsql;

                    DROP TRIGGER IF EXISTS trg_prevent_audit_log_modification ON cddp_core.audit_logs;

                    CREATE TRIGGER trg_prevent_audit_log_modification
                    BEFORE UPDATE OR DELETE ON cddp_core.audit_logs
                    FOR EACH ROW
                    EXECUTE FUNCTION cddp_core.prevent_audit_log_modification();
                    """
                )
            )

        from app.analytics.init_db import init_analytics_database
        from app.analytics.models.base import AnalyticsBase

        init_analytics_database(engine)

        core_tables = [
            table_name.split(".")[-1]
            for table_name in sorted(Base.metadata.tables.keys())
        ]
        analytics_tables = [
            table_name.split(".")[-1]
            for table_name in sorted(AnalyticsBase.metadata.tables.keys())
        ]
        return {
            "status": "success",
            "message": "Development database tables initialized successfully",
            "tables": core_tables,
            "analytics_tables": analytics_tables,
        }
    except SQLAlchemyError as exc:
        logger.error(f"Development database initialization failed: {exc.__class__.__name__}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "message": "Failed to initialize database tables.",
            },
        )


@app.get("/dev/db-info", tags=["Development"])
def get_development_db_info(db: Session = Depends(get_db)):
    """
    Development-only endpoint returning safe metadata on database connectivity
    and table initialization state. Credentials, URLs, and sensitive configs
    are never exposed.
    """
    if settings.APP_ENV != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Development endpoints are disabled outside of the development environment.",
        )

    try:
        # Check database connectivity
        db.execute(text("SELECT 1"))

        # Inspect initialized tables in cddp_core schema
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names(schema="cddp_core"))
        expected_tables = {
            table_name.split(".")[-1]
            for table_name in Base.metadata.tables.keys()
        }

        tables_initialized = (
            expected_tables.issubset(existing_tables) if existing_tables else False
        )

        return {
            "database": "connected",
            "tables_initialized": tables_initialized,
        }
    except SQLAlchemyError:
        logger.error("Failed to inspect development database info.")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "database": "disconnected",
                "tables_initialized": False,
            },
        )


# ==============================================================================
# Development RBAC Verification Endpoints (Testing Only)
# ==============================================================================


@app.get("/dev/student-only", tags=["Development RBAC"])
def dev_student_only_access(
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
):
    """
    Verification endpoint accessible exclusively by authenticated STUDENT users.
    """
    return {
        "status": "authorized",
        "message": "Access granted: STUDENT role verified.",
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
    }


@app.get("/dev/faculty-only", tags=["Development RBAC"])
def dev_faculty_only_access(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
):
    """
    Verification endpoint accessible exclusively by authenticated FACULTY users.
    """
    return {
        "status": "authorized",
        "message": "Access granted: FACULTY role verified.",
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
    }


@app.get("/dev/hod-only", tags=["Development RBAC"])
def dev_hod_only_access(
    current_user: User = Depends(require_roles(UserRole.HOD)),
):
    """
    Verification endpoint accessible exclusively by authenticated HOD users.
    """
    return {
        "status": "authorized",
        "message": "Access granted: HOD role verified.",
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
    }


@app.get("/dev/admin-only", tags=["Development RBAC"])
def dev_admin_only_access(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    """
    Verification endpoint accessible exclusively by authenticated ADMIN users.
    """
    return {
        "status": "authorized",
        "message": "Access granted: ADMIN role verified.",
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
    }
