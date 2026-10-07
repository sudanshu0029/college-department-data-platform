import uuid
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, List

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear
    from app.models.submission import Submission


class Semester(Base):
    """
    Semester model partitioning an Academic Year into Odd and Even sessions.
    Enforces uniqueness of semester type within an academic year.
    """

    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "code",
            name="uq_semesters_academic_year_code",
        ),
        CheckConstraint(
            "code IN ('ODD', 'EVEN')",
            name="ck_semesters_code",
        ),
        CheckConstraint(
            "end_date > start_date",
            name="ck_semesters_date_order",
        ),
        CheckConstraint(
            "status IN ('UPCOMING', 'ACTIVE', 'CLOSED')",
            name="ck_semesters_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default="UPCOMING",
        server_default=text("'UPCOMING'"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    academic_year: Mapped["AcademicYear"] = relationship(
        "AcademicYear",
        back_populates="semesters",
    )
    submissions: Mapped[List["Submission"]] = relationship(
        "Submission",
        back_populates="semester",
    )

    def __repr__(self) -> str:
        return f"<Semester(id={self.id}, code='{self.code}', status='{self.status}')>"
