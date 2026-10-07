from datetime import date
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class DimDate(AnalyticsBase):
    """
    Dimension: Date (dim_date)
    Schema: cddp_analytics
    
    Standard Kimball calendar date dimension.
    Uses integer date key (e.g., 20271001 for 2027-10-01, 0 for unknown date).
    Provides pre-calculated calendar, fiscal, and day-type attributes
    for efficient OLAP slicing and aggregation without runtime date math.
    """

    __tablename__ = "dim_date"

    # Conventional integer date key: YYYYMMDD, 0 for unknown
    date_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=False,
        doc="Integer date key in YYYYMMDD format (0 for Unknown/N/A).",
    )

    full_date: Mapped[Optional[date]] = mapped_column(
        Date,
        unique=True,
        nullable=True,
        index=True,
        doc="Calendar date representation (NULL for unknown date).",
    )

    day_of_month: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Day of month (1-31).",
    )
    day_of_week: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Day of week (1=Monday .. 7=Sunday).",
    )
    day_name: Mapped[Optional[str]] = mapped_column(
        String(16),
        nullable=True,
        doc="Full name of day (e.g., Monday, Tuesday).",
    )
    week_of_year: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="ISO calendar week number of the year (1-53).",
    )

    month_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Month number (1-12).",
    )
    month_name: Mapped[Optional[str]] = mapped_column(
        String(16),
        nullable=True,
        doc="Full name of month (e.g., January, October).",
    )

    quarter_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Calendar quarter number (1-4).",
    )
    quarter_name: Mapped[Optional[str]] = mapped_column(
        String(8),
        nullable=True,
        doc="Calendar quarter name (e.g., Q1, Q2, Q3, Q4).",
    )

    year_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Four-digit calendar year (e.g., 2027).",
    )

    fiscal_year: Mapped[Optional[str]] = mapped_column(
        String(16),
        nullable=True,
        doc="Fiscal year label (e.g., FY2027-28).",
    )
    fiscal_quarter: Mapped[Optional[str]] = mapped_column(
        String(8),
        nullable=True,
        doc="Fiscal quarter label (e.g., FQ1, FQ2, FQ3, FQ4).",
    )

    is_weekend: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        nullable=True,
        doc="True if Saturday or Sunday, False otherwise.",
    )

    __table_args__ = (
        Index("ix_cddp_analytics_dim_date_year_month", "year_number", "month_number"),
    )
