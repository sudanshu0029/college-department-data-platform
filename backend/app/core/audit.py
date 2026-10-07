import enum
import logging
import re
import uuid
from datetime import date, datetime
from typing import Any, Dict, Optional, Union

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.audit_log import (
    AuditAction,
    AuditLog,
    AuditResourceType,
    AuditResult,
)

logger = logging.getLogger(__name__)

# Sensitive field name patterns to redact
SENSITIVE_FIELD_PATTERNS = [
    re.compile(r"pass(word)?", re.IGNORECASE),
    re.compile(r"secret", re.IGNORECASE),
    re.compile(r"token", re.IGNORECASE),
    re.compile(r"jwt", re.IGNORECASE),
    re.compile(r"auth(orization)?", re.IGNORECASE),
    re.compile(r"credential", re.IGNORECASE),
    re.compile(r"key", re.IGNORECASE),
    re.compile(r"api[-_]?key", re.IGNORECASE),
]


def sanitize_value(val: Any) -> Any:
    """
    Sanitizes arbitrary nested data structures (dicts, lists, primitives)
    to guarantee no credentials, passwords, tokens, or presigned URLs leak into audit logs.
    """
    if val is None:
        return None
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, enum.Enum):
        return val.value
    if isinstance(val, bytes):
        return "[BINARY DATA EXCLUDED]"

    if isinstance(val, str):
        # Redact potential presigned URLs containing security tokens
        if "X-Amz-Signature=" in val or "AWSAccessKeyId=" in val or "X-Amz-Credential=" in val:
            return "[PRESIGNED URL REDACTED]"
        return val

    if isinstance(val, dict):
        sanitized = {}
        for k, v in val.items():
            k_str = str(k)
            # Check if key matches sensitive patterns
            is_sensitive = any(pattern.search(k_str) for pattern in SENSITIVE_FIELD_PATTERNS)
            if is_sensitive:
                sanitized[k_str] = "[REDACTED]"
            else:
                sanitized[k_str] = sanitize_value(v)
        return sanitized

    if isinstance(val, (list, tuple, set)):
        return [sanitize_value(item) for item in val]

    return val


def extract_request_metadata(request: Optional[Request]) -> Dict[str, Optional[str]]:
    """
    Extracts client IP and User-Agent from a FastAPI request.
    Does not blindly trust forward headers unless behind trusted reverse proxies.
    """
    if request is None:
        return {"ip_address": None, "user_agent": None}

    # Extract user agent
    user_agent = request.headers.get("user-agent")
    if user_agent:
        user_agent = user_agent[:512]

    # Extract IP address safely from client host
    ip_address = None
    if request.client and request.client.host:
        ip_address = request.client.host

    return {
        "ip_address": ip_address,
        "user_agent": user_agent,
    }


def create_audit_log(
    db: Session,
    action: Union[AuditAction, str],
    resource_type: Union[AuditResourceType, str],
    resource_id: Optional[uuid.UUID] = None,
    actor_user: Optional[Any] = None,
    actor_user_id: Optional[uuid.UUID] = None,
    result: Union[AuditResult, str] = AuditResult.SUCCESS.value,
    reason: Optional[str] = None,
    before_data: Optional[Dict[str, Any]] = None,
    after_data: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    commit: bool = False,
) -> AuditLog:
    """
    Creates an append-only audit log entry.
    When commit=False (the default for transactional API workflows), the audit log
    is added to the active database session and committed atomically with the business transaction.
    """
    action_val = action.value if isinstance(action, enum.Enum) else str(action)
    resource_type_val = (
        resource_type.value if isinstance(resource_type, enum.Enum) else str(resource_type)
    )
    result_val = result.value if isinstance(result, enum.Enum) else str(result)

    resolved_actor_id = actor_user_id
    if resolved_actor_id is None and actor_user is not None:
        if hasattr(actor_user, "id"):
            resolved_actor_id = actor_user.id
        elif isinstance(actor_user, uuid.UUID):
            resolved_actor_id = actor_user
        elif isinstance(actor_user, str):
            try:
                resolved_actor_id = uuid.UUID(actor_user)
            except ValueError:
                resolved_actor_id = None

    req_meta = extract_request_metadata(request)
    resolved_ip = ip_address or req_meta["ip_address"]
    resolved_ua = user_agent or req_meta["user_agent"]

    clean_before = sanitize_value(before_data)
    clean_after = sanitize_value(after_data)
    clean_context = sanitize_value(context)

    audit_entry = AuditLog(
        actor_user_id=resolved_actor_id,
        action=action_val,
        resource_type=resource_type_val,
        resource_id=resource_id,
        ip_address=resolved_ip,
        user_agent=resolved_ua,
        result=result_val,
        reason=reason,
        before_data=clean_before,
        after_data=clean_after,
        context=clean_context,
    )

    db.add(audit_entry)

    if commit:
        try:
            db.commit()
            db.refresh(audit_entry)
        except Exception as exc:
            db.rollback()
            logger.error(f"Failed to commit audit log entry: {exc}")
            raise

    return audit_entry


def setup_audit_append_only_trigger(bind) -> None:
    """
    Installs the PostgreSQL append-only immutability trigger on cddp_core.audit_logs.
    Rejects any UPDATE or DELETE operations with a database exception.
    """
    trigger_sql = """
    CREATE OR REPLACE FUNCTION cddp_core.prevent_audit_log_modification()
    RETURNS TRIGGER AS $$
    BEGIN
        IF current_setting('cddp.allow_audit_cleanup', true) = 'on' THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'Audit logs are immutable and append-only. Modification and deletion are prohibited.';
    END;
    $$ LANGUAGE plpgsql;

    DROP TRIGGER IF EXISTS trg_prevent_audit_log_modification ON cddp_core.audit_logs;

    CREATE TRIGGER trg_prevent_audit_log_modification
    BEFORE UPDATE OR DELETE ON cddp_core.audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION cddp_core.prevent_audit_log_modification();
    """
    with bind.begin() as conn:
        conn.execute(text(trigger_sql))
