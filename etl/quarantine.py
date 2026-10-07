import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from etl.utils import sanitize_raw_data

logger = logging.getLogger("etl.quarantine")


@dataclass
class QuarantinedRecord:
    source_table: str
    source_record_id: Optional[str]
    error_type: str
    error_message: str
    raw_data: Dict[str, Any]
    quarantine_id: Optional[uuid.UUID] = None
    quarantined_at: Optional[datetime] = None


def save_quarantined_records(
    session: Session,
    run_id: uuid.UUID,
    records: List[QuarantinedRecord],
    target_schema: str = "cddp_analytics",
) -> int:
    """
    Persists quarantined records into cddp_analytics.etl_quarantine table.
    Ensures raw payloads are sanitized so no credentials, tokens, or binary data
    are stored.
    """
    if not records:
        return 0

    insert_sql = text(f"""
        INSERT INTO {target_schema}.etl_quarantine (
            quarantine_id,
            run_id,
            source_table,
            source_record_id,
            error_type,
            error_message,
            raw_data,
            quarantined_at
        ) VALUES (
            :quarantine_id,
            :run_id,
            :source_table,
            :source_record_id,
            :error_type,
            :error_message,
            CAST(:raw_data AS jsonb),
            :quarantined_at
        )
    """)

    saved_count = 0
    now = datetime.now(timezone.utc)

    for item in records:
        qid = item.quarantine_id or uuid.uuid4()
        sanitized = sanitize_raw_data(item.raw_data)
        raw_json = json.dumps(sanitized, default=str)

        try:
            session.execute(
                insert_sql,
                {
                    "quarantine_id": qid,
                    "run_id": run_id,
                    "source_table": item.source_table,
                    "source_record_id": str(item.source_record_id) if item.source_record_id else None,
                    "error_type": item.error_type,
                    "error_message": item.error_message,
                    "raw_data": raw_json,
                    "quarantined_at": item.quarantined_at or now,
                },
            )
            saved_count += 1
        except Exception as e:
            logger.error(f"Failed to persist quarantine record {item.source_record_id}: {e}")

    session.flush()
    logger.info(f"Quarantined {saved_count} records for run {run_id}")
    return saved_count
