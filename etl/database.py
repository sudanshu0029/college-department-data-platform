from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from etl.config import ETLConfig, get_etl_config

_source_engine: Optional[Engine] = None
_target_engine: Optional[Engine] = None


def get_source_engine(config: Optional[ETLConfig] = None) -> Engine:
    global _source_engine
    if _source_engine is None:
        cfg = config or get_etl_config()
        _source_engine = create_engine(
            cfg.source_database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
    return _source_engine


def get_target_engine(config: Optional[ETLConfig] = None) -> Engine:
    global _target_engine
    if _target_engine is None:
        cfg = config or get_etl_config()
        _target_engine = create_engine(
            cfg.target_database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
    return _target_engine


def get_source_session_factory(config: Optional[ETLConfig] = None) -> sessionmaker[Session]:
    engine = get_source_engine(config)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_target_session_factory(config: Optional[ETLConfig] = None) -> sessionmaker[Session]:
    engine = get_target_engine(config)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


@contextmanager
def get_source_session(config: Optional[ETLConfig] = None) -> Generator[Session, None, None]:
    """
    Context manager yielding a strictly READ-ONLY session against the OLTP database.
    Enforces READ ONLY transaction isolation and guarantees rollback on completion
    to ensure operational records can NEVER be modified.
    """
    factory = get_source_session_factory(config)
    session = factory()
    try:
        # Enforce PostgreSQL READ ONLY transaction mode
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session
    finally:
        session.rollback()  # Always rollback read-only transactions
        session.close()


@contextmanager
def get_target_session(config: Optional[ETLConfig] = None) -> Generator[Session, None, None]:
    """
    Context manager yielding a read-write session targeting cddp_analytics.
    Manages transaction commit/rollback explicitly.
    """
    factory = get_target_session_factory(config)
    session = factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_etl_tables(engine: Optional[Engine] = None, config: Optional[ETLConfig] = None) -> None:
    """
    Ensures cddp_analytics schema and control tables (etl_runs, etl_quarantine) exist.
    """
    cfg = config or get_etl_config()
    target_engine = engine or get_target_engine(cfg)

    create_schema_sql = f"CREATE SCHEMA IF NOT EXISTS {cfg.target_schema};"
    create_runs_sql = f"""
    CREATE TABLE IF NOT EXISTS {cfg.target_schema}.etl_runs (
        run_id UUID PRIMARY KEY,
        pipeline_name VARCHAR(64) NOT NULL,
        started_at TIMESTAMPTZ NOT NULL,
        completed_at TIMESTAMPTZ,
        status VARCHAR(32) NOT NULL,
        rows_extracted INTEGER NOT NULL DEFAULT 0,
        rows_validated INTEGER NOT NULL DEFAULT 0,
        rows_quarantined INTEGER NOT NULL DEFAULT 0,
        rows_loaded INTEGER NOT NULL DEFAULT 0,
        error_message TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
    );
    """
    create_quarantine_sql = f"""
    CREATE TABLE IF NOT EXISTS {cfg.target_schema}.etl_quarantine (
        quarantine_id UUID PRIMARY KEY,
        run_id UUID NOT NULL REFERENCES {cfg.target_schema}.etl_runs(run_id) ON DELETE CASCADE,
        source_table VARCHAR(64) NOT NULL,
        source_record_id VARCHAR(64),
        error_type VARCHAR(64) NOT NULL,
        error_message TEXT NOT NULL,
        raw_data JSONB NOT NULL,
        quarantined_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
    );
    CREATE INDEX IF NOT EXISTS idx_etl_quarantine_run_id ON {cfg.target_schema}.etl_quarantine(run_id);
    """

    with target_engine.begin() as conn:
        conn.execute(text(create_schema_sql))
        conn.execute(text(create_runs_sql))
        conn.execute(text(create_quarantine_sql))
