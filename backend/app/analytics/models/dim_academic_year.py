import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Identity,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class DimAcademicYear(AnalyticsBase):
    """
    Dimension: Academic Year (dim_academic_year)
    Schema: cddp_analytics
    
    Represents academic annual cycles (e.g., 2027-28) per department in the dimensional model.
    Uses surrogate key `academic_year_key` as primary key.
    """

    __tablename__ = "dim_academic_year"

    # Warehouse surrogate primary key
    academic_year_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for academic year dimension.",
    )

    # Source OLTP system identifier
    academic_year_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP identifier referencing cddp_core.academic_years.id.",
    )

    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP department identifier.",
    )

    academic_year_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        doc="Descriptive academic year name (e.g., 2027-28).",
    )
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        doc="Lifecycle status in source system (DRAFT, ACTIVE, ARCHIVED).",
    )

    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        doc="Indicates if this academic year is the currently active operational cycle.",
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

    __table_args__ = (
        Index("ix_cddp_analytics_dim_ay_name_dept", "academic_year_name", "department_id"),
    )
