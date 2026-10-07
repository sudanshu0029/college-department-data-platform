import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.analytics.models.base import AnalyticsBase


class FactPlacements(AnalyticsBase):
    """
    Fact: Student Placements & Career Outcomes (fact_placements)
    Schema: cddp_analytics
    
    GRAIN:
    One row represents one student placement offer or outcome event.
    
    FUTURE-READY DATA WAREHOUSE FACT SCHEMA:
    Note: The operational OLTP system (cddp_core) does not yet contain a placement
    tracking module. This dimensional fact model is defined ahead of time to support
    NIRF accreditation reporting, campus placement analytics, and salary distribution
    dashboards immediately when placement records are introduced into OLTP.
    
    ETL Status:
    ETL source is currently UNAVAILABLE.
    Placeholder fields for future OLTP integration:
    - placement_record_id (UUID source primary key in future placement module)
    - company_name, placement_status, package_amount, package_currency
    """

    __tablename__ = "fact_placements"

    # Fact surrogate primary key
    placement_fact_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for placement fact table.",
    )

    # Dimensional surrogate foreign keys
    student_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_student.student_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing placed student.",
    )
    department_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_department.department_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing department.",
    )
    academic_year_key: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cddp_analytics.dim_academic_year.academic_year_key"),
        nullable=False,
        index=True,
        doc="Surrogate foreign key referencing academic year during which placement occurred.",
    )
    placement_date_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("cddp_analytics.dim_date.date_key"),
        nullable=False,
        index=True,
        doc="Date key corresponding to the date of placement offer or drive.",
    )

    # Source OLTP system identifier placeholder
    placement_record_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Placeholder for future source OLTP placement record UUID.",
    )

    # Dimensions & attributes
    company_name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        doc="Name of the recruiting company or organization.",
    )
    placement_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="OFFERED",
        doc="Status of the placement outcome (OFFERED, ACCEPTED, REJECTED).",
    )
    package_amount: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
        doc="Annual compensation package (CTC) amount.",
    )
    package_currency: Mapped[str] = mapped_column(
        String(8),
        default="INR",
        nullable=False,
        doc="Currency code (e.g., INR, USD).",
    )

    # Additive measures
    placement_count: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        doc="Additive counter for placement events.",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Dimension relationships
    student = relationship("DimStudent", foreign_keys=[student_key])
    department = relationship("DimDepartment", foreign_keys=[department_key])
    academic_year = relationship("DimAcademicYear", foreign_keys=[academic_year_key])
    placement_date = relationship("DimDate", foreign_keys=[placement_date_key])

    __table_args__ = (
        Index("ix_cddp_analytics_fact_place_dept_ay", "department_key", "academic_year_key"),
    )
