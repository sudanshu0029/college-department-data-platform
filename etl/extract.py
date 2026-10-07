import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("etl.extract")


def extract_departments(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts departments from cddp_core.departments using explicit column selection.
    Read-only, supports incremental filtering and batch limits.
    """
    query_str = f"""
        SELECT
            id,
            name,
            code,
            is_active,
            created_at,
            updated_at
        FROM {source_schema}.departments
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} departments from {source_schema}")
    return rows


def extract_students(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts students from cddp_core.students using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            user_id,
            department_id,
            roll_number,
            first_name,
            last_name,
            admission_year,
            graduation_year,
            is_active,
            created_at,
            updated_at
        FROM {source_schema}.students
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} students from {source_schema}")
    return rows


def extract_faculty(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts faculty from cddp_core.faculty using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            user_id,
            department_id,
            employee_id,
            first_name,
            last_name,
            designation,
            is_active,
            created_at,
            updated_at
        FROM {source_schema}.faculty
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} faculty from {source_schema}")
    return rows


def extract_academic_years(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts academic years from cddp_core.academic_years using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            department_id,
            name,
            start_date,
            end_date,
            status,
            created_at,
            updated_at
        FROM {source_schema}.academic_years
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} academic years from {source_schema}")
    return rows


def extract_semesters(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts semesters from cddp_core.semesters using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            academic_year_id,
            name,
            code,
            start_date,
            end_date,
            status,
            created_at,
            updated_at
        FROM {source_schema}.semesters
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} semesters from {source_schema}")
    return rows


def extract_categories(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts categories from cddp_core.categories using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            name,
            code,
            description,
            is_active,
            created_at,
            updated_at
        FROM {source_schema}.categories
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} categories from {source_schema}")
    return rows


def extract_submissions(
    session: Session,
    source_schema: str = "cddp_core",
    since_timestamp: Optional[datetime] = None,
    batch_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts submissions from cddp_core.submissions using explicit column selection.
    """
    query_str = f"""
        SELECT
            id,
            student_id,
            academic_year_id,
            semester_id,
            category_id,
            title,
            description,
            status,
            rejection_reason,
            submitted_at,
            approved_at,
            rejected_at,
            created_at,
            updated_at
        FROM {source_schema}.submissions
    """
    params: Dict[str, Any] = {}
    if since_timestamp is not None:
        query_str += " WHERE updated_at >= :since OR created_at >= :since"
        params["since"] = since_timestamp

    query_str += " ORDER BY created_at ASC"
    if batch_size is not None and batch_size > 0:
        query_str += " LIMIT :limit"
        params["limit"] = batch_size

    result = session.execute(text(query_str), params)
    rows = [dict(row._mapping) for row in result]
    logger.debug(f"Extracted {len(rows)} submissions from {source_schema}")
    return rows


def extract_submission_document_counts(
    session: Session,
    submission_ids: Optional[Any] = None,
    source_schema: str = "cddp_core",
) -> Dict[UUID, int]:
    """
    Calculates document counts grouped by submission_id from cddp_core.submission_documents
    metadata. Does NOT read binary files from MinIO/S3.
    """
    if isinstance(submission_ids, str):
        source_schema = submission_ids
        submission_ids = None
    query_str = f"""
        SELECT
            submission_id,
            COUNT(*) AS doc_count
        FROM {source_schema}.submission_documents
    """
    params: Dict[str, Any] = {}
    if submission_ids:
        query_str += " WHERE submission_id = ANY(CAST(:sub_ids AS uuid[]))"
        params["sub_ids"] = [str(sid) for sid in submission_ids]

    query_str += " GROUP BY submission_id"

    result = session.execute(text(query_str), params)
    counts: Dict[UUID, int] = {}
    for row in result:
        mapping = row._mapping
        sid = mapping["submission_id"]
        if isinstance(sid, str):
            sid = UUID(sid)
        counts[sid] = int(mapping["doc_count"])
    return counts
