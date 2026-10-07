import math
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import require_roles
from app.models.audit_log import AuditLog
from app.models.faculty import Faculty
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get(
    "",
    response_model=AuditLogListResponse,
    summary="Query audit logs with filtering and department isolation",
)
def list_audit_logs(
    actor_user_id: Optional[uuid.UUID] = Query(None, description="Filter by actor user ID"),
    action: Optional[str] = Query(None, description="Filter by audit action"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    resource_id: Optional[uuid.UUID] = Query(None, description="Filter by resource ID"),
    result: Optional[str] = Query(None, description="Filter by result (SUCCESS, FAILURE)"),
    start_date: Optional[datetime] = Query(None, description="Filter records on or after timestamp"),
    end_date: Optional[datetime] = Query(None, description="Filter records on or before timestamp"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Retrieves append-only audit trail records with newest-first ordering.
    - ADMIN: Global visibility across all departments and platform operations.
    - HOD: Strictly isolated to events within their department.
    - STUDENT & FACULTY: Access forbidden (HTTP 403).
    - Modification/Deletion: Endpoints do not exist (append-only database design).
    """
    stmt = select(AuditLog)

    # Department Isolation for HOD
    if current_user.role == UserRole.HOD.value:
        hod_dept_id = get_user_department_id(current_user, db)
        if not hod_dept_id:
            return AuditLogListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                total_pages=0,
            )

        str_dept_id = str(hod_dept_id)

        # Department users subqueries for comprehensive isolation
        student_user_ids = select(Student.user_id).where(Student.department_id == hod_dept_id)
        faculty_user_ids = select(Faculty.user_id).where(Faculty.department_id == hod_dept_id)

        stmt = stmt.where(
            or_(
                AuditLog.context["department_id"].astext == str_dept_id,
                AuditLog.actor_user_id.in_(student_user_ids),
                AuditLog.actor_user_id.in_(faculty_user_ids),
                AuditLog.actor_user_id == current_user.id,
            )
        )

    # Apply optional filters
    if actor_user_id is not None:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type is not None:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if resource_id is not None:
        stmt = stmt.where(AuditLog.resource_id == resource_id)
    if result is not None:
        stmt = stmt.where(AuditLog.result == result)
    if start_date is not None:
        stmt = stmt.where(AuditLog.timestamp >= start_date)
    if end_date is not None:
        stmt = stmt.where(AuditLog.timestamp <= end_date)

    # Total count query
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_count = db.execute(count_stmt).scalar_one()

    # Pagination and sorting
    total_pages = math.ceil(total_count / page_size) if total_count > 0 else 0
    offset = (page - 1) * page_size
    stmt = stmt.order_by(AuditLog.timestamp.desc()).offset(offset).limit(page_size)

    items = db.execute(stmt).scalars().all()

    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(item) for item in items],
        total=total_count,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
