import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.analytics.models.base import AnalyticsBase


class FactSubmissions(AnalyticsBase):
    """
    Fact: Student Submissions (fact_submissions)
    Schema: cddp_analytics
    
    GRAIN:
    One row represents one student submission event.
    
    This fact table records all student academic / activity submissions across their
    complete lifecycle (DRAFT, PENDING_REVIEW, APPROVED, REJECTED).
    
    OFFICIAL ANALYTICAL COUNTS & METRICS:
    Official institutional reporting and accreditation metrics typically consider only
    APPROVED records (where approved_count = 1). However, this fact preserves all statuses
    and provides explicit additive measure flags (`submission_count`, `approved_count`,
    `rejected_count`, `pending_count`, `document_count`), allowing downstream OLAP reports
    and dashboards (Power BI / Metabase) to slice both operational pipeline volume
    and official verified achievements.
    """

    __tablename__ = "fact_submissions"

    # Fact surrogate primary key
    submission_fact_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for submission fact table.",
    )

    # Dimensional surrogate foreign keys
    student_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_student.student_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing dim_student.",
    )
    faculty_key: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_faculty.faculty_key"),
        nullable=True,
        index=True,
        doc="Surrogate foreign key referencing reviewing faculty member (dim_faculty). NULL or 0 if unreviewed.",
    )
    department_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_department.department_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing dim_department.",
    )
    academic_year_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_academic_year.academic_year_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing dim_academic_year.",
    )
    semester_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_semester.semester_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing dim_semester.",
    )
    category_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_category.category_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing dim_category.",
    )

    # Date dimension foreign keys (role-playing dates)
    submitted_date_key: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("cddp_analytics.dim_date.date_key"),
        nullable=True,
        index=True,
        doc="Date key corresponding to the date the submission was submitted for review.",
    )
    approved_date_key: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("cddp_analytics.dim_date.date_key"),
        nullable=True,
        index=True,
        doc="Date key corresponding to final faculty/HOD approval.",
    )
    rejected_date_key: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("cddp_analytics.dim_date.date_key"),
        nullable=True,
        index=True,
        doc="Date key corresponding to review rejection.",
    )

    # Source OLTP identifiers
    submission_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP submission UUID.",
    )
    student_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    academic_year_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    semester_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Additive OLAP Measures
    submission_count: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        doc="Base submission counter (always 1 per row for additive rollups).",
    )
    approved_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="1 if submission is in APPROVED status, 0 otherwise.",
    )
    rejected_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="1 if submission is in REJECTED status, 0 otherwise.",
    )
    pending_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="1 if submission is in PENDING_REVIEW status, 0 otherwise.",
    )
    document_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Total number of evidence documents attached to this submission.",
    )

    # Degenerate attributes
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        doc="Submission lifecycle state (DRAFT, PENDING_REVIEW, APPROVED, REJECTED).",
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Title of the submitted achievement / activity.",
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rejected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Dimension Relationships
    student = relationship("DimStudent", foreign_keys=[student_key])
    faculty = relationship("DimFaculty", foreign_keys=[faculty_key])
    department = relationship("DimDepartment", foreign_keys=[department_key])
    academic_year = relationship("DimAcademicYear", foreign_keys=[academic_year_key])
    semester = relationship("DimSemester", foreign_keys=[semester_key])
    category = relationship("DimCategory", foreign_keys=[category_key])
    submitted_date = relationship("DimDate", foreign_keys=[submitted_date_key])
    approved_date = relationship("DimDate", foreign_keys=[approved_date_key])
    rejected_date = relationship("DimDate", foreign_keys=[rejected_date_key])

    __table_args__ = (
        Index("ix_cddp_analytics_fact_sub_dept_status", "department_key", "status"),
        Index("ix_cddp_analytics_fact_sub_ay_cat", "academic_year_key", "category_key"),
    )
