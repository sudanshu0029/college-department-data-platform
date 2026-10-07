"""CDDP Core OLTP Database Models Package.

Exports all declarative models so that SQLAlchemy metadata and Alembic can
discover all tables and relationships during initialization and migrations.
"""

from app.models.academic_year import AcademicYear
from app.models.academic_year_category import AcademicYearCategory
from app.models.audit_log import (
    AuditAction,
    AuditLog,
    AuditResourceType,
    AuditResult,
)
from app.models.category import Category
from app.models.department import Department
from app.models.faculty import Faculty
from app.models.semester import Semester
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import User, UserRole

__all__ = [
    "User",
    "UserRole",
    "Department",
    "Student",
    "Faculty",
    "AcademicYear",
    "Semester",
    "Category",
    "AcademicYearCategory",
    "Submission",
    "SubmissionStatus",
    "SubmissionDocument",
    "AuditLog",
    "AuditAction",
    "AuditResourceType",
    "AuditResult",
]
