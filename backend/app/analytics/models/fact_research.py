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


class FactResearch(AnalyticsBase):
    """
    Fact: Research Activities & Publications (fact_research)
    Schema: cddp_analytics
    
    GRAIN:
    One row represents one research activity, publication, patent, or conference
    record associated with a student or faculty member.
    
    FUTURE-READY DATA WAREHOUSE FACT SCHEMA:
    Note: The operational OLTP system (cddp_core) does not yet contain a dedicated
    research-record transactional table. In accordance with warehouse architecture best
    practices, this dimensional fact schema is modeled ahead of time so the analytical
    star schema is complete and prepared for ingestion as soon as research functionality
    is introduced in OLTP.
    
    ETL Status:
    ETL source is currently UNAVAILABLE.
    Placeholder fields for future OLTP integration:
    - research_record_id (UUID source primary key in future research module)
    - publication_count, conference_count, journal_count, patent_count, citation_count
    """

    __tablename__ = "fact_research"

    # Fact surrogate primary key
    research_fact_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for research fact table.",
    )

    # Dimensional surrogate foreign keys
    student_key: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_student.student_key"),
        nullable=True,
        index=True,
        doc="Surrogate foreign key referencing student author (NULL if faculty-only research).",
    )
    faculty_key: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_faculty.faculty_key"),
        nullable=True,
        index=True,
        doc="Surrogate foreign key referencing faculty author/PI (NULL if student-only research).",
    )
    department_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_department.department_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing originating department.",
    )
    academic_year_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_academic_year.academic_year_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing academic year.",
    )
    semester_key: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_semester.semester_key"),
        nullable=True,
        index=True,
        doc="Surrogate foreign key referencing semester (optional).",
    )
    date_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("cddp_analytics.dim_date.date_key"),
        nullable=False,
        index=True,
        doc="Date key corresponding to publication or patent grant date.",
    )

    # Source OLTP system identifier placeholder
    research_record_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Placeholder for future source OLTP research record UUID.",
    )

    # Additive measures
    publication_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Count of research publications (journal + conference).",
    )
    conference_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Count of conference proceedings presented or published.",
    )
    journal_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Count of peer-reviewed journal papers.",
    )
    patent_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Count of patents filed or granted.",
    )
    citation_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Reported citation count for the research output.",
    )

    # Attributes
    status: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        doc="Research status (SUBMITTED, ACCEPTED, PUBLISHED, GRANTED).",
    )
    title: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        doc="Research paper or patent title.",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Dimension relationships
    student = relationship("DimStudent", foreign_keys=[student_key])
    faculty = relationship("DimFaculty", foreign_keys=[faculty_key])
    department = relationship("DimDepartment", foreign_keys=[department_key])
    academic_year = relationship("DimAcademicYear", foreign_keys=[academic_year_key])
    semester = relationship("DimSemester", foreign_keys=[semester_key])
    date = relationship("DimDate", foreign_keys=[date_key])

    __table_args__ = (
        Index("ix_cddp_analytics_fact_res_dept_ay", "department_key", "academic_year_key"),
    )
