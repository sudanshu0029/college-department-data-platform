'use client';

import React, { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import {
  Submission,
  SubmissionDocument,
  SubmissionDocumentDownloadResponse,
  StudentProfile,
  AcademicYear,
  Semester,
  Category,
  SubmissionRejectRequest,
} from '@/types';
import { api, ApiClientError } from '@/lib/api';
import { SubmissionStatusBadge } from '@/components/submissions/SubmissionStatusBadge';

function SubmissionReviewContent() {
  const params = useParams();
  const router = useRouter();
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();

  const submissionId = params?.id as string;

  // Data states
  const [submission, setSubmission] = useState<Submission | null>(null);
  const [documents, setDocuments] = useState<SubmissionDocument[]>([]);
  const [student, setStudent] = useState<StudentProfile | null>(null);

  // Metadata labels
  const [academicYearName, setAcademicYearName] = useState<string>('');
  const [semesterName, setSemesterName] = useState<string>('');
  const [categoryName, setCategoryName] = useState<string>('');

  // UI state
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Action states
  const [isApproving, setIsApproving] = useState(false);
  const [isRejecting, setIsRejecting] = useState(false);
  const [downloadingDocId, setDownloadingDocId] = useState<string | null>(null);

  // Modals
  const [showApproveModal, setShowApproveModal] = useState(false);
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectionReason, setRejectionReason] = useState('');
  const [rejectionError, setRejectionError] = useState<string | null>(null);

  // Format file size
  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  // 1. Fetch submission, documents, student profile, and labels
  const loadSubmissionData = useCallback(async (preserveError = false) => {
    if (!submissionId || !isAuthenticated || !user || !['FACULTY', 'HOD'].includes(user.role)) {
      return;
    }

    if (!preserveError) {
      setIsLoading(true);
      setErrorMessage(null);
    }

    try {
      const [subData, docData, yearsData, catsData] = await Promise.all([
        api.get<Submission>(`/submissions/${submissionId}`),
        api.get<SubmissionDocument[]>(`/submissions/${submissionId}/documents`),
        api.get<AcademicYear[]>('/academic-years'),
        api.get<Category[]>('/categories'),
      ]);

      setSubmission(subData);
      setDocuments(docData || []);

      // Resolve Academic Year
      const ay = (yearsData || []).find((y) => y.id === subData.academic_year_id);
      if (ay) setAcademicYearName(ay.name);

      // Resolve Category
      const cat = (catsData || []).find((c) => c.id === subData.category_id);
      if (cat) setCategoryName(cat.name);

      // Resolve Semester
      if (subData.academic_year_id) {
        try {
          const semData = await api.get<Semester[]>(
            `/academic-years/${subData.academic_year_id}/semesters`
          );
          const sem = (semData || []).find((s) => s.id === subData.semester_id);
          if (sem) setSemesterName(`${sem.name} (${sem.code})`);
        } catch {
          // Non-critical label lookup
        }
      }

      // Fetch Student Profile
      if (subData.student_id) {
        try {
          const studentProfile = await api.get<StudentProfile>(`/students/${subData.student_id}`);
          setStudent(studentProfile);
        } catch {
          // If profile lookup fails, student id is still displayed
        }
      }
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 404) {
          setErrorMessage(
            'Submission not found or not authorized for evaluation in your department.'
          );
        } else if (err.status === 403) {
          setErrorMessage('Permission denied: You do not have authority to review this submission.');
        } else if (err.status === 401) {
          setErrorMessage('Session expired. Please log in again.');
        } else {
          setErrorMessage(err.message || 'Failed to load submission.');
        }
      } else {
        setErrorMessage('Network error loading submission details.');
      }
    } finally {
      setIsLoading(false);
    }
  }, [submissionId, isAuthenticated, user]);

  useEffect(() => {
    loadSubmissionData();
  }, [loadSubmissionData]);

  // Role validation
  if (!authLoading && user && !['FACULTY', 'HOD'].includes(user.role)) {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>🚫</span>
          <div>
            <div style={{ fontWeight: '600' }}>Permission Denied (403)</div>
            <div>Submission evaluation is restricted to department faculty and HOD reviewers.</div>
          </div>
        </div>
      </div>
    );
  }

  // Handle Document Download
  const handleDownloadDocument = async (doc: SubmissionDocument) => {
    setDownloadingDocId(doc.id);
    try {
      const response = await api.get<SubmissionDocumentDownloadResponse>(
        `/submission-documents/${doc.id}/download`
      );
      if (response && response.download_url) {
        window.open(response.download_url, '_blank', 'noopener,noreferrer');
      } else {
        alert('Could not retrieve secure download URL.');
      }
    } catch (err: any) {
      const msg = err instanceof ApiClientError ? err.message : 'Failed to download document.';
      alert(msg);
    } finally {
      setDownloadingDocId(null);
    }
  };

  // Handle Approve Submission
  const handleApprove = async () => {
    if (!submission || submission.status !== 'PENDING_REVIEW') return;

    setIsApproving(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const updated = await api.post<Submission>(`/submissions/${submissionId}/approve`);
      setSubmission(updated);
      setShowApproveModal(false);
      setSuccessMessage(
        'Submission approved successfully! The record is now permanently verified and immutable.'
      );
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 409 || err.status === 423) {
          setErrorMessage(
            `Submission status changed concurrently (${err.message || 'Action conflict'}). Refreshing state...`
          );
          // Concurrency safety: refresh submission state while preserving the error notice
          loadSubmissionData(true);
        } else if (err.status === 403) {
          setErrorMessage('Permission denied: You cannot approve submissions in this department.');
        } else {
          setErrorMessage(err.message || 'Failed to approve submission.');
        }
      } else {
        setErrorMessage('Network error while approving submission.');
      }
      setShowApproveModal(false);
    } finally {
      setIsApproving(false);
    }
  };

  // Handle Reject Submission
  const handleReject = async () => {
    if (!submission || submission.status !== 'PENDING_REVIEW') return;

    const trimmedReason = rejectionReason.trim();
    if (!trimmedReason) {
      setRejectionError('Rejection reason cannot be blank.');
      return;
    }
    if (trimmedReason.length < 10) {
      setRejectionError('Rejection reason must contain at least 10 non-whitespace characters.');
      return;
    }

    setIsRejecting(true);
    setRejectionError(null);
    setErrorMessage(null);
    setSuccessMessage(null);

    const payload: SubmissionRejectRequest = { reason: trimmedReason };

    try {
      const updated = await api.post<Submission>(`/submissions/${submissionId}/reject`, payload);
      setSubmission(updated);
      setShowRejectModal(false);
      setRejectionReason('');
      setSuccessMessage(
        'Submission rejected with feedback. The student has been notified and can revise and resubmit.'
      );
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 409 || err.status === 423) {
          setErrorMessage(
            `Submission status changed concurrently (${err.message || 'Action conflict'}). Refreshing state...`
          );
          // Concurrency safety: refresh submission state while preserving the error notice
          loadSubmissionData(true);
        } else if (err.status === 422) {
          setRejectionError(
            err.message || 'Validation error: Rejection reason must be at least 10 characters.'
          );
          setIsRejecting(false);
          return;
        } else if (err.status === 403) {
          setErrorMessage('Permission denied: You cannot reject submissions in this department.');
        } else {
          setErrorMessage(err.message || 'Failed to reject submission.');
        }
      } else {
        setErrorMessage('Network error while rejecting submission.');
      }
      setShowRejectModal(false);
    } finally {
      setIsRejecting(false);
    }
  };

  if (isLoading) {
    return (
      <div style={{ padding: '2rem', maxWidth: '960px', margin: '0 auto' }}>
        <div
          style={{
            height: '240px',
            backgroundColor: 'var(--bg-surface)',
            borderRadius: 'var(--radius-lg)',
            border: '1px solid var(--border-subtle)',
            animation: 'pulse 1.5s ease-in-out infinite',
          }}
        />
        <style jsx>{`
          @keyframes pulse {
            0%, 100% { opacity: 0.6; }
            50% { opacity: 0.3; }
          }
        `}</style>
      </div>
    );
  }

  if (errorMessage && !submission) {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>⚠️</span>
          <div>
            <div style={{ fontWeight: '600' }}>Error Loading Submission</div>
            <div>{errorMessage}</div>
            <div style={{ marginTop: '1rem' }}>
              <Link href="/dashboard/review" className="btn btn-secondary">
                ← Back to Review Queue
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!submission) return null;

  const isPending = submission.status === 'PENDING_REVIEW';
  const isApproved = submission.status === 'APPROVED';
  const isRejected = submission.status === 'REJECTED';
  const isDraft = submission.status === 'DRAFT';

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1000px', margin: '0 auto' }}>
      {/* BREADCRUMB */}
      <div style={{ marginBottom: '1.25rem' }}>
        <Link
          href="/dashboard/review"
          style={{
            fontSize: '0.875rem',
            color: 'var(--accent-primary)',
            textDecoration: 'none',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          ← Back to Department Review Queue
        </Link>
      </div>

      {/* SUCCESS BANNER */}
      {successMessage && (
        <div
          className="alert"
          role="status"
          style={{
            backgroundColor: 'var(--status-approved-bg)',
            color: 'var(--status-approved)',
            border: '1px solid rgba(16, 185, 129, 0.3)',
            marginBottom: '1.25rem',
          }}
        >
          <span>✓</span>
          <div style={{ flex: 1 }}>{successMessage}</div>
        </div>
      )}

      {/* ERROR BANNER */}
      {errorMessage && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: '1.25rem' }}>
          <span>⚠️</span>
          <div>{errorMessage}</div>
        </div>
      )}

      {/* STATUS NOTICES */}
      {isApproved && (
        <div
          data-testid="reviewer-approved-banner"
          style={{
            padding: '1rem 1.25rem',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'var(--status-approved-bg)',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            color: 'var(--status-approved)',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
          }}
        >
          <span style={{ fontSize: '1.25rem' }}>✓</span>
          <div>
            <div style={{ fontWeight: '600' }}>Approved & Verified Record</div>
            <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              This submission has been approved and permanently verified. Approved submissions are strictly immutable.
            </div>
          </div>
        </div>
      )}

      {isRejected && (
        <div
          data-testid="reviewer-rejected-banner"
          style={{
            padding: '1.25rem',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'rgba(239, 68, 68, 0.1)',
            border: '1px solid var(--status-rejected)',
            marginBottom: '1.5rem',
          }}
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              color: 'var(--status-rejected)',
              fontWeight: '700',
              marginBottom: '0.5rem',
            }}
          >
            <span>✕</span>
            <span>Submission Rejected</span>
          </div>
          <div
            style={{
              backgroundColor: 'var(--bg-card)',
              padding: '0.875rem 1rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid rgba(239, 68, 68, 0.3)',
              color: 'var(--text-primary)',
              fontSize: '0.9375rem',
              marginBottom: '0.5rem',
            }}
          >
            <strong>Reviewer Feedback:</strong> {submission.rejection_reason || 'No reason provided.'}
          </div>
          <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
            The student may revise submission details, attach additional evidence, and resubmit for review.
          </div>
        </div>
      )}

      {isDraft && (
        <div
          data-testid="reviewer-draft-banner"
          style={{
            padding: '1rem 1.25rem',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'var(--status-draft-bg)',
            border: '1px solid rgba(100, 116, 139, 0.3)',
            color: 'var(--text-secondary)',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
          }}
        >
          <span style={{ fontSize: '1.25rem' }}>📝</span>
          <div>
            <div style={{ fontWeight: '600', color: 'var(--text-primary)' }}>Draft State</div>
            <div style={{ fontSize: '0.8125rem' }}>
              This submission is currently a draft and has not yet been submitted by the student for review.
            </div>
          </div>
        </div>
      )}

      {/* MAIN CARD */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-subtle)',
          padding: '1.75rem',
          boxShadow: 'var(--shadow-md)',
          marginBottom: '1.5rem',
        }}
      >
        {/* Header: Title + Status + Action Buttons */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '1rem',
            flexWrap: 'wrap',
            borderBottom: '1px solid var(--border-subtle)',
            paddingBottom: '1.25rem',
            marginBottom: '1.5rem',
          }}
        >
          <div style={{ flex: 1, minWidth: '260px' }}>
            <h1
              style={{
                fontSize: '1.5rem',
                fontWeight: '700',
                color: 'var(--text-primary)',
                letterSpacing: '-0.025em',
              }}
            >
              {submission.title}
            </h1>
            <div
              style={{
                fontSize: '0.8125rem',
                color: 'var(--text-muted)',
                marginTop: '0.35rem',
                display: 'flex',
                gap: '1rem',
                flexWrap: 'wrap',
              }}
            >
              <span>ID: <code style={{ color: 'var(--text-secondary)' }}>{submission.id}</code></span>
              <span>Submitted: {new Date(submission.submitted_at || submission.created_at).toLocaleDateString()}</span>
              {submission.approved_at && (
                <span>Approved: {new Date(submission.approved_at).toLocaleDateString()}</span>
              )}
              {submission.rejected_at && (
                <span>Rejected: {new Date(submission.rejected_at).toLocaleDateString()}</span>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <SubmissionStatusBadge status={submission.status} />

            {/* Evaluation Actions (Only for PENDING_REVIEW) */}
            {isPending && (
              <div data-testid="reviewer-actions" style={{ display: 'flex', gap: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setShowRejectModal(true)}
                  className="btn btn-danger"
                  style={{ fontSize: '0.875rem' }}
                >
                  ✕ Reject
                </button>
                <button
                  type="button"
                  onClick={() => setShowApproveModal(true)}
                  className="btn btn-primary"
                  style={{ backgroundColor: 'var(--status-approved)', fontSize: '0.875rem' }}
                >
                  ✓ Approve Submission
                </button>
              </div>
            )}
          </div>
        </div>

        {/* STUDENT & METADATA GRID */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: '1rem',
            marginBottom: '1.5rem',
          }}
        >
          {/* Student Profile Info */}
          <div
            style={{
              padding: '1rem',
              backgroundColor: 'var(--bg-card)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
              Student Identity
            </div>
            {student ? (
              <div>
                <div style={{ fontWeight: '600', color: 'var(--text-primary)' }}>
                  {student.first_name} {student.last_name}
                </div>
                <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                  Roll No: <strong>{student.roll_number}</strong>
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Admission Year: {student.admission_year}
                </div>
              </div>
            ) : (
              <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                ID: {submission.student_id}
              </div>
            )}
          </div>

          {/* Academic Session */}
          <div
            style={{
              padding: '1rem',
              backgroundColor: 'var(--bg-card)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
              Academic Session
            </div>
            <div style={{ fontWeight: '600', color: 'var(--text-primary)' }}>
              {academicYearName || 'Loading...'}
            </div>
            <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
              {semesterName || 'Loading...'}
            </div>
          </div>

          {/* Category */}
          <div
            style={{
              padding: '1rem',
              backgroundColor: 'var(--bg-card)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
              Achievement Category
            </div>
            <div style={{ fontWeight: '600', color: 'var(--text-primary)' }}>
              {categoryName || 'Loading...'}
            </div>
          </div>
        </div>

        {/* ABSTRACT / DESCRIPTION */}
        <div style={{ marginBottom: '2rem' }}>
          <div
            style={{
              fontSize: '0.8125rem',
              fontWeight: '600',
              color: 'var(--text-secondary)',
              marginBottom: '0.5rem',
            }}
          >
            Description / Abstract
          </div>
          <div
            style={{
              padding: '1.25rem',
              backgroundColor: 'var(--bg-card)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
              fontSize: '0.9375rem',
              lineHeight: '1.6',
              color: submission.description ? 'var(--text-primary)' : 'var(--text-muted)',
              whiteSpace: 'pre-wrap',
            }}
          >
            {submission.description || 'No detailed description provided by the student.'}
          </div>
        </div>

        {/* ATTACHED EVIDENCE DOCUMENTS SECTION */}
        <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '1.5rem' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '1rem',
            }}
          >
            <h3 style={{ fontSize: '1.125rem', fontWeight: '600', color: 'var(--text-primary)' }}>
              Evidence & Supporting Documents ({documents.length})
            </h3>
            <span style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
              Inspect uploaded documentation to verify achievement
            </span>
          </div>

          {documents.length === 0 ? (
            <div
              style={{
                padding: '2rem',
                textAlign: 'center',
                backgroundColor: 'var(--bg-subtle)',
                borderRadius: 'var(--radius-md)',
                border: '1px dashed var(--border-subtle)',
                color: 'var(--text-muted)',
              }}
            >
              <span style={{ fontSize: '1.75rem', display: 'block', marginBottom: '0.5rem' }}>📄</span>
              <p style={{ fontSize: '0.9rem' }}>No evidence documents attached to this submission.</p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {documents.map((doc) => {
                const isDownloading = downloadingDocId === doc.id;
                return (
                  <div
                    key={doc.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '1rem',
                      backgroundColor: 'var(--bg-card)',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border-subtle)',
                      flexWrap: 'wrap',
                      gap: '1rem',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem', minWidth: '220px' }}>
                      <span style={{ fontSize: '1.5rem' }}>
                        {doc.mime_type.includes('pdf') ? '📕' : '🖼️'}
                      </span>
                      <div>
                        <div
                          style={{
                            fontSize: '0.9375rem',
                            fontWeight: '600',
                            color: 'var(--text-primary)',
                            wordBreak: 'break-word',
                          }}
                        >
                          {doc.original_filename}
                        </div>
                        <div
                          style={{
                            fontSize: '0.75rem',
                            color: 'var(--text-muted)',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.75rem',
                            marginTop: '0.2rem',
                          }}
                        >
                          <span>{formatFileSize(doc.file_size)}</span>
                          <span>•</span>
                          <span>{doc.mime_type}</span>
                          <span>•</span>
                          <span>Uploaded: {new Date(doc.created_at).toLocaleDateString()}</span>
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleDownloadDocument(doc)}
                      disabled={isDownloading}
                      className="btn btn-secondary"
                      style={{ fontSize: '0.8125rem', padding: '0.45rem 1rem' }}
                      aria-label={`Download ${doc.original_filename}`}
                    >
                      {isDownloading ? 'Downloading...' : '⬇️ Download Document'}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* APPROVE CONFIRMATION MODAL */}
      {showApproveModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="approve-modal-title"
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
            padding: '1rem',
          }}
        >
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '500px',
              width: '100%',
              padding: '2rem',
              boxShadow: 'var(--shadow-lg)',
            }}
          >
            <h2
              id="approve-modal-title"
              style={{
                fontSize: '1.25rem',
                fontWeight: '700',
                color: 'var(--text-primary)',
                marginBottom: '0.75rem',
              }}
            >
              Confirm Submission Approval
            </h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', lineHeight: '1.6', marginBottom: '1.5rem' }}>
              Are you sure you want to approve <strong>"{submission.title}"</strong>?
              <br /><br />
              <strong style={{ color: 'var(--status-approved)' }}>Important:</strong> Approval marks this record as officially verified and permanently immutable. It will be recorded in the departmental audit log and cannot be reverted.
            </p>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                onClick={() => setShowApproveModal(false)}
                disabled={isApproving}
                className="btn btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleApprove}
                disabled={isApproving}
                className="btn btn-primary"
                style={{ backgroundColor: 'var(--status-approved)' }}
              >
                {isApproving ? 'Approving...' : 'Confirm Approval'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* REJECT MODAL WITH REASON */}
      {showRejectModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="reject-modal-title"
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
            padding: '1rem',
          }}
        >
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '540px',
              width: '100%',
              padding: '2rem',
              boxShadow: 'var(--shadow-lg)',
            }}
          >
            <h2
              id="reject-modal-title"
              style={{
                fontSize: '1.25rem',
                fontWeight: '700',
                color: 'var(--status-rejected)',
                marginBottom: '0.5rem',
              }}
            >
              Reject Submission
            </h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginBottom: '1.25rem' }}>
              Please provide constructive feedback or rationale explaining why this submission is rejected. The student will be able to review your feedback, make corrections, and resubmit.
            </p>

            {rejectionError && (
              <div className="alert alert-danger" role="alert" style={{ marginBottom: '1rem' }}>
                <span>⚠️</span>
                <div>{rejectionError}</div>
              </div>
            )}

            <div className="form-group">
              <label
                htmlFor="rejection-reason-input"
                className="form-label"
                style={{ fontSize: '0.875rem' }}
              >
                Rejection Rationale <span style={{ color: 'var(--status-rejected)' }}>*</span>
              </label>
              <textarea
                id="rejection-reason-input"
                value={rejectionReason}
                onChange={(e) => {
                  setRejectionReason(e.target.value);
                  setRejectionError(null);
                }}
                rows={4}
                placeholder="Explain the required corrections, missing evidence documents, or accreditation discrepancies (min 10 characters)..."
                className="form-input"
                style={{ resize: 'vertical' }}
              />
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  color: rejectionReason.trim().length >= 10 ? 'var(--text-muted)' : 'var(--status-pending)',
                  marginTop: '0.35rem',
                }}
              >
                <span>Minimum 10 non-whitespace characters required</span>
                <span>{rejectionReason.trim().length} characters</span>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
              <button
                type="button"
                onClick={() => {
                  setShowRejectModal(false);
                  setRejectionReason('');
                  setRejectionError(null);
                }}
                disabled={isRejecting}
                className="btn btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleReject}
                disabled={isRejecting || rejectionReason.trim().length < 10}
                className="btn btn-danger"
              >
                {isRejecting ? 'Rejecting...' : 'Confirm Rejection'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function SubmissionReviewPage() {
  return (
    <React.Suspense
      fallback={
        <div style={{ padding: '2rem', maxWidth: '1000px', margin: '0 auto' }}>
          <div
            style={{
              height: '240px',
              backgroundColor: 'var(--bg-surface)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--border-subtle)',
            }}
          />
        </div>
      }
    >
      <SubmissionReviewContent />
    </React.Suspense>
  );
}
