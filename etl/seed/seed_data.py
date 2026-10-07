import argparse
import hashlib
import logging
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

# Ensure backend and etl are on sys.path
_root = Path(__file__).resolve().parent.parent.parent
_backend = _root / "backend"
for p in (str(_root), str(_backend)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models.academic_year import AcademicYear
from app.models.academic_year_category import AcademicYearCategory
from app.models.category import Category
from app.models.department import Department
from app.models.faculty import Faculty
from app.models.semester import Semester
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import User, UserRole

logger = logging.getLogger("etl.seed")

# Deterministic namespace for predictable development UUID generation
SEED_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "cddp.dev.seed")


def get_seed_uuid(entity_type: str, key: str) -> uuid.UUID:
    """Generates deterministic UUID5 for a given entity type and natural key."""
    return uuid.uuid5(SEED_NAMESPACE, f"{entity_type}:{key}")


def check_development_environment() -> None:
    """
    Enforces that seed operations run strictly in development environments.
    Raises RuntimeError if APP_ENV is not 'development'.
    """
    env = os.getenv("APP_ENV", "development").strip().lower()
    if env != "development":
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: Seed data execution aborted! "
            f"APP_ENV must be explicitly 'development' (current: '{env}'). "
            f"Seeding is strictly prohibited in staging/production environments."
        )


@dataclass
class SeedSummary:
    departments: int
    academic_years: int
    semesters: int
    categories: int
    category_configs: int
    users: int
    faculty: int
    students: int
    submissions: int
    submissions_by_status: Dict[str, int]
    documents: int


def _generate_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def reset_seed_data(session: Session) -> int:
    """
    Safely removes seed-created development records using deterministic identifiers.
    Does NOT drop schemas or delete non-seed data.
    """
    check_development_environment()
    logger.info("Resetting development seed records...")

    deleted_count = 0

    # Allow local audit log cleanup if triggers fire during cleanup
    try:
        session.execute(text("SET LOCAL cddp.allow_audit_cleanup = 'on';"))
    except Exception:
        pass

    # 1. Submission Documents
    sub_docs = session.execute(
        select(SubmissionDocument).where(SubmissionDocument.object_key.like("dev-seed/%"))
    ).scalars().all()
    for doc in sub_docs:
        session.delete(doc)
        deleted_count += 1
    session.flush()

    # 2. Submissions
    seed_sub_ids = [get_seed_uuid("submission", f"sub-{i}") for i in range(1, 30)]
    subs = session.execute(
        select(Submission).where(Submission.id.in_(seed_sub_ids))
    ).scalars().all()
    for sub in subs:
        session.delete(sub)
        deleted_count += 1
    session.flush()

    # 3. Academic Year Category Configs
    seed_ay_ids = [
        get_seed_uuid("ay", "CSE:2026-27"),
        get_seed_uuid("ay", "CSE:2025-26"),
        get_seed_uuid("ay", "ISE:2026-27"),
        get_seed_uuid("ay", "ISE:2025-26"),
    ]
    ay_cats = session.execute(
        select(AcademicYearCategory).where(AcademicYearCategory.academic_year_id.in_(seed_ay_ids))
    ).scalars().all()
    for ayc in ay_cats:
        session.delete(ayc)
        deleted_count += 1
    session.flush()

    # 4. Semesters
    sems = session.execute(
        select(Semester).where(Semester.academic_year_id.in_(seed_ay_ids))
    ).scalars().all()
    for sem in sems:
        session.delete(sem)
        deleted_count += 1
    session.flush()

    # 5. Academic Years
    ays = session.execute(
        select(AcademicYear).where(AcademicYear.id.in_(seed_ay_ids))
    ).scalars().all()
    for ay in ays:
        session.delete(ay)
        deleted_count += 1
    session.flush()

    # 6. Students
    seed_stu_ids = [get_seed_uuid("student", f"stu-{i}") for i in range(1, 15)]
    stus = session.execute(
        select(Student).where(Student.id.in_(seed_stu_ids))
    ).scalars().all()
    for stu in stus:
        session.delete(stu)
        deleted_count += 1
    session.flush()

    # 7. Faculty
    seed_fac_ids = [get_seed_uuid("faculty", f"fac-{i}") for i in range(1, 10)]
    facs = session.execute(
        select(Faculty).where(Faculty.id.in_(seed_fac_ids))
    ).scalars().all()
    for fac in facs:
        session.delete(fac)
        deleted_count += 1
    session.flush()

    # 8. Users
    seed_users = session.execute(
        select(User).where(User.email.like("dev.%@cddp.edu") | User.email.like("dr.%@cddp.edu"))
    ).scalars().all()
    for u in seed_users:
        session.delete(u)
        deleted_count += 1
    session.flush()

    # 9. Categories
    seed_cat_codes = [
        "DEV_HACKATHON", "DEV_WORKSHOP", "DEV_INTERNSHIP",
        "DEV_PROJECT", "DEV_RESEARCH", "DEV_SPORTS", "DEV_COMPETITION"
    ]
    cats = session.execute(
        select(Category).where(Category.code.in_(seed_cat_codes))
    ).scalars().all()
    for cat in cats:
        session.delete(cat)
        deleted_count += 1
    session.flush()

    # 10. Departments
    seed_dept_ids = [get_seed_uuid("dept", "CSE"), get_seed_uuid("dept", "ISE")]
    depts = session.execute(
        select(Department).where(Department.id.in_(seed_dept_ids))
    ).scalars().all()
    for d in depts:
        session.delete(d)
        deleted_count += 1
    session.flush()

    session.commit()
    logger.info(f"Reset complete: removed {deleted_count} seed entities")
    return deleted_count


def seed_development_data(session: Session, reset: bool = False) -> SeedSummary:
    """
    Seeds a controlled, relationally complete development dataset into cddp_core.
    Idempotent: Identifies existing entities by deterministic IDs and avoids duplicates.
    """
    check_development_environment()

    if reset:
        reset_seed_data(session)

    logger.info("Seeding development dataset into cddp_core...")
    dev_password_hash = hash_password("DevPassword123!")

    # --------------------------------------------------------------------------
    # 1. Departments (2)
    # --------------------------------------------------------------------------
    dept_configs = [
        ("CSE", "Computer Science and Engineering"),
        ("ISE", "Information Science and Engineering"),
    ]
    dept_map: Dict[str, Department] = {}
    for code, name in dept_configs:
        did = get_seed_uuid("dept", code)
        dept = session.get(Department, did)
        if not dept:
            dept = Department(
                id=did,
                code=code,
                name=name,
                is_active=True,
            )
            session.add(dept)
            session.flush()
        dept_map[code] = dept

    # --------------------------------------------------------------------------
    # 2. Academic Years (4 total: 2 per department)
    # --------------------------------------------------------------------------
    # CSE: 2026-27 (ACTIVE), 2025-26 (ARCHIVED)
    # ISE: 2026-27 (ACTIVE), 2025-26 (ARCHIVED)
    ay_configs = [
        ("CSE", "2026-27", date(2026, 6, 1), date(2027, 5, 31), "ACTIVE"),
        ("CSE", "2025-26", date(2025, 6, 1), date(2026, 5, 31), "ARCHIVED"),
        ("ISE", "2026-27", date(2026, 6, 1), date(2027, 5, 31), "ACTIVE"),
        ("ISE", "2025-26", date(2025, 6, 1), date(2026, 5, 31), "ARCHIVED"),
    ]
    ay_map: Dict[Tuple[str, str], AcademicYear] = {}
    for dept_code, name, start, end, status in ay_configs:
        key = f"{dept_code}:{name}"
        ay_id = get_seed_uuid("ay", key)
        ay = session.get(AcademicYear, ay_id)
        if not ay:
            ay = AcademicYear(
                id=ay_id,
                department_id=dept_map[dept_code].id,
                name=name,
                start_date=start,
                end_date=end,
                status=status,
            )
            session.add(ay)
            session.flush()
        ay_map[(dept_code, name)] = ay

    # --------------------------------------------------------------------------
    # 3. Semesters (8 total: ODD & EVEN per Academic Year)
    # --------------------------------------------------------------------------
    sem_map: Dict[Tuple[str, str, str], Semester] = {}
    for (dept_code, ay_name), ay in ay_map.items():
        is_active_ay = (ay.status == "ACTIVE")
        s_configs = [
            (
                "ODD",
                f"Odd Semester {ay_name}",
                ay.start_date.replace(month=7, day=1),
                ay.start_date.replace(month=12, day=15),
                "ACTIVE" if is_active_ay else "CLOSED",
            ),
            (
                "EVEN",
                f"Even Semester {ay_name}",
                ay.end_date.replace(month=1, day=5),
                ay.end_date.replace(month=5, day=20),
                "UPCOMING" if is_active_ay else "CLOSED",
            ),
        ]
        for sem_code, sname, s_start, s_end, sem_status in s_configs:
            sem_id = get_seed_uuid("sem", f"{dept_code}:{ay_name}:{sem_code}")
            sem = session.get(Semester, sem_id)
            if not sem:
                sem = Semester(
                    id=sem_id,
                    academic_year_id=ay.id,
                    name=sname,
                    code=sem_code,
                    start_date=s_start,
                    end_date=s_end,
                    status=sem_status,
                )
                session.add(sem)
                session.flush()
            sem_map[(dept_code, ay_name, sem_code)] = sem

    # --------------------------------------------------------------------------
    # 4. Categories (7) & Academic Year Configuration
    # --------------------------------------------------------------------------
    cat_definitions = [
        ("DEV_HACKATHON", "Hackathon & Ideathon", "Collegiate and national hackathons"),
        ("DEV_WORKSHOP", "Technical Workshop", "Hands-on workshops, bootcamps"),
        ("DEV_INTERNSHIP", "Industry Internship", "Corporate and industrial internships"),
        ("DEV_PROJECT", "Capstone Project", "Academic and R&D engineering projects"),
        ("DEV_RESEARCH", "Research Publication", "Conference and journal papers"),
        ("DEV_SPORTS", "Sports Achievement", "Inter-collegiate athletic achievements"),
        ("DEV_COMPETITION", "Academic Competition", "Coding contests and olympiads"),
    ]
    cat_map: Dict[str, Category] = {}
    for code, name, desc in cat_definitions:
        cid = get_seed_uuid("cat", code)
        cat = session.get(Category, cid)
        if not cat:
            cat = Category(
                id=cid,
                code=code,
                name=name,
                description=desc,
                is_active=True,
            )
            session.add(cat)
            session.flush()
        cat_map[code] = cat

    # Enable categories for all academic years
    cat_config_count = 0
    for ay in ay_map.values():
        for cat in cat_map.values():
            ayc_id = get_seed_uuid("ayc", f"{ay.id}:{cat.id}")
            ayc = session.get(AcademicYearCategory, ayc_id)
            if not ayc:
                ayc = AcademicYearCategory(
                    id=ayc_id,
                    academic_year_id=ay.id,
                    category_id=cat.id,
                    is_enabled=True,
                )
                session.add(ayc)
                session.flush()
            cat_config_count += 1

    # --------------------------------------------------------------------------
    # 5. Admin User (1)
    # --------------------------------------------------------------------------
    admin_uid = get_seed_uuid("user", "admin")
    admin_user = session.get(User, admin_uid)
    if not admin_user:
        admin_user = User(
            id=admin_uid,
            email="dev.admin@cddp.edu",
            password_hash=dev_password_hash,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        session.add(admin_user)
        session.flush()

    # --------------------------------------------------------------------------
    # 6. Faculty (4 members across CSE and ISE)
    # --------------------------------------------------------------------------
    fac_definitions = [
        ("fac-1", "dr.alan.turing@cddp.edu", "Alan", "Turing", "Professor & HOD", "EMP-CSE-001", "CSE", UserRole.HOD.value),
        ("fac-2", "dr.grace.hopper@cddp.edu", "Grace", "Hopper", "Associate Professor", "EMP-CSE-002", "CSE", UserRole.FACULTY.value),
        ("fac-3", "dr.claude.shannon@cddp.edu", "Claude", "Shannon", "Professor & HOD", "EMP-ISE-001", "ISE", UserRole.HOD.value),
        ("fac-4", "dr.tim.berners@cddp.edu", "Tim", "Berners", "Assistant Professor", "EMP-ISE-002", "ISE", UserRole.FACULTY.value),
    ]
    fac_map: Dict[str, Faculty] = {}
    for f_key, email, first, last, desig, emp_id, dept_code, role in fac_definitions:
        uid = get_seed_uuid("user", f_key)
        fid = get_seed_uuid("faculty", f_key)

        u = session.get(User, uid)
        if not u:
            u = User(
                id=uid,
                email=email,
                password_hash=dev_password_hash,
                role=role,
                is_active=True,
            )
            session.add(u)
            session.flush()

        fac = session.get(Faculty, fid)
        if not fac:
            fac = Faculty(
                id=fid,
                user_id=uid,
                department_id=dept_map[dept_code].id,
                employee_id=emp_id,
                first_name=first,
                last_name=last,
                designation=desig,
                is_active=True,
            )
            session.add(fac)
            session.flush()
        fac_map[f_key] = fac

    # --------------------------------------------------------------------------
    # 7. Students (8 students: 4 CSE, 4 ISE)
    # --------------------------------------------------------------------------
    student_definitions = [
        ("stu-1", "dev.alice.smith@cddp.edu", "Alice", "Smith", "1CD24CS001", "CSE", 2024, 2028),
        ("stu-2", "dev.bob.jones@cddp.edu", "Bob", "Jones", "1CD24CS002", "CSE", 2024, 2028),
        ("stu-3", "dev.charlie.brown@cddp.edu", "Charlie", "Brown", "1CD23CS010", "CSE", 2023, 2027),
        ("stu-4", "dev.diana.prince@cddp.edu", "Diana", "Prince", "1CD23CS011", "CSE", 2023, 2027),
        ("stu-5", "dev.evan.wright@cddp.edu", "Evan", "Wright", "1CD24IS001", "ISE", 2024, 2028),
        ("stu-6", "dev.fiona.gallagher@cddp.edu", "Fiona", "Gallagher", "1CD24IS002", "ISE", 2024, 2028),
        ("stu-7", "dev.george.clark@cddp.edu", "George", "Clark", "1CD23IS005", "ISE", 2023, 2027),
        ("stu-8", "dev.hannah.abbott@cddp.edu", "Hannah", "Abbott", "1CD23IS006", "ISE", 2023, 2027),
    ]
    student_map: Dict[str, Student] = {}
    for s_key, email, first, last, roll, dept_code, adm, grad in student_definitions:
        uid = get_seed_uuid("user", s_key)
        sid = get_seed_uuid("student", s_key)

        u = session.get(User, uid)
        if not u:
            u = User(
                id=uid,
                email=email,
                password_hash=dev_password_hash,
                role=UserRole.STUDENT.value,
                is_active=True,
            )
            session.add(u)
            session.flush()

        stu = session.get(Student, sid)
        if not stu:
            stu = Student(
                id=sid,
                user_id=uid,
                department_id=dept_map[dept_code].id,
                roll_number=roll,
                first_name=first,
                last_name=last,
                admission_year=adm,
                graduation_year=grad,
                is_active=True,
            )
            session.add(stu)
            session.flush()
        student_map[s_key] = stu

    # --------------------------------------------------------------------------
    # 8. Submissions (20 total: 4 DRAFT, 4 PENDING_REVIEW, 6 APPROVED, 6 REJECTED)
    # --------------------------------------------------------------------------
    now_utc = datetime(2026, 10, 5, 14, 0, tzinfo=timezone.utc)
    t_submitted = datetime(2026, 10, 1, 10, 0, tzinfo=timezone.utc)
    t_reviewed = datetime(2026, 10, 4, 16, 30, tzinfo=timezone.utc)

    # 20 distinct submissions carefully distributed:
    # sub-1 to sub-4: DRAFT (4)
    # sub-5 to sub-8: PENDING_REVIEW (4)
    # sub-9 to sub-14: APPROVED (6)
    # sub-15 to sub-20: REJECTED (6)
    submission_specs = [
        # DRAFT (4)
        ("sub-1", "stu-1", "CSE", "2026-27", "ODD", "DEV_HACKATHON", "Smart India Hackathon Draft", "Draft entry", SubmissionStatus.DRAFT, None, None, None, None),
        ("sub-2", "stu-3", "CSE", "2026-27", "ODD", "DEV_PROJECT", "Edge AI Vision Project", "Draft project report", SubmissionStatus.DRAFT, None, None, None, None),
        ("sub-3", "stu-5", "ISE", "2026-27", "ODD", "DEV_WORKSHOP", "Cloud Computing Bootcamp", "Draft certificate", SubmissionStatus.DRAFT, None, None, None, None),
        ("sub-4", "stu-7", "ISE", "2026-27", "ODD", "DEV_SPORTS", "State Level Badminton Meet", "Sports participation draft", SubmissionStatus.DRAFT, None, None, None, None),

        # PENDING_REVIEW (4)
        ("sub-5", "stu-2", "CSE", "2026-27", "ODD", "DEV_INTERNSHIP", "Summer Software Internship", "Full-stack internship", SubmissionStatus.PENDING_REVIEW, t_submitted, None, None, None),
        ("sub-6", "stu-4", "CSE", "2026-27", "ODD", "DEV_COMPETITION", "ACM ICPC Regionals Qualification", "Coding contest", SubmissionStatus.PENDING_REVIEW, t_submitted, None, None, None),
        ("sub-7", "stu-6", "ISE", "2026-27", "ODD", "DEV_HACKATHON", "Open Source Hackathon Win", "First place in hackathon", SubmissionStatus.PENDING_REVIEW, t_submitted, None, None, None),
        ("sub-8", "stu-8", "ISE", "2026-27", "ODD", "DEV_PROJECT", "Blockchain Verification Portal", "R&D claim", SubmissionStatus.PENDING_REVIEW, t_submitted, None, None, None),

        # APPROVED (6)
        ("sub-9", "stu-1", "CSE", "2025-26", "ODD", "DEV_RESEARCH", "Federated Learning IEEE Publication", "Accepted paper in IEEE", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),
        ("sub-10", "stu-2", "CSE", "2025-26", "EVEN", "DEV_INTERNSHIP", "Research Internship at IISc", "Completed 6 month internship", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),
        ("sub-11", "stu-3", "CSE", "2026-27", "ODD", "DEV_HACKATHON", "National FinTech Ideathon 1st Prize", "Winner trophy & certificate", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),
        ("sub-12", "stu-5", "ISE", "2025-26", "ODD", "DEV_WORKSHOP", "Kubernetes Administration Certification", "Certified CKA credential", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),
        ("sub-13", "stu-6", "ISE", "2025-26", "EVEN", "DEV_PROJECT", "Decentralized File Storage App", "Open source release", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),
        ("sub-14", "stu-7", "ISE", "2026-27", "ODD", "DEV_COMPETITION", "Inter-College Robotics Challenge Gold", "Robotics prize", SubmissionStatus.APPROVED, t_submitted, t_reviewed, None, None),

        # REJECTED (6 with valid rejection reasons)
        ("sub-15", "stu-4", "CSE", "2025-26", "ODD", "DEV_SPORTS", "City Marathon Participation", "Marathon timing bib", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Certificate does not contain official university seal or authorized signature."),
        ("sub-16", "stu-1", "CSE", "2026-27", "ODD", "DEV_WORKSHOP", "Introductory Python Webinar", "1 hour webinar proof", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Webinar duration less than required 16 hours for academic accreditation."),
        ("sub-17", "stu-2", "CSE", "2026-27", "ODD", "DEV_RESEARCH", "Draft Preprint Arxiv Upload", "Preprint link", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Preprints without formal peer-review acceptance cannot be claimed under research publication."),
        ("sub-18", "stu-8", "ISE", "2025-26", "ODD", "DEV_INTERNSHIP", "Freelance Web Project", "Freelance invoice", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Freelance engagements do not satisfy certified corporate internship criteria."),
        ("sub-19", "stu-5", "ISE", "2026-27", "ODD", "DEV_COMPETITION", "Online Trivia Participation", "Game screenshot", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Informal quiz participation is ineligible for departmental co-curricular credit."),
        ("sub-20", "stu-6", "ISE", "2026-27", "ODD", "DEV_HACKATHON", "Internal Hackathon Incomplete Submission", "Partial code commit", SubmissionStatus.REJECTED, t_submitted, None, t_reviewed, "Did not submit final working demo or completion certificate."),
    ]

    sub_map: Dict[str, Submission] = {}
    status_counts = {"DRAFT": 0, "PENDING_REVIEW": 0, "APPROVED": 0, "REJECTED": 0}

    for sub_key, s_key, d_code, ay_name, sem_code, cat_code, title, desc, status_enum, sub_at, app_at, rej_at, reason in submission_specs:
        sub_id = get_seed_uuid("submission", sub_key)
        sub = session.get(Submission, sub_id)
        if not sub:
            sub = Submission(
                id=sub_id,
                student_id=student_map[s_key].id,
                academic_year_id=ay_map[(d_code, ay_name)].id,
                semester_id=sem_map[(d_code, ay_name, sem_code)].id,
                category_id=cat_map[cat_code].id,
                title=title,
                description=desc,
                status=status_enum.value,
                submitted_at=sub_at,
                approved_at=app_at,
                rejected_at=rej_at,
                rejection_reason=reason,
            )
            session.add(sub)
            session.flush()
        sub_map[sub_key] = sub
        status_counts[sub.status] += 1

    # --------------------------------------------------------------------------
    # 9. Submission Documents (10 documents across 8 distinct submissions)
    # --------------------------------------------------------------------------
    # Submissions with documents: sub-1, sub-2, sub-5, sub-7, sub-9, sub-11, sub-13, sub-15
    doc_specs = [
        ("doc-1", "sub-1", "smart_india_hackathon_abstract.pdf", "application/pdf", 145200, "abstract-content-hash-1"),
        ("doc-2", "sub-1", "team_registration_receipt.png", "image/png", 88400, "receipt-content-hash-2"),
        ("doc-3", "sub-2", "edge_ai_system_architecture.pdf", "application/pdf", 256800, "arch-content-hash-3"),
        ("doc-4", "sub-2", "demo_benchmark_metrics.png", "image/png", 92100, "metrics-content-hash-4"),
        ("doc-5", "sub-5", "summer_internship_offer_letter.pdf", "application/pdf", 204800, "offer-content-hash-5"),
        ("doc-6", "sub-7", "hackathon_first_prize_certificate.pdf", "application/pdf", 312400, "prize-content-hash-6"),
        ("doc-7", "sub-9", "ieee_camera_ready_paper.pdf", "application/pdf", 524288, "paper-content-hash-7"),
        ("doc-8", "sub-11", "fintech_ideathon_award_certificate.pdf", "application/pdf", 188000, "award-content-hash-8"),
        ("doc-9", "sub-13", "open_source_release_documentation.pdf", "application/pdf", 276000, "release-content-hash-9"),
        ("doc-10", "sub-15", "city_marathon_unverified_bib.jpeg", "image/jpeg", 76400, "marathon-content-hash-10"),
    ]

    doc_count = 0
    for doc_key, sub_key, filename, mime, size, seed_salt in doc_specs:
        did = get_seed_uuid("doc", doc_key)
        doc = session.get(SubmissionDocument, did)
        if not doc:
            sub = sub_map[sub_key]
            # Uploader is student's user account
            stu = session.get(Student, sub.student_id)
            doc = SubmissionDocument(
                id=did,
                submission_id=sub.id,
                original_filename=filename,
                object_key=f"dev-seed/{sub.id}/{did}-{filename}",
                mime_type=mime,
                file_size=size,
                sha256_hash=_generate_sha256(seed_salt),
                uploaded_by=stu.user_id,
            )
            session.add(doc)
            session.flush()
        doc_count += 1

    session.commit()
    logger.info("Seed data creation committed successfully.")

    return SeedSummary(
        departments=len(dept_map),
        academic_years=len(ay_map),
        semesters=len(sem_map),
        categories=len(cat_map),
        category_configs=cat_config_count,
        users=len(student_definitions) + len(fac_definitions) + 1,
        faculty=len(fac_map),
        students=len(student_map),
        submissions=len(sub_map),
        submissions_by_status=status_counts,
        documents=doc_count,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CDDP Development Seed Data CLI")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Remove previously seeded development records before seeding",
    )
    args = parser.parse_args()

    check_development_environment()

    session = SessionLocal()
    try:
        summary = seed_development_data(session, reset=args.reset)
        print("\n" + "=" * 55)
        print("CDDP DEVELOPMENT SEED DATA SUMMARY")
        print("=" * 55)
        print(f"Departments seeded:       {summary.departments}")
        print(f"Academic Years seeded:    {summary.academic_years}")
        print(f"Semesters seeded:         {summary.semesters}")
        print(f"Categories seeded:        {summary.categories}")
        print(f"Category AY Configs:      {summary.category_configs}")
        print(f"Users seeded:             {summary.users}")
        print(f"Faculty profiles seeded:  {summary.faculty}")
        print(f"Student profiles seeded:  {summary.students}")
        print(f"Submissions seeded:       {summary.submissions}")
        for status, count in summary.submissions_by_status.items():
            print(f"  - {status:<15}: {count}")
        print(f"Attached Documents:       {summary.documents}")
        print("=" * 55 + "\n")
    finally:
        session.close()


if __name__ == "__main__":
    main()
