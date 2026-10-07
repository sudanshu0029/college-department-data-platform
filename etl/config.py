import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _load_env_file(filepath: Path) -> None:
    """Simple parser to load .env variables if not already set in os.environ."""
    if not filepath.exists() or not filepath.is_file():
        return
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip("'\"")
            if k not in os.environ:
                os.environ[k] = v


# Load environment files from current directory, etl/, or backend/
_curr_dir = Path(__file__).resolve().parent
_root_dir = _curr_dir.parent
_load_env_file(_curr_dir / ".env")
_load_env_file(_root_dir / ".env")
_load_env_file(_root_dir / "backend" / ".env")


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def _get_default_db_url() -> str:
    user = os.getenv("DATABASE_USER", "postgres")
    password = os.getenv("DATABASE_PASSWORD", "postgres")
    host = os.getenv("DATABASE_HOST", "localhost")
    port = os.getenv("DATABASE_PORT", "5432")
    dbname = os.getenv("DATABASE_NAME", "cddp")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}"


@dataclass
class ETLConfig:
    source_database_url: str
    target_database_url: str
    source_schema: str = "cddp_core"
    target_schema: str = "cddp_analytics"
    batch_size: int = 1000
    log_level: str = "INFO"
    quarantine_enabled: bool = True
    pipeline_name: str = "cddp_departmental_etl"

    @classmethod
    def from_env(cls) -> "ETLConfig":
        default_url = _get_default_db_url()
        source_url = _normalize_db_url(os.getenv("ETL_SOURCE_DATABASE_URL") or default_url)
        target_url = _normalize_db_url(os.getenv("ETL_TARGET_DATABASE_URL") or source_url)

        batch_size_str = os.getenv("ETL_BATCH_SIZE", "1000")
        try:
            batch_size = int(batch_size_str)
        except ValueError:
            batch_size = 1000

        log_level = os.getenv("ETL_LOG_LEVEL", "INFO").upper()

        quarantine_str = os.getenv("ETL_QUARANTINE_ENABLED", "true").lower()
        quarantine_enabled = quarantine_str in ("true", "1", "yes", "on")

        source_schema = os.getenv("ETL_SOURCE_SCHEMA", "cddp_core")
        target_schema = os.getenv("ETL_TARGET_SCHEMA", "cddp_analytics")

        return cls(
            source_database_url=source_url,
            target_database_url=target_url,
            source_schema=source_schema,
            target_schema=target_schema,
            batch_size=batch_size,
            log_level=log_level,
            quarantine_enabled=quarantine_enabled,
        )


def get_etl_config() -> ETLConfig:
    return ETLConfig.from_env()
