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
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class DimCategory(AnalyticsBase):
    """
    Dimension: Category (dim_category)
    Schema: cddp_analytics
    
    Represents achievement and record category definitions (e.g. CERTIFICATE, RESEARCH_PAPER, WORKSHOP).
    Uses surrogate key `category_key` as primary key.
    """

    __tablename__ = "dim_category"

    # Warehouse surrogate primary key
    category_key: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, always=False),
        primary_key=True,
        doc="Warehouse surrogate key for category dimension.",
    )

    # Source OLTP system identifier
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="Source OLTP identifier referencing cddp_core.categories.id.",
    )

    category_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        doc="Unique uppercase category code (e.g., CERTIFICATE, RESEARCH_PAPER).",
    )
    category_name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        doc="Display name of the category.",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Detailed category description.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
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
