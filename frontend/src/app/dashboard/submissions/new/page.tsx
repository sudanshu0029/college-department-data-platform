'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import {
  AcademicYear,
  Semester,
  AcademicYearCategory,
  Submission,
  SubmissionCreateRequest,
} from '@/types';
import { api, ApiClientError } from '@/lib/api';

export default function CreateSubmissionPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();
  const router = useRouter();

  // Form input state
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [academicYearId, setAcademicYearId] = useState('');
  const [semesterId, setSemesterId] = useState('');
  const [categoryId, setCategoryId] = useState('');

  // Cascading options state
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [categories, setCategories] = useState<AcademicYearCategory[]>([]);

  // UI state
  const [loadingMetadata, setLoadingMetadata] = useState(true);
  const [loadingCascade, setLoadingCascade] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});

  // 1. Initial Load: Fetch Available Academic Years
  useEffect(() => {
    if (!isAuthenticated || user?.role !== 'STUDENT') return;

    const fetchAcademicYears = async () => {
      setLoadingMetadata(true);
      try {
        const years = await api.get<AcademicYear[]>('/academic-years');
        // Filter to non-archived academic years if possible, or all visible
        setAcademicYears(years || []);
      } catch (err: any) {
        setErrorMessage('Failed to load academic sessions. Please refresh or try again later.');
      } finally {
        setLoadingMetadata(false);
      }
    };

    fetchAcademicYears();
  }, [isAuthenticated, user]);

  // 2. Cascade: When academicYearId changes, fetch valid Semesters and enabled Categories
  useEffect(() => {
    if (!academicYearId) {
      setSemesters([]);
      setCategories([]);
      setSemesterId('');
      setCategoryId('');
      return;
    }

    const fetchYearDetails = async () => {
      setLoadingCascade(true);
      setSemesterId('');
      setCategoryId('');
      try {
        const [semList, catList] = await Promise.all([
          api.get<Semester[]>(`/academic-years/${academicYearId}/semesters`),
          api.get<AcademicYearCategory[]>(`/academic-years/${academicYearId}/categories`),
        ]);

        setSemesters(semList || []);
        // Only enabled categories are valid
        setCategories((catList || []).filter((c) => c.is_enabled));
      } catch (err: any) {
        setErrorMessage('Failed to load semesters or categories for selected academic year.');
      } finally {
        setLoadingCascade(false);
      }
    };

    fetchYearDetails();
  }, [academicYearId]);

  // Role Guard
  if (!authLoading && user && user.role !== 'STUDENT') {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>🚫</span>
          <div>
            <div style={{ fontWeight: '600' }}>Permission Denied (403)</div>
            <div>Only student accounts may create achievement submissions.</div>
          </div>
        </div>
      </div>
    );
  }

  // Client-side validation
  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    const cleanTitle = title.trim();
    if (!cleanTitle) {
      errors.title = 'Title is required and cannot be blank.';
    } else if (cleanTitle.length > 255) {
      errors.title = 'Title cannot exceed 255 characters.';
    }

    if (!academicYearId) {
      errors.academic_year_id = 'Please select an academic year.';
    }
    if (!semesterId) {
      errors.semester_id = 'Please select a semester.';
    }
    if (!categoryId) {
      errors.category_id = 'Please select an achievement category.';
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!validateForm()) {
      return;
    }

    setIsSubmitting(true);

    const payload: SubmissionCreateRequest = {
      title: title.trim(),
      description: description.trim() || null,
      academic_year_id: academicYearId,
      semester_id: semesterId,
      category_id: categoryId,
    };

    try {
      const createdSubmission = await api.post<Submission>('/submissions', payload);
      // Success feedback and redirect to edit/detail page where student can upload documents and explicitly submit
      router.push(`/dashboard/submissions/${createdSubmission.id}?created=true`);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 422) {
          setErrorMessage(err.message || 'Validation failed. Please verify that all fields are correct.');
        } else if (err.status === 409) {
          setErrorMessage('A conflicting submission already exists.');
        } else if (err.status === 403) {
          setErrorMessage('Permission denied: You cannot create a submission for this department/year.');
        } else {
          setErrorMessage(err.message || 'Failed to create submission.');
        }
      } else {
        setErrorMessage('An unexpected network error occurred. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div style={{ padding: '1.5rem', maxWidth: '800px', margin: '0 auto' }}>
      {/* NAVIGATION BREADCRUMB */}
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

      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          padding: '2rem',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-subtle)',
          boxShadow: 'var(--shadow-md)',
        }}
      >
        <div style={{ marginBottom: '1.75rem' }}>
          <h1
            style={{
              fontSize: '1.5rem',
              fontWeight: '700',
              color: 'var(--text-primary)',
              letterSpacing: '-0.025em',
            }}
          >
            Create New Submission Draft
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.35rem' }}>
            This will initialize your submission in <strong>DRAFT</strong> status. You can attach evidence
            documents and review everything before submitting for faculty review.
          </p>
        </div>

        {errorMessage && (
          <div className="alert alert-danger" role="alert" style={{ marginBottom: '1.5rem' }}>
            <span>⚠️</span>
            <div>{errorMessage}</div>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          {/* TITLE */}
          <div className="form-group">
            <label htmlFor="submission-title" className="form-label">
              Submission Title <span style={{ color: 'var(--status-rejected)' }}>*</span>
            </label>
            <input
              id="submission-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., First Prize in National Hackathon 2026"
              maxLength={255}
              required
              className="form-input"
              aria-invalid={!!validationErrors.title}
              aria-describedby={validationErrors.title ? 'title-error' : undefined}
            />
            {validationErrors.title && (
              <div
                id="title-error"
                style={{ color: 'var(--status-rejected)', fontSize: '0.75rem', marginTop: '0.35rem' }}
              >
                {validationErrors.title}
              </div>
            )}
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
              {title.length}/255 characters
            </div>
          </div>

          {/* DESCRIPTION */}
          <div className="form-group">
            <label htmlFor="submission-description" className="form-label">
              Description / Abstract (Optional)
            </label>
            <textarea
              id="submission-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Provide context, event details, problem statement, or any relevant achievements..."
              rows={4}
              className="form-input"
              style={{ resize: 'vertical' }}
            />
          </div>

          {/* CASCADING SELECTIONS: ACADEMIC YEAR */}
          <div className="form-group">
            <label htmlFor="submission-academic-year" className="form-label">
              Academic Year <span style={{ color: 'var(--status-rejected)' }}>*</span>
            </label>
            <select
              id="submission-academic-year"
              value={academicYearId}
              onChange={(e) => setAcademicYearId(e.target.value)}
              disabled={loadingMetadata}
              required
              className="form-input"
              aria-invalid={!!validationErrors.academic_year_id}
            >
              <option value="">-- Select Academic Year --</option>
              {academicYears.map((ay) => (
                <option key={ay.id} value={ay.id}>
                  {ay.name} ({ay.status})
                </option>
              ))}
            </select>
            {validationErrors.academic_year_id && (
              <div style={{ color: 'var(--status-rejected)', fontSize: '0.75rem', marginTop: '0.35rem' }}>
                {validationErrors.academic_year_id}
              </div>
            )}
          </div>

          {/* CASCADING SELECTIONS: SEMESTER */}
          <div className="form-group">
            <label htmlFor="submission-semester" className="form-label">
              Semester <span style={{ color: 'var(--status-rejected)' }}>*</span>
            </label>
            <select
              id="submission-semester"
              value={semesterId}
              onChange={(e) => setSemesterId(e.target.value)}
              disabled={!academicYearId || loadingCascade}
              required
              className="form-input"
              style={{ opacity: !academicYearId ? 0.6 : 1 }}
              aria-invalid={!!validationErrors.semester_id}
            >
              <option value="">
                {!academicYearId
                  ? '-- Select Academic Year First --'
                  : loadingCascade
                  ? 'Loading semesters...'
                  : '-- Select Semester --'}
              </option>
              {semesters.map((sem) => (
                <option key={sem.id} value={sem.id}>
                  {sem.name} ({sem.code})
                </option>
              ))}
            </select>
            {validationErrors.semester_id && (
              <div style={{ color: 'var(--status-rejected)', fontSize: '0.75rem', marginTop: '0.35rem' }}>
                {validationErrors.semester_id}
              </div>
            )}
          </div>

          {/* CASCADING SELECTIONS: CATEGORY */}
          <div className="form-group">
            <label htmlFor="submission-category" className="form-label">
              Category <span style={{ color: 'var(--status-rejected)' }}>*</span>
            </label>
            <select
              id="submission-category"
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              disabled={!academicYearId || loadingCascade}
              required
              className="form-input"
              style={{ opacity: !academicYearId ? 0.6 : 1 }}
              aria-invalid={!!validationErrors.category_id}
            >
              <option value="">
                {!academicYearId
                  ? '-- Select Academic Year First --'
                  : loadingCascade
                  ? 'Loading categories...'
                  : '-- Select Category --'}
              </option>
              {categories.map((ac) => {
                const cat = ac.category;
                return (
                  <option key={ac.category_id} value={ac.category_id}>
                    {cat ? `${cat.name} (${cat.code})` : ac.category_id}
                  </option>
                );
              })}
            </select>
            {validationErrors.category_id && (
              <div style={{ color: 'var(--status-rejected)', fontSize: '0.75rem', marginTop: '0.35rem' }}>
                {validationErrors.category_id}
              </div>
            )}
          </div>

          {/* ACTION BUTTONS */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              gap: '1rem',
              marginTop: '2rem',
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '1.25rem',
            }}
          >
            <Link
              href="/dashboard/submissions"
              className="btn btn-secondary"
              style={{ textDecoration: 'none' }}
            >
              Cancel
            </Link>

            <button
              type="submit"
              disabled={isSubmitting || loadingMetadata}
              className="btn btn-primary"
            >
              {isSubmitting ? (
                <>
                  <span
                    style={{
                      width: '14px',
                      height: '14px',
                      border: '2px solid #FFFFFF',
                      borderTopColor: 'transparent',
                      borderRadius: '50%',
                      animation: 'spin 1s linear infinite',
                      display: 'inline-block',
                      marginRight: '0.5rem',
                    }}
                  />
                  Creating Draft...
                </>
              ) : (
                'Create Draft & Continue'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
