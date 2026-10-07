import hashlib
import logging
import os
import re
import uuid
from typing import List, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import create_audit_log
from app.core.database import get_db
from app.core.department_access import get_user_department_id
from app.core.dependencies import get_current_user, require_roles
from app.core.storage import StorageService, get_storage_service
from app.models.audit_log import AuditAction, AuditResourceType, AuditResult
from app.models.student import Student
from app.models.submission import Submission, SubmissionStatus
from app.models.submission_document import SubmissionDocument
from app.models.user import User, UserRole
from app.schemas.submission_document import (
    SubmissionDocumentDownloadResponse,
    SubmissionDocumentResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Submission Documents"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB in bytes
CHUNK_SIZE = 64 * 1024  # 64 KB read buffer

# Magic byte signatures
MAGIC_BYTES = {
    "application/pdf": [b"%PDF-"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/jpeg": [b"\xff\xd8\xff"],
}

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
}

MIME_TYPE_ALIASES = {
    "image/jpg": "image/jpeg",
}


def sanitize_filename(filename: Optional[str]) -> str:
    """
    Sanitizes user-provided filename preventing path traversal, null-byte injection,
    and filesystem abuse. Extracts basename and strips dangerous characters.
    """
    if not filename:
        return "unnamed_document"

    # Normalize backslashes and strip directory components
    base = os.path.basename(filename.replace("\\", "/"))
    # Remove directory traversal dots
    base = re.sub(r"\.\.+", "", base)
    # Remove non-whitelisted characters
    clean = re.sub(r"[^\w\s\.-]", "_", base).strip()
    if not clean or clean.startswith("."):
        clean = f"document_{clean.lstrip('.')}"
    return clean[:255]


def validate_file_content(file_bytes: bytes, declared_mime: str) -> str:
    """
    Validates file length, declared MIME type, and magic bytes signature.
    Returns normalized MIME type.
    """
    if len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size exceeds the 10 MB limit.",
        )

    normalized_mime = MIME_TYPE_ALIASES.get(declared_mime.lower(), declared_mime.lower())
    if normalized_mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{declared_mime}'. Allowed types: application/pdf, image/png, image/jpeg.",
        )

    # Magic byte verification
    expected_signatures = MAGIC_BYTES.get(normalized_mime, [])
    has_valid_signature = any(file_bytes.startswith(sig) for sig in expected_signatures)

    if not has_valid_signature:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content signature (magic bytes) does not match declared MIME type.",
        )

    return normalized_mime


@router.post(
    "/submissions/{submission_id}/documents",
    response_model=SubmissionDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a secure document attachment for a submission",
)
def upload_submission_document(
    submission_id: uuid.UUID,
    file: UploadFile = File(...),
    request: Optional[Request] = None,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
):
    """
    Securely uploads a document attachment (PDF, PNG, JPEG) to private MinIO/S3 storage.
    - Role: STUDENT only.
    - Submission must belong to the authenticated student (404 on cross-student).
    - Status must be DRAFT or REJECTED (423 Locked on PENDING_REVIEW or APPROVED).
    - Strict size limit (10 MB), MIME whitelist, and magic byte validation.
    - SHA-256 deduplication for the same submission.
    - Atomic compensating cleanup if database persistence fails.
    """
    # 1. Resolve student profile
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile not found. Please establish your profile first.",
        )

    # 2. Retrieve submission & verify ownership (404 on cross-student access)
    submission = db.execute(
        select(Submission).where(Submission.id == submission_id)
    ).scalar_one_or_none()
    if submission is None or submission.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    # 3. Check lifecycle immutability
    if submission.status == SubmissionStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Approved submissions are immutable. Cannot upload documents.",
        )
    if submission.status == SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Submissions currently pending review are locked. Cannot upload documents.",
        )

    # 4. Stream and bounded buffer reading
    content_buffer = bytearray()
    while True:
        chunk = file.file.read(CHUNK_SIZE)
        if not chunk:
            break
        content_buffer.extend(chunk)
        if len(content_buffer) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="File size exceeds the 10 MB limit.",
            )

    file_bytes = bytes(content_buffer)

    # 5. Validate file content and magic bytes
    declared_mime = file.content_type or ""
    verified_mime = validate_file_content(file_bytes, declared_mime)

    # 6. Sanitize filename
    safe_filename = sanitize_filename(file.filename)

    # 7. Calculate SHA-256 hash & check deduplication for same submission
    sha256_hash = hashlib.sha256(file_bytes).hexdigest()
    duplicate_doc = db.execute(
        select(SubmissionDocument).where(
            SubmissionDocument.submission_id == submission.id,
            SubmissionDocument.sha256_hash == sha256_hash,
        )
    ).scalar_one_or_none()
    if duplicate_doc is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A document with identical content has already been uploaded for this submission.",
        )

    # 8. Generate safe random object key
    document_id = uuid.uuid4()
    object_key = f"submissions/{submission.id}/documents/{document_id}"

    # 9. Upload to private S3/MinIO
    try:
        storage.upload_file(
            file_bytes=file_bytes,
            object_key=object_key,
            content_type=verified_mime,
        )
    except Exception as exc:
        logger.error(f"Failed to upload document to storage: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Storage service failure during document upload.",
        )

    # 10. Persist metadata in PostgreSQL with compensating rollback
    new_doc = SubmissionDocument(
        id=document_id,
        submission_id=submission.id,
        original_filename=safe_filename,
        object_key=object_key,
        mime_type=verified_mime,
        file_size=len(file_bytes),
        sha256_hash=sha256_hash,
        uploaded_by=current_user.id,
    )
    db.add(new_doc)

    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.DOCUMENT_UPLOADED,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=new_doc.id,
        result=AuditResult.SUCCESS,
        after_data={
            "id": str(new_doc.id),
            "submission_id": str(submission.id),
            "original_filename": safe_filename,
            "mime_type": verified_mime,
            "file_size": len(file_bytes),
            "sha256_hash": sha256_hash,
        },
        context={
            "mime_type": verified_mime,
            "file_size": len(file_bytes),
            "sha256_hash": sha256_hash,
            "submission_id": str(submission.id),
        },
        request=request,
        commit=False,
    )

    try:
        db.commit()
        db.refresh(new_doc)
    except Exception as exc:
        db.rollback()
        logger.error(f"Database insertion failed after object upload: {exc}. Performing compensating cleanup.")
        try:
            storage.delete_file(object_key)
        except Exception as cleanup_exc:
            logger.error(f"Compensating storage cleanup failed for {object_key}: {cleanup_exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record document metadata.",
        )

    return new_doc


@router.get(
    "/submissions/{submission_id}/documents",
    response_model=List[SubmissionDocumentResponse],
    summary="List all documents attached to a submission",
)
def list_submission_documents(
    submission_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns metadata of all documents attached to the given submission.
    - STUDENT: only own submission (404 otherwise).
    - FACULTY / HOD: only submissions within reviewer's department (404 otherwise).
    - ADMIN: global access.
    - MinIO internal object keys/URLs are never exposed.
    """
    submission = db.execute(
        select(Submission).where(Submission.id == submission_id)
    ).scalar_one_or_none()
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    # Role-based authorization & department isolation
    if current_user.role == UserRole.STUDENT.value:
        student = db.execute(
            select(Student).where(Student.user_id == current_user.id)
        ).scalar_one_or_none()
        if student is None or submission.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Submission not found.",
            )
    elif current_user.role in (UserRole.FACULTY.value, UserRole.HOD.value):
        reviewer_dept = get_user_department_id(current_user, db)
        if not reviewer_dept or submission.student.department_id != reviewer_dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Submission not found.",
            )
    elif current_user.role == UserRole.ADMIN.value:
        pass
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to access submission documents.",
        )

    stmt = (
        select(SubmissionDocument)
        .where(SubmissionDocument.submission_id == submission_id)
        .order_by(SubmissionDocument.created_at.asc())
    )
    return db.execute(stmt).scalars().all()


@router.get(
    "/submission-documents/{document_id}/download",
    response_model=SubmissionDocumentDownloadResponse,
    summary="Generate a secure presigned download URL for a document",
)
def download_submission_document(
    document_id: uuid.UUID,
    request: Optional[Request] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
):
    """
    Generates a short-lived presigned GET URL (15 minutes validity).
    Authorization is enforced strictly BEFORE generating the URL:
    - STUDENT: only documents attached to own submissions (404 otherwise).
    - FACULTY / HOD: only documents attached to submissions in their department (404 otherwise).
    - ADMIN: global download authorization.
    - Unauthorized access returns 404 without revealing whether the document exists.
    """
    doc = db.execute(
        select(SubmissionDocument).where(SubmissionDocument.id == document_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    submission = doc.submission
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Authorization checks
    if current_user.role == UserRole.STUDENT.value:
        student = db.execute(
            select(Student).where(Student.user_id == current_user.id)
        ).scalar_one_or_none()
        if student is None or submission.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )
    elif current_user.role in (UserRole.FACULTY.value, UserRole.HOD.value):
        reviewer_dept = get_user_department_id(current_user, db)
        if not reviewer_dept or submission.student.department_id != reviewer_dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )
    elif current_user.role == UserRole.ADMIN.value:
        pass
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to download document.",
        )

    # Generate 15-minute (900 seconds) presigned GET URL
    presigned_url = storage.generate_presigned_url(doc.object_key, expiration=900)

    # Audit download request (without sensitive presigned URL or storage details)
    create_audit_log(
        db=db,
        actor_user=current_user,
        action=AuditAction.DOCUMENT_DOWNLOADED,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=doc.id,
        result=AuditResult.SUCCESS,
        context={"submission_id": str(submission.id)},
        request=request,
        commit=True,
    )

    return SubmissionDocumentDownloadResponse(
        download_url=presigned_url,
        expires_in=900,
    )


@router.delete(
    "/submission-documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an attached document from a submission",
)
def delete_submission_document(
    document_id: uuid.UUID,
    request: Optional[Request] = None,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
):
    """
    Deletes an attached document from object storage and removes metadata from PostgreSQL.
    - Role: STUDENT only (self ownership).
    - Only allowed when submission is DRAFT or REJECTED.
    - PENDING_REVIEW or APPROVED returns 423 Locked.
    - Cross-student access returns 404.
    - Atomic failure handling: storage deletion error fails the request before DB deletion.
    """
    student = db.execute(
        select(Student).where(Student.user_id == current_user.id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    doc = db.execute(
        select(SubmissionDocument).where(SubmissionDocument.id == document_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    submission = doc.submission
    if submission is None or submission.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Submission lifecycle immutability
    if submission.status == SubmissionStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Approved submissions are immutable. Cannot delete documents.",
        )
    if submission.status == SubmissionStatus.PENDING_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Submissions currently pending review are locked. Cannot delete documents.",
        )

    # 1. Delete object from storage
    try:
        storage.delete_file(doc.object_key)
    except Exception as exc:
        logger.error(f"Failed to delete object {doc.object_key} from storage: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document from storage.",
        )

    # 2. Delete metadata row from PostgreSQL
    try:
        before_data = {
            "id": str(doc.id),
            "submission_id": str(submission.id),
            "original_filename": doc.original_filename,
            "mime_type": doc.mime_type,
            "file_size": doc.file_size,
            "sha256_hash": doc.sha256_hash,
        }
        create_audit_log(
            db=db,
            actor_user=current_user,
            action=AuditAction.DOCUMENT_DELETED,
            resource_type=AuditResourceType.DOCUMENT,
            resource_id=doc.id,
            result=AuditResult.SUCCESS,
            before_data=before_data,
            context={"submission_id": str(submission.id)},
            request=request,
            commit=False,
        )
        db.delete(doc)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error(f"Failed to delete document metadata from database: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document metadata.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)

