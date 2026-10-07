'use client';

import React, { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import {
  Submission,
  SubmissionDocument,
  AcademicYear,
  Semester,
  AcademicYearCategory,
  SubmissionUpdateRequest,
} from '@/types';
import { api, ApiClientError } from '@/lib/api';
import { SubmissionStatusBadge } from '@/components/submissions/SubmissionStatusBadge';
import { DocumentManager } from '@/components/submissions/DocumentManager';

function SubmissionDetailContent() {
  const params = useParams();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();

  const submissionId = params?.id as string;
  const isJustCreated = searchParams?.get('created') === 'true';

  // Core Data
  const [submission, setSubmission] = useState<Submission | null>(null);
  const [documents, setDocuments] = useState<SubmissionDocument[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [categories, setCategories] = useState<AcademicYearCategory[]>([]);

  // Metadata labels
  const [academicYearName, setAcademicYearName] = useState<string>('');
  const [semesterName, setSemesterName] = useState<string>('');
  const [categoryName, setCategoryName] = useState<string>('');

  // Editable Form fields
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [academicYearId, setAcademicYearId] = useState('');
  const [semesterId, setSemesterId] = useState('');
  const [categoryId, setCategoryId] = useState('');

  // Status & UI States
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isSubmittingForReview, setIsSubmittingForReview] = useState(false);
  const [showSubmitModal, setShowSubmitModal] = useState(false);

  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(
    isJustCreated ? 'Draft created successfully. You may attach evidence documents and submit when ready.' : null
  );

  // 1. Fetch submission & documents
  const loadSubmissionData = useCallback(async () => {
    if (!submissionId || !isAuthenticated || user?.role !== 'STUDENT') return;

    setIsLoading(true);
    setErrorMessage(null);

    try {
      const [subData, docData, yearsData] = await Promise.all([
        api.get<Submission>(`/submissions/${submissionId}`),
        api.get<SubmissionDocument[]>(`/submissions/${submissionId}/documents`),
        api.get<AcademicYear[]>('/academic-years'),
      ]);

      setSubmission(subData);
      setDocuments(docData || []);
      setAcademicYears(yearsData || []);

      // Populate form fields
      setTitle(subData.title);
      setDescription(subData.description || '');
      setAcademicYearId(subData.academic_year_id);
      setSemesterId(subData.semester_id);
      setCategoryId(subData.category_id);

      // Find current Academic Year name
      const curYear = (yearsData || []).find((y) => y.id === subData.academic_year_id);
      if (curYear) {
        setAcademicYearName(curYear.name);
      }

      // Load associated semesters and categories
      if (subData.academic_year_id) {
        const [semData, catData] = await Promise.all([
          api.get<Semester[]>(`/academic-years/${subData.academic_year_id}/semesters`),
          api.get<AcademicYearCategory[]>(`/academic-years/${subData.academic_year_id}/categories`),
        ]);
        setSemesters(semData || []);
        setCategories((catData || []).filter((c) => c.is_enabled));

        const curSem = (semData || []).find((s) => s.id === subData.semester_id);
        if (curSem) setSemesterName(`${curSem.name} (${curSem.code})`);

        const curCat = (catData || []).find((c) => c.category_id === subData.category_id);
        if (curCat?.category) setCategoryName(curCat.category.name);
      }
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 404) {
          setErrorMessage('Submission not found or you do not have permission to access it.');
        } else if (err.status === 403) {
          setErrorMessage('Permission denied: You cannot access this submission.');
        } else if (err.status === 401) {
          setErrorMessage('Session expired. Please log in again.');
        } else {
          setErrorMessage(err.message || 'Failed to load submission.');
        }
      } else {
        setErrorMessage('Network error loading submission.');
      }
    } finally {
      setIsLoading(false);
    }
  }, [submissionId, isAuthenticated, user]);

  useEffect(() => {
    loadSubmissionData();
  }, [loadSubmissionData]);

  // 2. Cascade when student changes academicYearId during editing
  const handleAcademicYearChange = async (newYearId: string) => {
    setAcademicYearId(newYearId);
    setSemesterId('');
    setCategoryId('');
    if (!newYearId) {
      setSemesters([]);
      setCategories([]);
      return;
    }

    try {
      const [semData, catData] = await Promise.all([
        api.get<Semester[]>(`/academic-years/${newYearId}/semesters`),
        api.get<AcademicYearCategory[]>(`/academic-years/${newYearId}/categories`),
      ]);
      setSemesters(semData || []);
      setCategories((catData || []).filter((c) => c.is_enabled));
    } catch (err) {
      console.error('Failed to reload cascade options:', err);
    }
  };

  // Role validation
  if (!authLoading && user && user.role !== 'STUDENT') {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>🚫</span>
          <div>
            <div style={{ fontWeight: '600' }}>Permission Denied (403)</div>
            <div>Only student accounts may access submission workflows.</div>
          </div>
        </div>
      </div>
    );
  }

  const isEditable = submission?.status === 'DRAFT' || submission?.status === 'REJECTED';
  const isApproved = submission?.status === 'APPROVED';
  const isPending = submission?.status === 'PENDING_REVIEW';
  const isRejected = submission?.status === 'REJECTED';

  // Handle Save Changes (PATCH /submissions/{id})
  const handleSaveChanges = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isEditable) return;

    const cleanTitle = title.trim();
    if (!cleanTitle) {
      setErrorMessage('Submission title cannot be blank.');
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    const payload: SubmissionUpdateRequest = {
      title: cleanTitle,
      description: description.trim() || null,
      academic_year_id: academicYearId,
      semester_id: semesterId,
      category_id: categoryId,
    };

    try {
      const updated = await api.patch<Submission>(`/submissions/${submissionId}`, payload);
      setSubmission(updated);
      setSuccessMessage('Changes saved successfully.');
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 423) {
          setErrorMessage('This submission is locked and cannot be modified.');
        } else if (err.status === 409) {
          setErrorMessage('Cannot edit: submission is currently under review or locked.');
        } else if (err.status === 422) {
          setErrorMessage(err.message || 'Validation failed. Check your input values.');
        } else {
          setErrorMessage(err.message || 'Failed to update submission.');
        }
      } else {
        setErrorMessage('Network error while saving changes.');
      }
    } finally {
      setIsSaving(false);
    }
  };

  // Handle Submit for Review (POST /submissions/{id}/submit)
  const handleSubmitForReview = async () => {
    if (!isEditable) return;

    setIsSubmittingForReview(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const updated = await api.post<Submission>(`/submissions/${submissionId}/submit`);
      setSubmission(updated);
      setShowSubmitModal(false);
      setSuccessMessage(
        isRejected
          ? 'Resubmitted for review successfully! Your submission is now in the faculty review queue.'
          : 'Submitted for review successfully! Your submission is now locked pending reviewer evaluation.'
      );
      // Reload documents to ensure fresh state
      const docData = await api.get<SubmissionDocument[]>(`/submissions/${submissionId}/documents`);
      setDocuments(docData || []);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 423) {
          setErrorMessage('This submission is currently locked.');
        } else if (err.status === 409) {
          setErrorMessage('Invalid status transition for this submission.');
        } else {
          setErrorMessage(err.message || 'Failed to submit for review.');
        }
      } else {
        setErrorMessage('Network error while submitting for review.');
      }
      setShowSubmitModal(false);
    } finally {
      setIsSubmittingForReview(false);
    }
  };

  if (isLoading) {
    return (
      <div style={{ padding: '2rem', maxWidth: '900px', margin: '0 auto' }}>
        <div
          style={{
            height: '200px',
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
              <Link href="/dashboard/submissions" className="btn btn-secondary">
                ← Back to My Submissions
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!submission) return null;

  return (
    <div style={{ padding: '1.5rem', maxWidth: '960px', margin: '0 auto' }}>
      {/* BREADCRUMB */}
      <div style={{ marginBottom: '1.25rem' }}>
        <Link
          href="/dashboard/submissions"
          style={{
            fontSize: '0.875rem',
            color: 'var(--accent-primary)',
            textDecoration: 'none',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          ← Back to My Submissions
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

      {/* REJECTION REASON BANNER */}
      {isRejected && (
        <div
          data-testid="rejection-experience-banner"
          style={{
            padding: '1.25rem 1.5rem',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'rgba(239, 68, 68, 0.12)',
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
              fontSize: '1rem',
              marginBottom: '0.5rem',
            }}
          >
            <span>❌</span>
            <span>Submission Rejected by Department Reviewer</span>
          </div>
          <div
            style={{
              backgroundColor: 'var(--bg-card)',
              padding: '0.875rem 1rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid rgba(239, 68, 68, 0.3)',
              color: 'var(--text-primary)',
              fontSize: '0.9375rem',
              marginBottom: '0.75rem',
            }}
          >
            <strong>Reviewer Reason:</strong> {submission.rejection_reason || 'No specific reason provided.'}
          </div>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
            💡 You may edit the submission details, attach revised or additional evidence documents, and resubmit.
            Resubmission will clear the rejection state and return this submission to the review queue.
          </p>
        </div>
      )}

      {/* PENDING REVIEW BANNER */}
      {isPending && (
        <div
          data-testid="pending-review-banner"
          style={{
            padding: '1rem 1.25rem',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'var(--status-pending-bg)',
            border: '1px solid rgba(245, 158, 11, 0.4)',
            color: 'var(--status-pending)',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
          }}
        >
          <span style={{ fontSize: '1.25rem' }}>⏳</span>
          <div>
            <div style={{ fontWeight: '600' }}>Pending Review</div>
            <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              This submission is locked and currently queued for faculty evaluation. Modifications and document deletions are disabled.
            </div>
          </div>
        </div>
      )}

      {/* APPROVED BANNER */}
      {isApproved && (
        <div
          data-testid="approved-banner"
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
            <div style={{ fontWeight: '600' }}>Approved & Verified</div>
            <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              This submission has been approved by the department. Approved submissions are permanent and strictly immutable.
            </div>
          </div>
        </div>
      )}

      {/* MAIN CARD: SUBMISSION DETAILS */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-subtle)',
          padding: '1.75rem',
          boxShadow: 'var(--shadow-md)',
        }}
      >
        {/* Header: Title & Status */}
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
          <div>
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
                fontSize: '0.8rem',
                color: 'var(--text-muted)',
                marginTop: '0.35rem',
                display: 'flex',
                gap: '1rem',
                flexWrap: 'wrap',
              }}
            >
              <span>Submission ID: <code style={{ color: 'var(--text-secondary)' }}>{submission.id}</code></span>
              <span>Created: {new Date(submission.created_at).toLocaleDateString()}</span>
              <span>Updated: {new Date(submission.updated_at).toLocaleDateString()}</span>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <SubmissionStatusBadge status={submission.status} />
          </div>
        </div>

        {/* FORM OR READ-ONLY VIEW */}
        {isEditable ? (
          <form onSubmit={handleSaveChanges}>
            <div className="form-group">
              <label htmlFor="edit-title" className="form-label">
                Submission Title <span style={{ color: 'var(--status-rejected)' }}>*</span>
              </label>
              <input
                id="edit-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                maxLength={255}
                required
                className="form-input"
              />
            </div>

            <div className="form-group">
              <label htmlFor="edit-description" className="form-label">
                Description / Abstract
              </label>
              <textarea
                id="edit-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={4}
                className="form-input"
                style={{ resize: 'vertical' }}
              />
            </div>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: '1rem',
              }}
            >
              {/* Academic Year */}
              <div className="form-group">
                <label htmlFor="edit-academic-year" className="form-label">
                  Academic Year <span style={{ color: 'var(--status-rejected)' }}>*</span>
                </label>
                <select
                  id="edit-academic-year"
                  value={academicYearId}
                  onChange={(e) => handleAcademicYearChange(e.target.value)}
                  required
                  className="form-input"
                >
                  <option value="">-- Select Academic Year --</option>
                  {academicYears.map((ay) => (
                    <option key={ay.id} value={ay.id}>
                      {ay.name} ({ay.status})
                    </option>
                  ))}
                </select>
              </div>

              {/* Semester */}
              <div className="form-group">
                <label htmlFor="edit-semester" className="form-label">
                  Semester <span style={{ color: 'var(--status-rejected)' }}>*</span>
                </label>
                <select
                  id="edit-semester"
                  value={semesterId}
                  onChange={(e) => setSemesterId(e.target.value)}
                  disabled={!academicYearId}
                  required
                  className="form-input"
                >
                  <option value="">-- Select Semester --</option>
                  {semesters.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
              </div>

              {/* Category */}
              <div className="form-group">
                <label htmlFor="edit-category" className="form-label">
                  Category <span style={{ color: 'var(--status-rejected)' }}>*</span>
                </label>
                <select
                  id="edit-category"
                  value={categoryId}
                  onChange={(e) => setCategoryId(e.target.value)}
                  disabled={!academicYearId}
                  required
                  className="form-input"
                >
                  <option value="">-- Select Category --</option>
                  {categories.map((c) => (
                    <option key={c.category_id} value={c.category_id}>
                      {c.category ? `${c.category.name} (${c.category.code})` : c.category_id}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                marginTop: '1.5rem',
                borderTop: '1px solid var(--border-subtle)',
                paddingTop: '1.25rem',
                flexWrap: 'wrap',
                gap: '1rem',
              }}
            >
              <button
                type="submit"
                disabled={isSaving}
                className="btn btn-secondary"
              >
                {isSaving ? 'Saving...' : '💾 Save Draft Changes'}
              </button>

              <button
                type="button"
                onClick={() => setShowSubmitModal(true)}
                className="btn btn-primary"
                style={{
                  backgroundColor: isRejected ? 'var(--status-approved)' : 'var(--accent-primary)',
                }}
              >
                {isRejected ? '🚀 Edit & Resubmit for Review' : '🚀 Submit for Review'}
              </button>
            </div>
          </form>
        ) : (
          /* READ-ONLY VIEW (PENDING_REVIEW or APPROVED) */
          <div data-testid="read-only-submission-view" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
                Description / Abstract
              </div>
              <div
                style={{
                  padding: '1rem',
                  backgroundColor: 'var(--bg-card)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                  fontSize: '0.9375rem',
                  color: submission.description ? 'var(--text-primary)' : 'var(--text-muted)',
                }}
              >
                {submission.description || 'No description provided.'}
              </div>
            </div>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                gap: '1rem',
              }}
            >
              <div
                style={{
                  padding: '0.875rem 1rem',
                  backgroundColor: 'var(--bg-card)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Academic Session</div>
                <div style={{ fontWeight: '600', marginTop: '0.2rem' }}>
                  {academicYearName || submission.academic_year_id}
                </div>
              </div>

              <div
                style={{
                  padding: '0.875rem 1rem',
                  backgroundColor: 'var(--bg-card)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Semester</div>
                <div style={{ fontWeight: '600', marginTop: '0.2rem' }}>
                  {semesterName || submission.semester_id}
                </div>
              </div>

              <div
                style={{
                  padding: '0.875rem 1rem',
                  backgroundColor: 'var(--bg-card)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Category</div>
                <div style={{ fontWeight: '600', marginTop: '0.2rem' }}>
                  {categoryName || submission.category_id}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* EVIDENCE DOCUMENTS SECTION */}
        <DocumentManager
          submissionId={submission.id}
          documents={documents}
          isEditable={isEditable}
          onDocumentsChange={async () => {
            try {
              const updatedDocs = await api.get<SubmissionDocument[]>(
                `/submissions/${submissionId}/documents`
              );
              setDocuments(updatedDocs || []);
            } catch (err) {
              console.error('Failed to reload documents:', err);
            }
          }}
        />
      </div>

      {/* CONFIRMATION MODAL FOR SUBMITTING FOR REVIEW */}
      {showSubmitModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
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
              id="modal-title"
              style={{
                fontSize: '1.25rem',
                fontWeight: '700',
                color: 'var(--text-primary)',
                marginBottom: '0.75rem',
              }}
            >
              {isRejected ? 'Resubmit for Faculty Review?' : 'Submit for Review?'}
            </h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginBottom: '1.25rem' }}>
              {isRejected
                ? 'Resubmitting will clear the rejection status and place your updated submission back into the faculty review queue. Editing will be locked until review.'
                : 'Once submitted, this submission will enter the review queue and all editing and document attachments will be locked. Please confirm you have attached all required evidence.'}
            </p>

            <div
              style={{
                display: 'flex',
                justifyContent: 'flex-end',
                gap: '0.75rem',
              }}
            >
              <button
                type="button"
                onClick={() => setShowSubmitModal(false)}
                disabled={isSubmittingForReview}
                className="btn btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSubmitForReview}
                disabled={isSubmittingForReview}
                className="btn btn-primary"
              >
                {isSubmittingForReview ? 'Submitting...' : 'Confirm Submission'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function SubmissionDetailPage() {
  return (
    <React.Suspense
      fallback={
        <div style={{ padding: '2rem', maxWidth: '960px', margin: '0 auto' }}>
          <div
            style={{
              height: '200px',
              backgroundColor: 'var(--bg-surface)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--border-subtle)',
            }}
          />
        </div>
      }
    >
      <SubmissionDetailContent />
    </React.Suspense>
  );
}
