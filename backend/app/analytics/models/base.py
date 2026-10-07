from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# Dedicated metadata for the analytics dimensional star-schema
analytics_metadata = MetaData(schema=settings.ANALYTICS_SCHEMA)


class AnalyticsBase(DeclarativeBase):
    """
    Base class for all CDDP OLAP analytics dimensional database models.
    Bound strictly to the 'cddp_analytics' PostgreSQL schema.
    """

    metadata = analytics_metadata
