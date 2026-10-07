import logging
import re
import sys
from typing import Optional

# Regular expression to sanitize any accidentally included tokens or passwords
_SECRET_PATTERN = re.compile(r"(password|token|secret|jwt|key)=([^\s&]+)", re.IGNORECASE)


class ETLSanitizingFormatter(logging.Formatter):
    """
    Custom log formatter that masks sensitive fields such as passwords,
    tokens, and credentials from log outputs.
    """

    def format(self, record: logging.LogRecord) -> str:
        orig = super().format(record)
        return _SECRET_PATTERN.sub(r"\1=***", orig)


def setup_etl_logging(
    log_level: str = "INFO",
    run_id: Optional[str] = None,
    verbose: bool = False,
) -> logging.Logger:
    """
    Configures and returns the central logger for the ETL pipeline.
    """
    resolved_level = logging.DEBUG if verbose else getattr(logging, log_level.upper(), logging.INFO)

    logger = logging.getLogger("etl")
    logger.setLevel(resolved_level)

    # Avoid duplicate handlers if setup is called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(resolved_level)
        fmt = (
            "[%(asctime)s] [%(levelname)s] [ETL"
            + (f":{run_id[:8]}" if run_id else "")
            + "] %(message)s"
        )
        formatter = ETLSanitizingFormatter(fmt, datefmt="%Y-%m-%d %H:%M:%S")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    else:
        logger.setLevel(resolved_level)
        for h in logger.handlers:
            h.setLevel(resolved_level)

    return logger
