import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class EtlRun(AnalyticsBase):
    """
    ETL Pipeline execution run metadata tracking pipeline observability,
    metrics, status, and execution timings. Stored in cddp_analytics.
    """

    __tablename__ = "etl_runs"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    pipeline_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="cddp_departmental_etl",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="RUNNING",  # RUNNING, SUCCESS, FAILED, PARTIAL
    )
    rows_extracted: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    rows_validated: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    rows_quarantined: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    rows_loaded: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<EtlRun(run_id={self.run_id}, pipeline='{self.pipeline_name}', status='{self.status}')>"
