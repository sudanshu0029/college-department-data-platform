import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import get_current_user, require_roles
from app.models.academic_year import AcademicYear
from app.models.academic_year_category import AcademicYearCategory
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.category import Category
from app.models.semester import Semester
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.user import User, UserRole
from app.schemas.submission import (
    SubmissionCreate,
    SubmissionRejectRequest,
    SubmissionResponse,
    SubmissionUpdate,
)

router = APIRouter(prefix="/submissions", tags=["Submissions"])



def validate_submission_references(
    db: Session,
    student: Student,
    academic_year_id: uuid.UUID,
    semester_id: uuid.UUID,
    category_id: uuid.UUID,
) -> None:
    """
    Validates that:
    1. Academic year exists.
    2. Academic year is not ARCHIVED (HTTP 423 Locked).
    3. Academic year belongs to the student's department (HTTP 422).
    4. Semester exists.
    5. Semester belongs to the selected academic year (HTTP 422).
    6. Category exists.
    7. Category is enabled for that academic year (HTTP 422).
    """
    # 1. Academic Year exists
    ay = db.execute(
        select(AcademicYear).where(AcademicYear.id == academic_year_id)
    ).scalar_one_or_none()
    if ay is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found.",
        )

    # 2. Academic Year not archived
    if ay.status == "ARCHIVED":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Academic year is ARCHIVED and immutable. Cannot create or edit submissions.",
        )

    # 3. Academic Year belongs to student's department
    if ay.department_id != student.department_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Academic year does not belong to your department.",
        )

    # 4. Semester exists
    sem = db.execute(
        select(Semester).where(Semester.id == semester_id)
    ).scalar_one_or_none()
    if sem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Semester not found.",
        )

    # 5. Semester belongs to the selected academic year
    if sem.academic_year_id != academic_year_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Semester does not belong to the selected academic year.",
        )

    # 6. Category exists
    cat = db.execute(
        select(Category).where(Category.id == category_id)
    ).scalar_one_or_none()
    if cat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )

    # 7. Category is enabled for this academic year
    ay_cat = db.execute(
        select(AcademicYearCategory).where(
            AcademicYearCategory.academic_year_id == academic_year_id,
            AcademicYearCategory.category_id == category_id,
        )
    ).scalar_one_or_none()
    if ay_cat is None or not ay_cat.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Category is not enabled for the selected academic year.",
        )


@router.post(
    "",
    response_model=SubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new student submission",
)
def create_submission(
    payload: SubmissionCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Creates an academic/activity submission in DRAFT status.
    - Role: STUDENT only.
    - Ownership is derived strictly from the authenticated student profile.
    """
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile not found. Please establish your profile first.",
        )

    validate_submission_references(
        db=db,
        student=student,
        academic_year_id=payload.academic_year_id,
        semester_id=payload.semester_id,
        category_id=payload.category_id,
    )

    new_submission = Submission(
        student_id=student.id,
        academic_year_id=payload.academic_year_id,
        semester_id=payload.semester_id,
        category_id=payload.category_id,
        title=payload.title,
        description=payload.description,
        status=SubmissionStatus.DRAFT.value,
    )
    db.add(new_submission)
    db.flush()

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SUBMISSION_CREATED,
        resource_type=AuditResourceType.SUBMISSION,
        resource_id=new_submission.id,
        result=AuditResult.SUCCESS,
        after_data={
            "id": str(new_submission.id),
            "title": new_submission.title,
            "status": new_submission.status,
            "academic_year_id": str(new_submission.academic_year_id),
            "semester_id": str(new_submission.semester_id),
            "category_id": str(new_submission.category_id),
        },
        context={
            "department_id": str(student.department_id),
            "student_id": str(student.id),
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(new_submission)
    except Exception:
        db.rollback()
        raise

    return new_submission


@router.get(
    "/me",
    response_model=List[SubmissionResponse],
    summary="List own submissions for authenticated student",
)
def list_my_submissions(
    academic_year_id: Optional[uuid.UUID] = Query(None),
    semester_id: Optional[uuid.UUID] = Query(None),
    category_id: Optional[uuid.UUID] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Returns only submissions owned by the authenticated student.
    Supports optional filters by academic_year_id, semester_id, category_id, and status.
    """
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        return []

    stmt = select(Submission).where(Submission.student_id == student.id)
    if academic_year_id is not None:
        stmt = stmt.where(Submission.academic_year_id == academic_year_id)
    if semester_id is not None:
        stmt = stmt.where(Submission.semester_id == semester_id)
    if category_id is not None:
        stmt = stmt.where(Submission.category_id == category_id)
    if status is not None:
        stmt = stmt.where(Submission.status == status)

    stmt = stmt.order_by(Submission.created_at.desc())
    return db.execute(stmt).scalars().all()


@router.get(
    "/review",
    response_model=List[SubmissionResponse],
    summary="List department submissions available for review",
)
def list_submissions_for_review(
    academic_year_id: Optional[uuid.UUID] = Query(None),
    semester_id: Optional[uuid.UUID] = Query(None),
    category_id: Optional[uuid.UUID] = Query(None),
    student_id: Optional[uuid.UUID] = Query(None),
    status: Optional[str] = Query(
        default=None,
        description="Filter status (defaults to PENDING_REVIEW if omitted).",
    ),
    current_user: User = Depends(require_roles(UserRole.FACULTY, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Returns submissions belonging to the reviewer's department.
    - Roles: FACULTY and HOD only.
    - Default behavior returns PENDING_REVIEW submissions.
    """
    reviewer_dept = get_user_department_id(current_user, db)
    if not reviewer_dept:
        return []

    stmt = (
        select(Submission)
        .join(Student, Submission.student_id == Student.id)
        .where(Student.department_id == reviewer_dept)
    )

    if status is not None:
        stmt = stmt.where(Submission.status == status)
    else:
        stmt = stmt.where(Submission.status == SubmissionStatus.PENDING_REVIEW.value)

    if academic_year_id is not None:
        stmt = stmt.where(Submission.academic_year_id == academic_year_id)
    if semester_id is not None:
        stmt = stmt.where(Submission.semester_id == semester_id)
    if category_id is not None:
        stmt = stmt.where(Submission.category_id == category_id)
    if student_id is not None:
        stmt = stmt.where(Submission.student_id == student_id)

    stmt = stmt.order_by(
        Submission.submitted_at.desc().nullslast(),
        Submission.created_at.desc(),
    )
    return db.execute(stmt).scalars().all()


@router.get(
    "/{submission_id}",
    response_model=SubmissionResponse,
    summary="Get single submission by ID",
)
def get_submission_by_id(
    submission_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves a single submission with strict role and department isolation:
    - STUDENT: only self submissions (404 otherwise).
    - FACULTY / HOD: only submissions within own department (404 otherwise).
    - ADMIN: global access.
    """
    submission = db.execute(
        select(Submission).where(Submission.id == submission_id)
    ).scalar_one_or_none()
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if current_user.role == UserRole.ADMIN.value:
        return submission

    if current_user.role == UserRole.STUDENT.value:
        student = db.execute(
            select(Student).where(Student.user_id == current_user.id)
        ).scalar_one_or_none()
        if student is None or submission.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Submission not found.",
            )
        return submission

    # FACULTY and HOD
    user_dept = get_user_department_id(current_user, db)
    if not user_dept or submission.student.department_id != user_dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    return submission


@router.patch(
    "/{submission_id}",
    response_model=SubmissionResponse,
    summary="Update an editable student submission",
)
def update_submission(
    submission_id: uuid.UUID,
    payload: SubmissionUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Updates mutable submission metadata.
    - Role: STUDENT only (self ownership).
    - Allowed states: DRAFT and REJECTED.
    - PENDING_REVIEW returns 409 Conflict.
    - APPROVED returns 423 Locked.
    """
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    submission = db.execute(
        select(Submission).where(Submission.id == submission_id)
    ).scalar_one_or_none()
    if submission is None or submission.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status == SubmissionStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Approved submissions are immutable.",
        )

    if submission.status == SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submissions currently pending review cannot be modified.",
        )

    before_data = {
        "title": submission.title,
        "description": submission.description,
        "academic_year_id": str(submission.academic_year_id),
        "semester_id": str(submission.semester_id),
        "category_id": str(submission.category_id),
        "status": submission.status,
    }

    # Re-run relational validation if references are updated
    if (
        payload.academic_year_id is not None
        or payload.semester_id is not None
        or payload.category_id is not None
    ):
        new_ay_id = payload.academic_year_id or submission.academic_year_id
        new_sem_id = payload.semester_id or submission.semester_id
        new_cat_id = payload.category_id or submission.category_id

        validate_submission_references(
            db=db,
            student=student,
            academic_year_id=new_ay_id,
            semester_id=new_sem_id,
            category_id=new_cat_id,
        )

        submission.academic_year_id = new_ay_id
        submission.semester_id = new_sem_id
        submission.category_id = new_cat_id

    if payload.title is not None:
        submission.title = payload.title
    if payload.description is not None:
        submission.description = payload.description

    after_data = {
        "title": submission.title,
        "description": submission.description,
        "academic_year_id": str(submission.academic_year_id),
        "semester_id": str(submission.semester_id),
        "category_id": str(submission.category_id),
        "status": submission.status,
    }

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SUBMISSION_UPDATED,
        resource_type=AuditResourceType.SUBMISSION,
        resource_id=submission.id,
        result=AuditResult.SUCCESS,
        before_data=before_data,
        after_data=after_data,
        context={
            "department_id": str(student.department_id),
            "student_id": str(student.id),
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(submission)
    except Exception:
        db.rollback()
        raise

    return submission


@router.post(
    "/{submission_id}/submit",
    response_model=SubmissionResponse,
    summary="Submit draft or resubmit rejected submission for review",
)
def submit_submission_for_review(
    submission_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
):
    """
    Transitions submission status to PENDING_REVIEW.
    - Role: STUDENT only (self ownership).
    - Allowed from DRAFT and REJECTED.
    - Clears old rejection reason and sets submitted_at timestamp.
    """
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    submission = db.execute(
        select(Submission).where(Submission.id == submission_id)
    ).scalar_one_or_none()
    if submission is None or submission.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status == SubmissionStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved submissions cannot be resubmitted.",
        )

    if submission.status == SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submission is already pending review.",
        )

    before_status = submission.status
    submission.status = SubmissionStatus.PENDING_REVIEW.value
    submission.submitted_at = datetime.now(timezone.utc)
    submission.rejection_reason = None
    submission.rejected_at = None

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SUBMISSION_SUBMITTED,
        resource_type=AuditResourceType.SUBMISSION,
        resource_id=submission.id,
        result=AuditResult.SUCCESS,
        before_data={"status": before_status},
        after_data={"status": SubmissionStatus.PENDING_REVIEW.value},
        context={
            "department_id": str(student.department_id),
            "student_id": str(student.id),
            "submission_status_transition": f"{before_status} -> PENDING_REVIEW",
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(submission)
    except Exception:
        db.rollback()
        raise

    return submission


@router.post(
    "/{submission_id}/approve",
    response_model=SubmissionResponse,
    summary="Approve a pending student submission",
)
def approve_submission(
    submission_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.FACULTY, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Approves a PENDING_REVIEW submission.
    - Roles: FACULTY and HOD only (ADMIN and STUDENT forbidden).
    - Reviewer must belong to the submission's department.
    - Uses row-level locking to protect against concurrent review anomalies.
    - Approved submissions become permanently immutable.
    """
    reviewer_dept = get_user_department_id(current_user, db)
    if not reviewer_dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    # Concurrency safe row-level lock
    submission = db.execute(
        select(Submission).where(Submission.id == submission_id).with_for_update()
    ).scalar_one_or_none()
    if submission is None or submission.student.department_id != reviewer_dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status != SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve submission with status '{submission.status}'. Only PENDING_REVIEW submissions can be approved.",
        )

    before_status = submission.status
    submission.status = SubmissionStatus.APPROVED.value
    submission.approved_at = datetime.now(timezone.utc)
    submission.rejection_reason = None

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SUBMISSION_APPROVED,
        resource_type=AuditResourceType.SUBMISSION,
        resource_id=submission.id,
        result=AuditResult.SUCCESS,
        before_data={"status": before_status},
        after_data={"status": SubmissionStatus.APPROVED.value},
        context={
            "department_id": str(reviewer_dept),
            "student_id": str(submission.student_id),
            "submission_status_transition": f"{before_status} -> APPROVED",
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(submission)
    except Exception:
        db.rollback()
        raise

    return submission


@router.post(
    "/{submission_id}/reject",
    response_model=SubmissionResponse,
    summary="Reject a pending student submission with feedback",
)
def reject_submission(
    submission_id: uuid.UUID,
    payload: SubmissionRejectRequest,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.FACULTY, UserRole.HOD)),
    db: Session = Depends(get_db),
):
    """
    Rejects a PENDING_REVIEW submission with reviewer rationale.
    - Roles: FACULTY and HOD only (ADMIN and STUDENT forbidden).
    - Reviewer must belong to the submission's department.
    - Requires meaningful rejection reason (min 10 characters).
    """
    reviewer_dept = get_user_department_id(current_user, db)
    if not reviewer_dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    # Concurrency safe row-level lock
    submission = db.execute(
        select(Submission).where(Submission.id == submission_id).with_for_update()
    ).scalar_one_or_none()
    if submission is None or submission.student.department_id != reviewer_dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status != SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject submission with status '{submission.status}'. Only PENDING_REVIEW submissions can be rejected.",
        )

    before_status = submission.status
    submission.status = SubmissionStatus.REJECTED.value
    submission.rejection_reason = payload.reason
    submission.rejected_at = datetime.now(timezone.utc)

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.SUBMISSION_REJECTED,
        resource_type=AuditResourceType.SUBMISSION,
        resource_id=submission.id,
        result=AuditResult.SUCCESS,
        reason=payload.reason,
        before_data={"status": before_status},
        after_data={"status": SubmissionStatus.REJECTED.value},
        context={
            "department_id": str(reviewer_dept),
            "student_id": str(submission.student_id),
            "submission_status_transition": f"{before_status} -> REJECTED",
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(submission)
    except Exception:
        db.rollback()
        raise

    return submission

