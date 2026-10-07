from typing import Dict, Optional
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.department import Department
from app.models.user import User, UserRole


@pytest.fixture(scope="session")
def client():
    """
    TestClient instance configured for API endpoint testing.
    """
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="function")
def db_session():
    """
    Database session fixture providing transaction isolation and automatic test cleanup.
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        # Clean up any test users, academic years, semesters, and departments created during test runs
        session.rollback()
        session.execute(
            text(
                """
                SET LOCAL cddp.allow_audit_cleanup = 'on';
                DELETE FROM cddp_core.audit_logs;
                DELETE FROM cddp_core.submission_documents;
                DELETE FROM cddp_core.submissions;
                DELETE FROM cddp_core.academic_year_categories;
                """
            )
        )
        session.execute(
            text(
                """
                DELETE FROM cddp_core.semesters 
                WHERE academic_year_id IN (
                    SELECT id FROM cddp_core.academic_years 
                    WHERE department_id IN (
                        SELECT id FROM cddp_core.departments 
                        WHERE code LIKE 'TEST_%' OR code LIKE 'DEPT_%' OR code LIKE 'CSE_%' OR code LIKE 'ECE_%'
                    )
                );
                """
            )
        )
        session.execute(
            text(
                """
                DELETE FROM cddp_core.academic_years 
                WHERE department_id IN (
                    SELECT id FROM cddp_core.departments 
                    WHERE code LIKE 'TEST_%' OR code LIKE 'DEPT_%' OR code LIKE 'CSE_%' OR code LIKE 'ECE_%'
                );
                """
            )
        )
        session.execute(
            text(
                "DELETE FROM cddp_core.categories WHERE code LIKE 'TEST_%' OR code LIKE 'CAT_%' OR name LIKE 'Test%' OR code LIKE 'SPORTS%' OR code LIKE 'HACK%';"
            )
        )
        session.execute(
            text(
                "DELETE FROM cddp_core.users WHERE email LIKE '%@test.cddp.internal' OR email LIKE 'test_%@example.com';"
            )
        )
        session.execute(
            text(
                "DELETE FROM cddp_core.departments WHERE code LIKE 'TEST_%' OR code LIKE 'DEPT_%' OR code LIKE 'CSE_%' OR code LIKE 'ECE_%';"
            )
        )
        session.commit()
        session.close()


@pytest.fixture
def create_user(db_session):
    """
    Factory fixture creating test users with specific roles and statuses.
    """

    def _create_user(
        email: str,
        password: str = "TestPassword123!",
        role: str = UserRole.STUDENT.value,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _create_user


@pytest.fixture
def create_department(db_session):
    """
    Factory fixture creating test academic departments.
    """

    def _create_department(
        name: str = "Test Computer Science",
        code: str = "TEST_CSE",
        is_active: bool = True,
    ) -> Department:
        dept = Department(
            name=name,
            code=code,
            is_active=is_active,
        )
        db_session.add(dept)
        db_session.commit()
        db_session.refresh(dept)
        return dept

    return _create_department


@pytest.fixture
def auth_headers():
    """
    Generates Bearer authorization headers for a given User entity.
    """

    def _headers(user: User) -> Dict[str, str]:
        token = create_access_token(
            subject=str(user.id),
            role=user.role,
            email=user.email,
        )
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def create_academic_year(db_session):
    """
    Factory fixture creating test academic years.
    """
    from datetime import date
    from app.models.academic_year import AcademicYear

    def _create_academic_year(
        department_id,
        name: str = "2027-28",
        start_date: date = date(2027, 6, 1),
        end_date: date = date(2028, 5, 31),
        status: str = "DRAFT",
    ) -> AcademicYear:
        year = AcademicYear(
            department_id=department_id,
            name=name,
            start_date=start_date,
            end_date=end_date,
            status=status,
        )
        db_session.add(year)
        db_session.commit()
        db_session.refresh(year)
        return year

    return _create_academic_year


@pytest.fixture
def create_semester(db_session):
    """
    Factory fixture creating test semesters.
    """
    from datetime import date
    from app.models.semester import Semester

    def _create_semester(
        academic_year_id,
        name: str = "Odd Semester",
        code: str = "ODD",
        start_date: date = date(2027, 6, 1),
        end_date: date = date(2027, 11, 30),
        status: str = "UPCOMING",
    ) -> Semester:
        sem = Semester(
            academic_year_id=academic_year_id,
            name=name,
            code=code,
            start_date=start_date,
            end_date=end_date,
            status=status,
        )
        db_session.add(sem)
        db_session.commit()
        db_session.refresh(sem)
        return sem

    return _create_semester


@pytest.fixture
def create_faculty_profile(db_session):
    """
    Factory fixture creating test faculty/hod profile.
    """
    from app.models.faculty import Faculty

    def _create_faculty_profile(
        user,
        department,
        employee_id: str = "TEST_EMP_001",
        first_name: str = "Test",
        last_name: str = "Faculty",
        designation: str = "Professor",
    ) -> Faculty:
        fac = Faculty(
            user_id=user.id,
            department_id=department.id,
            employee_id=employee_id,
            first_name=first_name,
            last_name=last_name,
            designation=designation,
            is_active=True,
        )
        db_session.add(fac)
        db_session.commit()
        db_session.refresh(fac)
        return fac

    return _create_faculty_profile


@pytest.fixture
def create_student_profile(db_session):
    """
    Factory fixture creating test student profile.
    """
    from app.models.student import Student

    def _create_student_profile(
        user,
        department,
        roll_number: str = "TEST_ROLL_001",
        first_name: str = "Test",
        last_name: str = "Student",
        admission_year: int = 2027,
    ) -> Student:
        stu = Student(
            user_id=user.id,
            department_id=department.id,
            roll_number=roll_number,
            first_name=first_name,
            last_name=last_name,
            admission_year=admission_year,
            is_active=True,
        )
        db_session.add(stu)
        db_session.commit()
        db_session.refresh(stu)
        return stu

    return _create_student_profile


@pytest.fixture
def create_category(db_session):
    """
    Factory fixture creating test categories.
    """
    from app.models.category import Category

    def _create_category(
        name: str = "Test Certificate",
        code: str = "TEST_CERTIFICATE",
        description: str = "Test category description",
        is_active: bool = True,
    ) -> Category:
        cat = Category(
            name=name,
            code=code,
            description=description,
            is_active=is_active,
        )
        db_session.add(cat)
        db_session.commit()
        db_session.refresh(cat)
        return cat

    return _create_category


@pytest.fixture
def enable_category_for_academic_year(db_session):
    """
    Factory fixture enabling a category for an academic year.
    """
    from app.models.academic_year_category import AcademicYearCategory

    def _enable(academic_year_id, category_id, is_enabled: bool = True):
        ayc = AcademicYearCategory(
            academic_year_id=academic_year_id,
            category_id=category_id,
            is_enabled=is_enabled,
        )
        db_session.add(ayc)
        db_session.commit()
        db_session.refresh(ayc)
        return ayc

    return _enable


@pytest.fixture
def create_submission(db_session):
    """
    Factory fixture creating test submissions.
    """
    from app.models.submission import Submission

    def _create_submission(
        student_id,
        academic_year_id,
        semester_id,
        category_id,
        title: str = "Test Student Submission",
        description: str = "Test submission description",
        status: str = "DRAFT",
        rejection_reason: Optional[str] = None,
        submitted_at=None,
        approved_at=None,
        rejected_at=None,
    ) -> Submission:
        sub = Submission(
            student_id=student_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            category_id=category_id,
            title=title,
            description=description,
            status=status,
            rejection_reason=rejection_reason,
            submitted_at=submitted_at,
            approved_at=approved_at,
            rejected_at=rejected_at,
        )
        db_session.add(sub)
        db_session.commit()
        db_session.refresh(sub)
        return sub

    return _create_submission


@pytest.fixture(autouse=True)
def mock_s3_storage():
    """
    Fixture providing an isolated moto S3 storage backend for testing.
    Ensures bucket exists and wires StorageService into FastAPI dependencies.
    """
    import boto3
    from moto import mock_aws
    from app.core.config import settings
    from app.core.storage import StorageService, get_storage_service

    with mock_aws():
        client = boto3.client("s3", region_name=settings.S3_REGION)
        client.create_bucket(Bucket=settings.S3_BUCKET)
        svc = StorageService(s3_client=client, bucket_name=settings.S3_BUCKET)
        app.dependency_overrides[get_storage_service] = lambda: svc
        try:
            yield svc
        finally:
            app.dependency_overrides.pop(get_storage_service, None)


@pytest.fixture
def create_submission_document(db_session, mock_s3_storage):
    """
    Factory fixture creating test submission documents in DB and mock S3.
    """
    import uuid
    from app.models.submission_document import SubmissionDocument

    def _create_doc(
        submission,
        user,
        original_filename: str = "certificate.pdf",
        mime_type: str = "application/pdf",
        content: bytes = b"%PDF-1.4 test certificate content",
    ) -> SubmissionDocument:
        import hashlib

        doc_id = uuid.uuid4()
        object_key = f"submissions/{submission.id}/documents/{doc_id}"
        sha256_hash = hashlib.sha256(content).hexdigest()

        # Upload to mock S3
        mock_s3_storage.upload_file(
            file_bytes=content,
            object_key=object_key,
            content_type=mime_type,
        )

        doc = SubmissionDocument(
            id=doc_id,
            submission_id=submission.id,
            original_filename=original_filename,
            object_key=object_key,
            mime_type=mime_type,
            file_size=len(content),
            sha256_hash=sha256_hash,
            uploaded_by=user.id,
        )
        db_session.add(doc)
        db_session.commit()
        db_session.refresh(doc)
        return doc

    return _create_doc


