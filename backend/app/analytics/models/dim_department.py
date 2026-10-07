import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Identity,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class DimDepartment(AnalyticsBase):
    """
    Dimension: Department (dim_department)
    Schema: cddp_analytics
    
    Represents academic departments (e.g. CSE, ECE, MECH) in the warehouse.
    Uses surrogate key `department_key` as primary key.
    Includes SCD Type 2 tracking for department renames, mergers, or reorganizations.
    """

    __tablename__ = "dim_department"

    # Warehouse surrogate primary key
    department_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for department dimension.",
    )

    # Source OLTP system identifier
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP identifier referencing cddp_core.departments.id.",
    )

    department_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        doc="Unique uppercase department code (e.g., CSE, ECE).",
    )
    department_name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        doc="Official academic department name.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # SCD Type 2 tracking attributes
    effective_start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    effective_end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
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
        Index("ix_cddp_analytics_dim_department_code_current", "department_code", "is_current"),
    )
