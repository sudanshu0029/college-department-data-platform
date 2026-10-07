import re
from datetime import date, datetime
from typing import Any, Dict, Optional

SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "refresh_token",
    "jwt",
    "secret",
    "secret_key",
    "s3_secret_key",
    "credentials",
    "binary_data",
}

_URL_PASSWORD_RE = re.compile(r"://([^:]+):([^@]+)@")


def sanitize_raw_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes raw record dictionary before persisting into quarantine or logging.
    Removes sensitive keys (passwords, tokens, secrets) and converts non-serializable objects.
    """
    sanitized: Dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in SENSITIVE_KEYS or any(s in k.lower() for s in ("password", "secret", "token")):
            sanitized[k] = "***REDACTED***"
        elif isinstance(v, (datetime, date)):
            sanitized[k] = v.isoformat()
        elif hasattr(v, "__str__") and not isinstance(v, (int, float, bool, list, dict, type(None))):
            sanitized[k] = str(v)
        else:
            sanitized[k] = v
    return sanitized


def format_date_key(dt: Optional[datetime | date]) -> Optional[int]:
    """
    Converts a date or datetime object into the standard integer date key (YYYYMMDD).
    Returns None if the input is None.
    """
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return dt.year * 10000 + dt.month * 100 + dt.day
    if isinstance(dt, date):
        return dt.year * 10000 + dt.month * 100 + dt.day
    return None


def clean_string(val: Optional[str]) -> Optional[str]:
    """
    Normalizes whitespace and converts blank strings to None.
    """
    if val is None:
        return None
    cleaned = " ".join(val.split()).strip()
    return cleaned if cleaned else None


def safe_error_summary(exc: Exception) -> str:
    """
    Generates a concise, safe summary of an exception without leaking credentials,
    connection URLs, or internal security tokens.
    """
    msg = str(exc)
    # Mask username:password in URLs
    safe_msg = _URL_PASSWORD_RE.sub(r"://\1:***@", msg)
    # Truncate if excessively long
    if len(safe_msg) > 500:
        safe_msg = safe_msg[:497] + "..."
    return f"{exc.__class__.__name__}: {safe_msg}"
