import uuid
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class SubmissionSummaryResponse(BaseModel):
    """
    High-level submission workflow and outcome metrics for departmental reporting.
    """
    model_config = ConfigDict(from_attributes=True)

    total_submissions: int = Field(..., description="Total submissions across all workflow statuses.")
    approved_submissions: int = Field(..., description="Total submissions successfully verified and approved.")
    rejected_submissions: int = Field(..., description="Total submissions rejected during faculty review.")
    pending_submissions: int = Field(..., description="Total submissions awaiting faculty or HOD review.")
    draft_submissions: int = Field(..., description="Total submissions currently saved as draft by students.")
    total_documents: int = Field(..., description="Total evidence proof documents attached to submissions.")
    approval_rate: float = Field(
        ...,
        description="Ratio of approved submissions to total submissions (0.0 to 1.0, 4 decimal places). Returns 0.0 if total is 0.",
    )
    rejection_rate: float = Field(
        ...,
        description="Ratio of rejected submissions to total submissions (0.0 to 1.0, 4 decimal places). Returns 0.0 if total is 0.",
    )


class SubmissionStatusCountItem(BaseModel):
    """
    Submission volume breakdown per workflow state.
    """
    model_config = ConfigDict(from_attributes=True)

    status: str = Field(..., description="Workflow status (DRAFT, PENDING_REVIEW, APPROVED, REJECTED).")
    submission_count: int = Field(..., description="Total submissions in this status.")


class CategorySubmissionCountItem(BaseModel):
    """
    Submission activity metrics aggregated by achievement category.
    """
    model_config = ConfigDict(from_attributes=True)

    category_key: int = Field(..., description="Warehouse surrogate key for category dimension.")
    category_name: str = Field(..., description="Human-readable category name.")
    submission_count: int = Field(..., description="Total submissions in this category.")
    approved_count: int = Field(..., description="Approved submissions in this category.")
    rejected_count: int = Field(..., description="Rejected submissions in this category.")
    pending_count: int = Field(..., description="Pending review submissions in this category.")


class SemesterSubmissionCountItem(BaseModel):
    """
    Submission activity metrics aggregated by academic year and semester.
    """
    model_config = ConfigDict(from_attributes=True)

    academic_year: str = Field(..., description="Academic year label (e.g. 2026-27).")
    semester: str = Field(..., description="Semester name or code (e.g. ODD / Odd Semester 2026).")
    submission_count: int = Field(..., description="Total submissions in this semester.")
    approved_count: int = Field(..., description="Approved submissions in this semester.")
    rejected_count: int = Field(..., description="Rejected submissions in this semester.")
    pending_count: int = Field(..., description="Pending review submissions in this semester.")


class SubmissionTrendItem(BaseModel):
    """
    Time-series trend for submissions by calendar date or month.
    """
    model_config = ConfigDict(from_attributes=True)

    period: str = Field(..., description="Time period bucket (YYYY-MM for monthly, YYYY-MM-DD for daily).")
    submission_count: int = Field(..., description="Submissions submitted during this period.")
    approved_count: int = Field(..., description="Approved submissions during this period.")
    rejected_count: int = Field(..., description="Rejected submissions during this period.")
    pending_count: int = Field(..., description="Pending submissions during this period.")


class DepartmentSubmissionStatsItem(BaseModel):
    """
    Department-level submission metrics and evidence document volume.
    """
    model_config = ConfigDict(from_attributes=True)

    department_code: str = Field(..., description="Department uppercase code (e.g. CSE, ISE).")
    department_name: str = Field(..., description="Full department name.")
    submission_count: int = Field(..., description="Total submissions in this department.")
    approved_count: int = Field(..., description="Approved submissions.")
    rejected_count: int = Field(..., description="Rejected submissions.")
    pending_count: int = Field(..., description="Pending review submissions.")
    total_documents: int = Field(..., description="Total attached evidence documents.")


class StudentParticipationItem(BaseModel):
    """
    Student participation and achievement volume statistics.
    """
    model_config = ConfigDict(from_attributes=True)

    student_key: int = Field(..., description="Warehouse surrogate key for student.")
    student_id: Optional[uuid.UUID] = Field(None, description="OLTP student profile UUID.")
    student_name: Optional[str] = Field(None, description="Student full name.")
    department: Optional[str] = Field(None, description="Department code of the student.")
    submission_count: int = Field(..., description="Total submissions made by student.")
    approved_count: int = Field(..., description="Approved submissions.")
    rejected_count: int = Field(..., description="Rejected submissions.")
    pending_count: int = Field(..., description="Pending review submissions.")


class AcademicYearSummaryItem(BaseModel):
    """
    Multi-year academic performance and submission summary.
    """
    model_config = ConfigDict(from_attributes=True)

    academic_year: str = Field(..., description="Academic year label (e.g. 2026-27).")
    submission_count: int = Field(..., description="Total submissions.")
    approved_count: int = Field(..., description="Approved submissions.")
    rejected_count: int = Field(..., description="Rejected submissions.")
    pending_count: int = Field(..., description="Pending review submissions.")
    total_documents: int = Field(..., description="Total attached evidence documents.")
    approval_rate: float = Field(..., description="Approval rate for the academic year (0.0 to 1.0).")


class SemesterComparisonItem(BaseModel):
    """
    Comparison of performance between ODD and EVEN semester cycles.
    """
    model_config = ConfigDict(from_attributes=True)

    semester_type: str = Field(..., description="Semester cycle type (ODD or EVEN).")
    submission_count: int = Field(..., description="Total submissions in this semester type.")
    approved_count: int = Field(..., description="Approved submissions.")
    rejected_count: int = Field(..., description="Rejected submissions.")
    pending_count: int = Field(..., description="Pending review submissions.")
    approval_rate: float = Field(..., description="Approval rate (0.0 to 1.0).")


class CategoryParticipationItem(BaseModel):
    """
    Category-level utilization and outcome analytics.
    """
    model_config = ConfigDict(from_attributes=True)

    category_key: int = Field(..., description="Warehouse surrogate key for category.")
    category_code: str = Field(..., description="Category code (e.g. CERTIFICATE, WORKSHOP).")
    category_name: str = Field(..., description="Category human-readable display name.")
    total_submissions: int = Field(..., description="Total submissions.")
    approved_submissions: int = Field(..., description="Approved submissions.")
    rejected_submissions: int = Field(..., description="Rejected submissions.")
    pending_submissions: int = Field(..., description="Pending review submissions.")
    approval_rate: float = Field(..., description="Approval rate for this category (0.0 to 1.0).")


class DepartmentComparisonItem(BaseModel):
    """
    Cross-department benchmarking comparison metrics.
    """
    model_config = ConfigDict(from_attributes=True)

    department_key: int = Field(..., description="Warehouse surrogate key for department.")
    department_code: str = Field(..., description="Department code (e.g. CSE, ISE).")
    department_name: str = Field(..., description="Full department name.")
    total_submissions: int = Field(..., description="Total submissions.")
    approved_submissions: int = Field(..., description="Approved submissions.")
    rejected_submissions: int = Field(..., description="Rejected submissions.")
    pending_submissions: int = Field(..., description="Pending review submissions.")
    total_documents: int = Field(..., description="Total attached evidence documents.")
    approval_rate: float = Field(..., description="Approval rate (0.0 to 1.0).")
