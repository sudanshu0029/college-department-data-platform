import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class AuditAction(str, enum.Enum):
    """
    Centralized vocabulary of audit-log actions.
    """

    # Authentication
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILURE = "LOGIN_FAILURE"
    LOGOUT = "LOGOUT"

    # Academic Year
    ACADEMIC_YEAR_CREATED = "ACADEMIC_YEAR_CREATED"
    ACADEMIC_YEAR_UPDATED = "ACADEMIC_YEAR_UPDATED"
    ACADEMIC_YEAR_STATUS_CHANGED = "ACADEMIC_YEAR_STATUS_CHANGED"
    ACADEMIC_YEAR_NEXT_CREATED = "ACADEMIC_YEAR_NEXT_CREATED"

    # Semester
    SEMESTER_CREATED = "SEMESTER_CREATED"
    SEMESTER_UPDATED = "SEMESTER_UPDATED"
    SEMESTER_STATUS_CHANGED = "SEMESTER_STATUS_CHANGED"

    # Category
    CATEGORY_CREATED = "CATEGORY_CREATED"
    CATEGORY_UPDATED = "CATEGORY_UPDATED"
    CATEGORY_STATUS_CHANGED = "CATEGORY_STATUS_CHANGED"
    ACADEMIC_YEAR_CATEGORY_CONFIGURED = "ACADEMIC_YEAR_CATEGORY_CONFIGURED"

    # Submission
    SUBMISSION_CREATED = "SUBMISSION_CREATED"
    SUBMISSION_UPDATED = "SUBMISSION_UPDATED"
    SUBMISSION_SUBMITTED = "SUBMISSION_SUBMITTED"
    SUBMISSION_APPROVED = "SUBMISSION_APPROVED"
    SUBMISSION_REJECTED = "SUBMISSION_REJECTED"

    # Document
    DOCUMENT_UPLOADED = "DOCUMENT_UPLOADED"
    DOCUMENT_DOWNLOADED = "DOCUMENT_DOWNLOADED"
    DOCUMENT_DELETED = "DOCUMENT_DELETED"

    # Profile / Organization
    DEPARTMENT_CREATED = "DEPARTMENT_CREATED"
    DEPARTMENT_UPDATED = "DEPARTMENT_UPDATED"
    STUDENT_PROFILE_CREATED = "STUDENT_PROFILE_CREATED"
    STUDENT_PROFILE_UPDATED = "STUDENT_PROFILE_UPDATED"
    FACULTY_PROFILE_CREATED = "FACULTY_PROFILE_CREATED"
    FACULTY_PROFILE_UPDATED = "FACULTY_PROFILE_UPDATED"

    # Security
    UNAUTHORIZED_ACCESS_ATTEMPT = "UNAUTHORIZED_ACCESS_ATTEMPT"


class AuditResourceType(str, enum.Enum):
    """
    Standard resource types monitored by the audit logging engine.
    """

    USER = "USER"
    ACADEMIC_YEAR = "ACADEMIC_YEAR"
    SEMESTER = "SEMESTER"
    CATEGORY = "CATEGORY"
    SUBMISSION = "SUBMISSION"
    DOCUMENT = "DOCUMENT"
    SUBMISSION_DOCUMENT = "SUBMISSION_DOCUMENT"
    DEPARTMENT = "DEPARTMENT"
    STUDENT_PROFILE = "STUDENT_PROFILE"
    FACULTY_PROFILE = "FACULTY_PROFILE"


class AuditResult(str, enum.Enum):
    """
    Outcome status of an audited event.
    """

    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class AuditLog(Base):
    """
    Append-only security and operational audit trail for CDDP.
    Strictly protected against UPDATE and DELETE operations via PostgreSQL triggers.
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_cddp_core_audit_logs_actor_user_id", "actor_user_id"),
        Index("ix_cddp_core_audit_logs_action", "action"),
        Index("ix_cddp_core_audit_logs_resource_type", "resource_type"),
        Index("ix_cddp_core_audit_logs_resource_id", "resource_id"),
        Index("ix_cddp_core_audit_logs_timestamp", "timestamp"),
        Index("ix_cddp_core_audit_logs_result", "result"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        String(512),
        nullable=True,
    )
    result: Mapped[str] = mapped_column(
        String(32),
        default=AuditResult.SUCCESS.value,
        server_default=text("'SUCCESS'"),
        nullable=False,
    )
    reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    before_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    after_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    context: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    # Relationship to user
    actor: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[actor_user_id],
    )

    def __repr__(self) -> str:
        return (
            f"<AuditLog(id={self.id}, action='{self.action}', "
            f"actor={self.actor_user_id}, result='{self.result}', timestamp='{self.timestamp}')>"
        )
