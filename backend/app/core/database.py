from typing import Generator
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# Initialize SQLAlchemy engine with connection health validation (pool_pre_ping)
# pool_pre_ping=True tests connections for liveness before vending them, preventing stale connection errors
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Factory for creating database sessions per request
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """
    Base class for all CDDP core OLTP database models (SQLAlchemy 2.0 style).
    Bound to the 'cddp_core' PostgreSQL schema.
    """

    metadata = MetaData(schema="cddp_core")


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency yielding a transactional SQLAlchemy database session.
    Guarantees session cleanup upon completion of request handling.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
