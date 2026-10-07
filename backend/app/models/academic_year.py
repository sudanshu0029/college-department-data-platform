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
    from app.models.academic_year_category import AcademicYearCategory
    from app.models.department import Department
    from app.models.semester import Semester
    from app.models.submission import Submission


class AcademicYear(Base):
    """
    Academic Year lifecycle entity (DRAFT, ACTIVE, ARCHIVED).
    Scoped by Department, containing Odd and Even Semesters.
    """

    __tablename__ = "academic_years"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "name",
            name="uq_academic_years_department_name",
        ),
        CheckConstraint(
            "end_date > start_date",
            name="ck_academic_years_date_order",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')",
            name="ck_academic_years_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(32),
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
        default="DRAFT",
        server_default=text("'DRAFT'"),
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
    department: Mapped["Department"] = relationship(
        "Department",
        back_populates="academic_years",
    )
    semesters: Mapped[List["Semester"]] = relationship(
        "Semester",
        back_populates="academic_year",
        cascade="all, delete-orphan",
    )
    submissions: Mapped[List["Submission"]] = relationship(
        "Submission",
        back_populates="academic_year",
    )
    category_configs: Mapped[List["AcademicYearCategory"]] = relationship(
        "AcademicYearCategory",
        back_populates="academic_year",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<AcademicYear(id={self.id}, name='{self.name}', status='{self.status}')>"
