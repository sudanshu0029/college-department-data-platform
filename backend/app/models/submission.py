import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear
    from app.models.category import Category
    from app.models.semester import Semester
    from app.models.student import Student
    from app.models.submission_document import SubmissionDocument


class SubmissionStatus(str, enum.Enum):
    """
    Finite State Machine statuses for student submissions.
    """

    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class Submission(Base):
    """
    Core student claim entity submitted for faculty verification.
    Scoped by Student, Category, Academic Year, and Semester.
    """

    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED')",
            name="ck_submissions_status",
        ),
        CheckConstraint(
            "(status != 'REJECTED') OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) > 0)",
            name="ck_submissions_rejection_reason",
        ),
        CheckConstraint(
            "(status != 'APPROVED') OR (approved_at IS NOT NULL)",
            name="ck_submissions_approved_at",
        ),
        CheckConstraint(
            "(status != 'REJECTED') OR (rejected_at IS NOT NULL)",
            name="ck_submissions_rejected_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("students.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=SubmissionStatus.DRAFT.value,
        server_default=text("'DRAFT'"),
        nullable=False,
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rejected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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
    student: Mapped["Student"] = relationship(
        "Student",
        back_populates="submissions",
    )
    academic_year: Mapped["AcademicYear"] = relationship(
        "AcademicYear",
        back_populates="submissions",
    )
    semester: Mapped["Semester"] = relationship(
        "Semester",
        back_populates="submissions",
    )
    category: Mapped["Category"] = relationship(
        "Category",
        back_populates="submissions",
    )
    documents: Mapped[list["SubmissionDocument"]] = relationship(
        "SubmissionDocument",
        back_populates="submission",
        cascade="all, delete-orphan",
    )

    def validate_academic_year_and_semester_consistency(self) -> None:
        """
        Application-level validation verifying that the linked semester belongs
        to the chosen academic year. Prevents cross-year semester anomalies.

        NOTE on stronger database-level enforcement:
        PostgreSQL can enforce this directly at the schema level using a composite
        foreign key:
          FOREIGN KEY (academic_year_id, semester_id)
          REFERENCES semesters(academic_year_id, id)
        which requires a composite unique index on semesters(academic_year_id, id).
        """
        if self.semester is not None and self.academic_year_id is not None:
            if self.semester.academic_year_id != self.academic_year_id:
                raise ValueError(
                    f"Validation Error: Semester '{self.semester_id}' belongs to "
                    f"Academic Year '{self.semester.academic_year_id}', "
                    f"not the selected Academic Year '{self.academic_year_id}'."
                )

    def __repr__(self) -> str:
        return f"<Submission(id={self.id}, title='{self.title}', status='{self.status}')>"
