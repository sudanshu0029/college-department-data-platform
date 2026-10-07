import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.analytics.models.base import AnalyticsBase


class DimSemester(AnalyticsBase):
    """
    Dimension: Semester (dim_semester)
    Schema: cddp_analytics
    
    Represents academic semester intervals (e.g. ODD, EVEN) within an academic year.
    Enables dimensional rollups: Semester -> Academic Year -> Department.
    Uses surrogate key `semester_key` as primary key.
    """

    __tablename__ = "dim_semester"

    # Warehouse surrogate primary key
    semester_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for semester dimension.",
    )

    # Source OLTP system identifier
    semester_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP identifier referencing cddp_core.semesters.id.",
    )

    # Dimensional hierarchy link to parent academic year
    academic_year_key: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_academic_year.academic_year_key"),
        nullable=True,
        index=True,
        doc="Surrogate foreign key referencing dim_academic_year.",
    )
    academic_year_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        doc="Source OLTP academic year identifier.",
    )

    semester_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        doc="Semester code (e.g., ODD, EVEN).",
    )
    semester_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        doc="Descriptive name of the semester (e.g., Odd Semester 2027).",
    )
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        doc="Lifecycle status in source system (UPCOMING, ACTIVE, CLOSED).",
    )

    # Audit & ETL metadata
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationship to parent academic year dimension
    academic_year = relationship("DimAcademicYear", foreign_keys=[academic_year_key])

    __table_args__ = (
        Index("ix_cddp_analytics_dim_sem_ay_code", "academic_year_key", "semester_code"),
    )
