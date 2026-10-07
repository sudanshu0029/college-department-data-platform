"""
Analytics Service Package
Contains reusable analytical query functions executing against cddp_analytics warehouse star schema.
"""

from app.analytics.services.academic_analytics import (
    get_academic_year_summary,
    get_category_participation,
    get_department_comparison,
    get_semester_comparison,
)
from app.analytics.services.submission_analytics import (
    apply_submission_filters,
    get_student_participation,
    get_submission_summary,
    get_submission_trends,
    get_submissions_by_category,
    get_submissions_by_department,
    get_submissions_by_semester,
    get_submissions_by_status,
)

__all__ = [
    "apply_submission_filters",
    "get_submission_summary",
    "get_submissions_by_status",
    "get_submissions_by_category",
    "get_submissions_by_semester",
    "get_submission_trends",
    "get_submissions_by_department",
    "get_student_participation",
    "get_academic_year_summary",
    "get_semester_comparison",
    "get_category_participation",
    "get_department_comparison",
]
