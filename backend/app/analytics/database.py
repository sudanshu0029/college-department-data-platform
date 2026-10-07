from typing import Generator
from sqlalchemy.orm import Session, sessionmaker

from app.analytics.models.base import AnalyticsBase
from app.core.database import engine

# Factory for creating analytics database sessions
AnalyticsSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_analytics_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency / service helper yielding an analytics database session.
    Targets the shared PostgreSQL engine with models mapped to 'cddp_analytics'.
    """
    db = AnalyticsSessionLocal()
    try:
        yield db
    finally:
        db.close()
