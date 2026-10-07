import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Identity,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class DimStudent(AnalyticsBase):
    """
    Dimension: Student Profile (dim_student)
    Schema: cddp_analytics
    
    Represents student dimensional attributes in the Kimball data warehouse.
    Uses surrogate key `student_key` as primary key (independent of OLTP UUID).
    Incorporates SCD Type 2 columns (effective_start_date, effective_end_date, is_current)
    to support historical tracking when student attributes (e.g. department) change over time.
    """

    __tablename__ = "dim_student"

    # Warehouse surrogate primary key
    student_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for student dimension.",
    )

    # Source OLTP system identifier
    student_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP identifier referencing cddp_core.students.id.",
    )

    roll_number: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        doc="Student academic registration / roll number.",
    )
    first_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        doc="Source OLTP department identifier.",
    )
    department_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    admission_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        doc="Indicates whether the student is currently active in source system.",
    )

    # SCD Type 2 historical validity attributes
    effective_start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        doc="Timestamp from which this dimensional record version is valid.",
    )
    effective_end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp until which this dimensional record version was valid (NULL for current).",
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        doc="Flag indicating whether this is the current active version of the student entity.",
    )

    # Audit & ETL metadata
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when the source record was last modified in OLTP.",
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
        Index("ix_cddp_analytics_dim_student_id_current", "student_id", "is_current"),
    )
