import os
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import select, text

# Bootstrap paths
_root = Path(__file__).resolve().parent.parent.parent
_backend = _root / "backend"
for p in (str(_root), str(_backend)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.database import SessionLocal, engine
from app.core.security import verify_password
from app.models.academic_year import AcademicYear
from app.models.academic_year_category import AcademicYearCategory
from app.models.category import Category
from app.models.department import Department
from app.models.faculty import Faculty
from app.models.semester import Semester
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import User

from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_faculty import DimFaculty
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.analytics.models.etl_run import EtlRun
from app.analytics.models.fact_placements import FactPlacements
from app.analytics.models.fact_research import FactResearch
from app.analytics.models.fact_submissions import FactSubmissions

from etl.database import get_target_session
from etl.pipeline import run_pipeline
from etl.seed.seed_data import (
    SeedSummary,
    check_development_environment,
    get_seed_uuid,
    reset_seed_data,
    seed_development_data,
)


@pytest.fixture(scope="module", autouse=True)
def setup_seed_environment():
    """Ensure seeded environment is initialized for the test module."""
    session = SessionLocal()
    try:
        seed_development_data(session, reset=False)
    finally:
        session.close()


# ------------------------------------------------------------------------------
# 1. Safety & Determinism Tests
# ------------------------------------------------------------------------------


def test_seed_development_only_guard():
    """1. check_development_environment aborts with RuntimeError in production."""
    orig_env = os.environ.get("APP_ENV")
    try:
        os.environ["APP_ENV"] = "production"
        with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION"):
            check_development_environment()

        os.environ["APP_ENV"] = "staging"
        with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION"):
            check_development_environment()

        os.environ["APP_ENV"] = "development"
        # Should not raise in development
        check_development_environment()
    finally:
        if orig_env is not None:
            os.environ["APP_ENV"] = orig_env
        else:
            os.environ["APP_ENV"] = "development"


def test_seed_deterministic_identifiers():
    """2. get_seed_uuid returns predictable, repeatable UUID5 values."""
    id1 = get_seed_uuid("dept", "CSE")
    id2 = get_seed_uuid("dept", "CSE")
    id_other = get_seed_uuid("dept", "ISE")

    assert id1 == id2
    assert id1 != id_other
    assert isinstance(id1, uuid.UUID)


# ------------------------------------------------------------------------------
# 2. Seed Creation & Idempotency Tests
# ------------------------------------------------------------------------------


def test_seed_data_creation_counts():
    """3. seed_development_data returns expected entity counts."""
    session = SessionLocal()
    try:
        summary = seed_development_data(session, reset=False)
        assert isinstance(summary, SeedSummary)
        assert summary.departments == 2
        assert summary.academic_years == 4
        assert summary.semesters == 8
        assert summary.categories == 7
        assert summary.category_configs == 28
        assert summary.users == 13
        assert summary.faculty == 4
        assert summary.students == 8
        assert summary.submissions == 20
        assert summary.documents == 10
    finally:
        session.close()


def test_seed_data_idempotency():
    """4. Running seed_development_data twice does not duplicate records."""
    session = SessionLocal()
    try:
        # First execution
        summary1 = seed_development_data(session, reset=False)
        # Second execution
        summary2 = seed_development_data(session, reset=False)

        assert summary1.departments == summary2.departments
        assert summary1.submissions == summary2.submissions

        dept_count = session.execute(
            select(Department).where(Department.code.in_(["CSE", "ISE"]))
        ).scalars().all()
        assert len(dept_count) == 2
    finally:
        session.close()


def test_seed_data_reset_safety():
    """5. reset_seed_data deletes only seed-created entities and is re-seedable."""
    session = SessionLocal()
    try:
        deleted = reset_seed_data(session)
        assert deleted > 0

        # Verify seed records removed
        remaining = session.execute(
            select(Department).where(Department.code.in_(["CSE", "ISE"]))
        ).scalars().all()
        assert len(remaining) == 0

        # Re-seed to restore development state
        re_seeded = seed_development_data(session, reset=False)
        assert re_seeded.submissions == 20
    finally:
        session.close()


# ------------------------------------------------------------------------------
# 3. Domain Model Verification Tests
# ------------------------------------------------------------------------------


def test_seed_department_attributes():
    """6. Seeded departments have valid codes and active state."""
    session = SessionLocal()
    try:
        cse = session.get(Department, get_seed_uuid("dept", "CSE"))
        ise = session.get(Department, get_seed_uuid("dept", "ISE"))
        assert cse is not None and cse.is_active is True and cse.name == "Computer Science and Engineering"
        assert ise is not None and ise.is_active is True and ise.name == "Information Science and Engineering"
    finally:
        session.close()


def test_seed_academic_year_lifecycle():
    """7. Seeded academic years have valid date orders and active/archived statuses."""
    session = SessionLocal()
    try:
        ay_active = session.get(AcademicYear, get_seed_uuid("ay", "CSE:2026-27"))
        ay_archived = session.get(AcademicYear, get_seed_uuid("ay", "CSE:2025-26"))

        assert ay_active.status == "ACTIVE"
        assert ay_active.end_date > ay_active.start_date
        assert ay_archived.status == "ARCHIVED"
        assert ay_archived.end_date > ay_archived.start_date
    finally:
        session.close()


def test_seed_semester_attributes():
    """8. Seeded semesters have ODD and EVEN codes and reference academic years."""
    session = SessionLocal()
    try:
        sem_odd = session.get(Semester, get_seed_uuid("sem", "CSE:2026-27:ODD"))
        sem_even = session.get(Semester, get_seed_uuid("sem", "CSE:2026-27:EVEN"))

        assert sem_odd.code == "ODD"
        assert sem_even.code == "EVEN"
        assert sem_odd.start_date < sem_odd.end_date
        assert sem_odd.academic_year_id == get_seed_uuid("ay", "CSE:2026-27")
    finally:
        session.close()


def test_seed_category_and_configurations():
    """9. Seeded categories exist and are enabled for academic years."""
    session = SessionLocal()
    try:
        cat = session.get(Category, get_seed_uuid("cat", "DEV_HACKATHON"))
        assert cat is not None and cat.is_active is True

        ay_id = get_seed_uuid("ay", "CSE:2026-27")
        config = session.get(
            AcademicYearCategory, get_seed_uuid("ayc", f"{ay_id}:{cat.id}")
        )
        assert config is not None
        assert config.is_enabled is True
    finally:
        session.close()


def test_seed_users_and_password_hash():
    """10. Seeded users exist with valid Argon2id hashed passwords."""
    session = SessionLocal()
    try:
        admin = session.get(User, get_seed_uuid("user", "admin"))
        assert admin is not None
        assert admin.role == "ADMIN"
        # Verify development password hash matches
        assert verify_password("DevPassword123!", admin.password_hash) is True
    finally:
        session.close()


def test_seed_faculty_attributes():
    """11. Faculty members have valid employee IDs, designations, and HOD roles."""
    session = SessionLocal()
    try:
        fac = session.get(Faculty, get_seed_uuid("faculty", "fac-1"))
        assert fac is not None
        assert fac.employee_id == "EMP-CSE-001"
        assert "HOD" in fac.designation
        assert fac.department_id == get_seed_uuid("dept", "CSE")

        user = session.get(User, fac.user_id)
        assert user.role == "HOD"
    finally:
        session.close()


def test_seed_student_profiles():
    """12. Students have valid department references, roll numbers, and admission years."""
    session = SessionLocal()
    try:
        stu = session.get(Student, get_seed_uuid("student", "stu-1"))
        assert stu is not None
        assert stu.roll_number == "1CD24CS001"
        assert stu.admission_year == 2024
        assert stu.graduation_year == 2028
        assert stu.department_id == get_seed_uuid("dept", "CSE")
    finally:
        session.close()


# ------------------------------------------------------------------------------
# 4. Submission & Document Workflow Tests
# ------------------------------------------------------------------------------


def test_seed_submission_counts_and_distribution():
    """13. Exactly 20 submissions distributed across departments."""
    session = SessionLocal()
    try:
        subs = session.execute(
            select(Submission).where(
                Submission.id.in_([get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)])
            )
        ).scalars().all()
        assert len(subs) == 20
    finally:
        session.close()


def test_seed_workflow_state_distribution():
    """14. Seed submissions satisfy exact workflow distribution: 4 DRAFT, 4 PENDING, 6 APPROVED, 6 REJECTED."""
    session = SessionLocal()
    try:
        subs = session.execute(
            select(Submission).where(
                Submission.id.in_([get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)])
            )
        ).scalars().all()

        drafts = [s for s in subs if s.status == "DRAFT"]
        pendings = [s for s in subs if s.status == "PENDING_REVIEW"]
        approved = [s for s in subs if s.status == "APPROVED"]
        rejected = [s for s in subs if s.status == "REJECTED"]

        assert len(drafts) == 4
        assert len(pendings) == 4
        assert len(approved) == 6
        assert len(rejected) == 6
    finally:
        session.close()


def test_seed_rejected_submissions_have_reasons():
    """15. Rejected submissions have rejection timestamps and detailed reasons."""
    session = SessionLocal()
    try:
        subs = session.execute(
            select(Submission).where(
                Submission.id.in_([get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)]),
                Submission.status == "REJECTED",
            )
        ).scalars().all()

        for s in subs:
            assert s.rejected_at is not None
            assert s.rejection_reason is not None
            assert len(s.rejection_reason.strip()) > 10
            assert s.approved_at is None
    finally:
        session.close()


def test_seed_approved_submissions_have_timestamps():
    """16. Approved submissions have approved_at timestamps and no rejection reason."""
    session = SessionLocal()
    try:
        subs = session.execute(
            select(Submission).where(
                Submission.id.in_([get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)]),
                Submission.status == "APPROVED",
            )
        ).scalars().all()

        for s in subs:
            assert s.approved_at is not None
            assert s.submitted_at is not None
            assert s.rejected_at is None
    finally:
        session.close()


def test_seed_document_metadata_validity():
    """17. Seeded documents have valid file sizes, mime types, and sha256 hashes."""
    session = SessionLocal()
    try:
        docs = session.execute(
            select(SubmissionDocument).where(SubmissionDocument.object_key.like("dev-seed/%"))
        ).scalars().all()

        assert len(docs) == 10
        # 8 distinct submissions have documents attached
        distinct_subs = {d.submission_id for d in docs}
        assert len(distinct_subs) == 8

        for d in docs:
            assert d.file_size > 0
            assert d.mime_type in ("application/pdf", "image/png", "image/jpeg")
            assert len(d.sha256_hash) == 64
    finally:
        session.close()


def test_seed_no_research_source_data():
    """18. Confirms no fake research source tables exist in cddp_core."""
    with engine.connect() as conn:
        res = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema = 'cddp_core' AND table_name LIKE '%research%'"
            )
        ).scalar()
        assert res == 0


def test_seed_no_placement_source_data():
    """19. Confirms no fake placement source tables exist in cddp_core."""
    with engine.connect() as conn:
        res = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema = 'cddp_core' AND table_name LIKE '%placement%'"
            )
        ).scalar()
        assert res == 0


# ------------------------------------------------------------------------------
# 5. End-to-End ETL Verification Tests
# ------------------------------------------------------------------------------


def test_e2e_full_etl_execution():
    """20. Full ETL pipeline extracts and loads seeded data with status SUCCESS."""
    res = run_pipeline(incremental=False)
    assert res.status == "SUCCESS"
    assert res.rows_extracted >= 53
    assert res.rows_loaded >= 20
    assert res.rows_quarantined == 0


def test_e2e_warehouse_dimension_counts():
    """21. Dimensions in cddp_analytics are populated from seeded records."""
    with get_target_session() as session:
        dept_count = session.execute(
            select(DimDepartment).where(DimDepartment.department_key > 0)
        ).scalars().all()
        stu_count = session.execute(
            select(DimStudent).where(DimStudent.student_key > 0)
        ).scalars().all()
        fac_count = session.execute(
            select(DimFaculty).where(DimFaculty.faculty_key > 0)
        ).scalars().all()
        cat_count = session.execute(
            select(DimCategory).where(DimCategory.category_key > 0)
        ).scalars().all()

        assert len(dept_count) >= 2
        assert len(stu_count) >= 8
        assert len(fac_count) >= 4
        assert len(cat_count) >= 7


def test_e2e_warehouse_fact_counts_match_source():
    """22. Warehouse submission facts count matches source submissions."""
    with get_target_session() as session:
        facts = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id.in_(
                    [get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)]
                )
            )
        ).scalars().all()
        assert len(facts) == 20


def test_e2e_fact_measures_accuracy():
    """23. fact_submissions measures accurately reflect submission statuses."""
    with get_target_session() as session:
        sub_approved = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id == get_seed_uuid("submission", "sub-9")
            )
        ).scalar_one()
        assert sub_approved.submission_count == 1
        assert sub_approved.approved_count == 1
        assert sub_approved.rejected_count == 0
        assert sub_approved.pending_count == 0
        assert sub_approved.document_count == 1

        sub_rejected = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id == get_seed_uuid("submission", "sub-15")
            )
        ).scalar_one()
        assert sub_rejected.submission_count == 1
        assert sub_rejected.approved_count == 0
        assert sub_rejected.rejected_count == 1
        assert sub_rejected.pending_count == 0
        assert sub_rejected.document_count == 1

        sub_pending = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id == get_seed_uuid("submission", "sub-5")
            )
        ).scalar_one()
        assert sub_pending.submission_count == 1
        assert sub_pending.approved_count == 0
        assert sub_pending.rejected_count == 0
        assert sub_pending.pending_count == 1
        assert sub_pending.document_count == 1

        sub_draft = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id == get_seed_uuid("submission", "sub-1")
            )
        ).scalar_one()
        assert sub_draft.submission_count == 1
        assert sub_draft.approved_count == 0
        assert sub_draft.rejected_count == 0
        assert sub_draft.pending_count == 0
        assert sub_draft.document_count == 2  # sub-1 has 2 documents


def test_e2e_dimension_relationships_traversal():
    """24. fact_submissions links to dim_student, dim_department, dim_semester, dim_academic_year."""
    with get_target_session() as session:
        fact = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id == get_seed_uuid("submission", "sub-9")
            )
        ).scalar_one()

        assert fact.student_key > 0
        assert fact.department_key > 0
        assert fact.academic_year_key > 0
        assert fact.semester_key > 0

        student = session.get(DimStudent, fact.student_key)
        assert student is not None
        assert student.roll_number == "1CD24CS001"

        dept = session.get(DimDepartment, fact.department_key)
        assert dept is not None
        assert dept.department_code == "CSE"


def test_e2e_scd2_student_attribute_change():
    """25. Modifying tracked student attribute in OLTP triggers SCD2 expiration and new row creation."""
    session = SessionLocal()
    stu_id = get_seed_uuid("student", "stu-1")
    try:
        stu = session.get(Student, stu_id)
        # Update graduation year (tracked attribute) and updated_at
        stu.graduation_year = 2029
        stu.updated_at = datetime.now(timezone.utc)
        session.commit()
    finally:
        session.close()

    # Run incremental ETL to capture update
    res = run_pipeline(incremental=True)
    assert res.status == "SUCCESS"

    with get_target_session() as target_session:
        rows = target_session.execute(
            select(DimStudent).where(DimStudent.student_id == stu_id).order_by(DimStudent.student_key.asc())
        ).scalars().all()

        assert len(rows) >= 2
        expired_row = rows[-2]
        current_row = rows[-1]

        assert expired_row.is_current is False
        assert expired_row.effective_end_date is not None

        assert current_row.is_current is True
        assert current_row.effective_end_date is None
        assert current_row.graduation_year == 2029
        assert current_row.student_key != expired_row.student_key


def test_e2e_etl_idempotency_no_duplicate_facts():
    """26. Running full ETL twice preserves fact count and surrogate keys."""
    res1 = run_pipeline(incremental=False)
    res2 = run_pipeline(incremental=False)

    assert res1.status == "SUCCESS"
    assert res2.status == "SUCCESS"

    with get_target_session() as session:
        seed_subs = session.execute(
            select(FactSubmissions).where(
                FactSubmissions.submission_id.in_(
                    [get_seed_uuid("submission", f"sub-{i}") for i in range(1, 21)]
                )
            )
        ).scalars().all()
        assert len(seed_subs) == 20


def test_e2e_incremental_etl_zero_changes():
    """27. Incremental ETL with no subsequent source changes extracts 0 rows with SUCCESS status."""
    res = run_pipeline(incremental=True)
    assert res.status == "SUCCESS"
    assert res.rows_extracted == 0
    assert res.rows_loaded == 0


def test_e2e_etl_run_metadata():
    """28. cddp_analytics.etl_runs contains successful run records with timings and row counts."""
    with get_target_session() as session:
        runs = session.execute(
            select(EtlRun).order_by(EtlRun.started_at.desc()).limit(5)
        ).scalars().all()

        assert len(runs) > 0
        latest = runs[0]
        assert latest.status in ("SUCCESS", "PARTIAL")
        assert latest.completed_at is not None
        assert latest.rows_loaded >= 0
        assert latest.pipeline_name == "cddp_departmental_etl"
