"""CDDP Pydantic Data Transfer Object (DTO) Schemas Package."""

from app.schemas.academic_year import (
    AcademicYearCreate,
    AcademicYearResponse,
    AcademicYearStatusUpdate,
    AcademicYearUpdate,
    AcademicYearWithSemestersResponse,
)
from app.schemas.auth import LoginRequest, TokenPayload, TokenResponse
from app.schemas.category import (
    AcademicYearCategoryConfig,
    AcademicYearCategoryItem,
    AcademicYearCategoryResponse,
    CategoryCreate,
    CategoryResponse,
    CategoryStatusUpdate,
    CategoryUpdate,
)
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)
from app.schemas.faculty import (
    FacultyProfileCreate,
    FacultyProfileUpdate,
    FacultyResponse,
)
from app.schemas.semester import (
    SemesterCreate,
    SemesterResponse,
    SemesterUpdate,
)
from app.schemas.student import (
    StudentProfileCreate,
    StudentProfileUpdate,
    StudentResponse,
)
from app.schemas.submission import (
    SubmissionCreate,
    SubmissionRejectRequest,
    SubmissionResponse,
    SubmissionUpdate,
)
from app.schemas.submission_document import (
    SubmissionDocumentDownloadResponse,
    SubmissionDocumentResponse,
)
from app.schemas.audit_log import (
    AuditLogFilter,
    AuditLogListResponse,
    AuditLogResponse,
)
from app.schemas.user import UserRegisterRequest, UserResponse

__all__ = [
    "LoginRequest",
    "TokenResponse",
    "TokenPayload",
    "UserRegisterRequest",
    "UserResponse",
    "DepartmentCreate",
    "DepartmentUpdate",
    "DepartmentResponse",
    "StudentProfileCreate",
    "StudentProfileUpdate",
    "StudentResponse",
    "FacultyProfileCreate",
    "FacultyProfileUpdate",
    "FacultyResponse",
    "AcademicYearCreate",
    "AcademicYearUpdate",
    "AcademicYearStatusUpdate",
    "AcademicYearResponse",
    "AcademicYearWithSemestersResponse",
    "SemesterCreate",
    "SemesterUpdate",
    "SemesterResponse",
    "CategoryCreate",
    "CategoryUpdate",
    "CategoryStatusUpdate",
    "CategoryResponse",
    "AcademicYearCategoryItem",
    "AcademicYearCategoryConfig",
    "AcademicYearCategoryResponse",
    "SubmissionCreate",
    "SubmissionUpdate",
    "SubmissionRejectRequest",
    "SubmissionResponse",
    "SubmissionDocumentResponse",
    "SubmissionDocumentDownloadResponse",
    "AuditLogResponse",
    "AuditLogListResponse",
    "AuditLogFilter",
]
