import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.analytics.models.base import AnalyticsBase


class EtlQuarantine(AnalyticsBase):
    """
    Quarantine storage for malformed or invalid operational records that failed
    ETL validation. Retains raw structured payloads for inspection without
    storing credentials or breaking pipeline execution. Stored in cddp_analytics.
    """

    __tablename__ = "etl_quarantine"

    quarantine_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("etl_runs.run_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_table: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    source_record_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
    )
    error_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    error_message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    raw_data: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )
    quarantined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<EtlQuarantine(quarantine_id={self.quarantine_id}, run_id={self.run_id}, "
            f"source_table='{self.source_table}', error_type='{self.error_type}')>"
        )
