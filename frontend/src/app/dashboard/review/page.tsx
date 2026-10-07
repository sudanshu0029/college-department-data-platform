'use client';

import React, { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context/AuthContext';
import {
  Submission,
  AcademicYear,
  Semester,
  Category,
  StudentProfile,
} from '@/types';
import { api, ApiClientError } from '@/lib/api';
import { SubmissionStatusBadge } from '@/components/submissions/SubmissionStatusBadge';

export default function ReviewQueuePage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();

  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoriesMap, setCategoriesMap] = useState<Record<string, string>>({});
  const [academicYearsMap, setAcademicYearsMap] = useState<Record<string, string>>({});
  const [semestersMap, setSemestersMap] = useState<Record<string, string>>({});
  const [studentsMap, setStudentsMap] = useState<Record<string, StudentProfile>>({});

  // Filters
  const [selectedStatus, setSelectedStatus] = useState<string>('PENDING_REVIEW');
  const [selectedAcademicYear, setSelectedAcademicYear] = useState<string>('');
  const [selectedSemester, setSelectedSemester] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('');

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 1. Load Reference Metadata
  useEffect(() => {
    if (!isAuthenticated || !user || !['FACULTY', 'HOD'].includes(user.role)) return;

    const loadMetadata = async () => {
      try {
        const [yearsData, catsData] = await Promise.all([
          api.get<AcademicYear[]>('/academic-years'),
          api.get<Category[]>('/categories'),
        ]);

        setAcademicYears(yearsData || []);
        const yMap: Record<string, string> = {};
        (yearsData || []).forEach((y) => {
          yMap[y.id] = y.name;
        });
        setAcademicYearsMap(yMap);

        setCategories(catsData || []);
        const cMap: Record<string, string> = {};
        (catsData || []).forEach((c) => {
          cMap[c.id] = c.name;
        });
        setCategoriesMap(cMap);
      } catch (err) {
        console.error('Failed to load review queue filter metadata:', err);
      }
    };

    loadMetadata();
  }, [isAuthenticated, user]);

  // 2. Cascade Semesters when Academic Year changes
  useEffect(() => {
    if (!selectedAcademicYear) {
      setSemesters([]);
      setSelectedSemester('');
      return;
    }

    const loadSemesters = async () => {
      try {
        const sData = await api.get<Semester[]>(
          `/academic-years/${selectedAcademicYear}/semesters`
        );
        setSemesters(sData || []);
        const sMap: Record<string, string> = {};
        (sData || []).forEach((s) => {
          sMap[s.id] = `${s.name} (${s.code})`;
        });
        setSemestersMap((prev) => ({ ...prev, ...sMap }));
      } catch (err) {
        console.error('Failed to load semesters:', err);
      }
    };

    loadSemesters();
  }, [selectedAcademicYear]);

  // 3. Fetch Submissions for Review
  const fetchReviewQueue = useCallback(async () => {
    if (!isAuthenticated || !user || !['FACULTY', 'HOD'].includes(user.role)) return;

    setIsLoading(true);
    setError(null);

    const queryParams = new URLSearchParams();
    if (selectedStatus && selectedStatus !== 'ALL') {
      queryParams.set('status', selectedStatus);
    }
    if (selectedAcademicYear) queryParams.set('academic_year_id', selectedAcademicYear);
    if (selectedSemester) queryParams.set('semester_id', selectedSemester);
    if (selectedCategory) queryParams.set('category_id', selectedCategory);

    const qs = queryParams.toString();
    const endpoint = `/submissions/review${qs ? `?${qs}` : ''}`;

    try {
      const data = await api.get<Submission[]>(endpoint);
      setSubmissions(data || []);

      // Fetch student details for any student_ids not yet cached
      const uniqueStudentIds = Array.from(new Set((data || []).map((s) => s.student_id)));
      const missingIds = uniqueStudentIds.filter((id) => !studentsMap[id]);

      if (missingIds.length > 0) {
        const studentPromises = missingIds.map(async (studentId) => {
          try {
            const student = await api.get<StudentProfile>(`/students/${studentId}`);
            return { studentId, student };
          } catch {
            return { studentId, student: null };
          }
        });

        const results = await Promise.all(studentPromises);
        setStudentsMap((prev) => {
          const updated = { ...prev };
          results.forEach(({ studentId, student }) => {
            if (student) updated[studentId] = student;
          });
          return updated;
        });
      }
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 403) {
          setError('Permission denied: Review queue is restricted to department faculty and HOD.');
        } else if (err.status === 401) {
          setError('Session expired. Please log in again.');
        } else {
          setError(err.message || 'Failed to load review queue.');
        }
      } else {
        setError('Network error loading review queue. Please check your connection.');
      }
    } finally {
      setIsLoading(false);
    }
  }, [
    isAuthenticated,
    user,
    selectedStatus,
    selectedAcademicYear,
    selectedSemester,
    selectedCategory,
    studentsMap,
  ]);

  useEffect(() => {
    fetchReviewQueue();
  }, [fetchReviewQueue]);

  // Role validation guard
  if (!authLoading && user && !['FACULTY', 'HOD'].includes(user.role)) {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>🚫</span>
          <div>
            <div style={{ fontWeight: '600', marginBottom: '0.25rem' }}>
              Permission Error (403 Forbidden)
            </div>
            <div>
              Department Review Queue access is restricted to <strong>FACULTY</strong> and{' '}
              <strong>HOD</strong> accounts. Your current role is <strong>{user.role}</strong>.
            </div>
          </div>
        </div>
      </div>
    );
  }

  const pendingCount = submissions.filter((s) => s.status === 'PENDING_REVIEW').length;

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1200px', margin: '0 auto' }}>
      {/* HEADER SECTION */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1.75rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <h1
              style={{
                fontSize: '1.75rem',
                fontWeight: '700',
                color: 'var(--text-primary)',
                letterSpacing: '-0.025em',
              }}
            >
              Department Review Queue
            </h1>
            {selectedStatus === 'PENDING_REVIEW' && pendingCount > 0 && (
              <span
                style={{
                  backgroundColor: 'var(--status-pending-bg)',
                  color: 'var(--status-pending)',
                  border: '1px solid rgba(245, 158, 11, 0.3)',
                  padding: '0.2rem 0.6rem',
                  borderRadius: 'var(--radius-full)',
                  fontSize: '0.8125rem',
                  fontWeight: '600',
                }}
              >
                {pendingCount} Pending
              </span>
            )}
          </div>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.25rem' }}>
            Review, evaluate evidence, and approve or reject submissions from students in your department.
          </p>
        </div>
      </div>

      {/* FILTER CONTROLS */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          padding: '1.25rem',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-subtle)',
          marginBottom: '1.5rem',
        }}
      >
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '1rem',
            alignItems: 'flex-end',
          }}
        >
          {/* Status Filter */}
          <div>
            <label
              htmlFor="filter-review-status"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Review Status
            </label>
            <select
              id="filter-review-status"
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="form-input"
              style={{ height: '42px', fontSize: '0.875rem' }}
            >
              <option value="PENDING_REVIEW">Pending Review</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
              <option value="DRAFT">Draft</option>
              <option value="ALL">All Statuses</option>
            </select>
          </div>

          {/* Academic Year Filter */}
          <div>
            <label
              htmlFor="filter-review-ay"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Academic Year
            </label>
            <select
              id="filter-review-ay"
              value={selectedAcademicYear}
              onChange={(e) => {
                setSelectedAcademicYear(e.target.value);
                setSelectedSemester('');
              }}
              className="form-input"
              style={{ height: '42px', fontSize: '0.875rem' }}
            >
              <option value="">All Academic Years</option>
              {academicYears.map((ay) => (
                <option key={ay.id} value={ay.id}>
                  {ay.name} ({ay.status})
                </option>
              ))}
            </select>
          </div>

          {/* Semester Filter */}
          <div>
            <label
              htmlFor="filter-review-semester"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Semester
            </label>
            <select
              id="filter-review-semester"
              value={selectedSemester}
              onChange={(e) => setSelectedSemester(e.target.value)}
              disabled={!selectedAcademicYear}
              className="form-input"
              style={{
                height: '42px',
                fontSize: '0.875rem',
                opacity: !selectedAcademicYear ? 0.6 : 1,
              }}
            >
              <option value="">All Semesters</option>
              {semesters.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.code})
                </option>
              ))}
            </select>
          </div>

          {/* Category Filter */}
          <div>
            <label
              htmlFor="filter-review-category"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Category
            </label>
            <select
              id="filter-review-category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="form-input"
              style={{ height: '42px', fontSize: '0.875rem' }}
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          {/* Reset Filters */}
          {(selectedStatus !== 'PENDING_REVIEW' ||
            selectedAcademicYear ||
            selectedSemester ||
            selectedCategory) && (
            <div style={{ display: 'flex', alignItems: 'center' }}>
              <button
                type="button"
                onClick={() => {
                  setSelectedStatus('PENDING_REVIEW');
                  setSelectedAcademicYear('');
                  setSelectedSemester('');
                  setSelectedCategory('');
                }}
                className="btn btn-secondary"
                style={{ height: '42px', width: '100%', fontSize: '0.8125rem' }}
              >
                Reset Filters
              </button>
            </div>
          )}
        </div>
      </div>

      {/* ERROR BANNER */}
      {error && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: '1.5rem' }}>
          <span>⚠️</span>
          <div style={{ flex: 1 }}>
            <div>{error}</div>
            <button
              onClick={fetchReviewQueue}
              className="btn btn-secondary"
              style={{ marginTop: '0.5rem', fontSize: '0.75rem', padding: '0.25rem 0.5rem' }}
            >
              Retry
            </button>
          </div>
        </div>
      )}

      {/* LOADING SKELETON */}
      {isLoading && (
        <div
          data-testid="review-queue-loading"
          style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
        >
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              style={{
                height: '110px',
                backgroundColor: 'var(--bg-surface)',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)',
                animation: 'pulse 1.5s ease-in-out infinite',
              }}
            />
          ))}
          <style jsx>{`
            @keyframes pulse {
              0%, 100% { opacity: 0.6; }
              50% { opacity: 0.3; }
            }
          `}</style>
        </div>
      )}

      {/* EMPTY STATE */}
      {!isLoading && !error && submissions.length === 0 && (
        <div
          data-testid="empty-review-queue"
          style={{
            padding: '4rem 2rem',
            textAlign: 'center',
            backgroundColor: 'var(--bg-surface)',
            borderRadius: 'var(--radius-lg)',
            border: '1px dashed var(--border-subtle)',
          }}
        >
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>🎉</div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: '600', marginBottom: '0.5rem' }}>
            {selectedStatus === 'PENDING_REVIEW'
              ? 'No submissions pending review'
              : 'No matching submissions found'}
          </h2>
          <p
            style={{
              color: 'var(--text-secondary)',
              fontSize: '0.9rem',
              maxWidth: '450px',
              margin: '0 auto',
            }}
          >
            {selectedStatus === 'PENDING_REVIEW'
              ? 'All student submissions in your department have been evaluated. Check back later for new student submissions.'
              : 'Try adjusting your status or academic session filters above.'}
          </p>
        </div>
      )}

      {/* SUBMISSIONS LIST */}
      {!isLoading && submissions.length > 0 && (
        <div
          data-testid="review-queue-list"
          style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
        >
          {submissions.map((sub) => {
            const student = studentsMap[sub.student_id];
            const studentDisplayName = student
              ? `${student.first_name} ${student.last_name} (${student.roll_number})`
              : `Student ID: ${sub.student_id.slice(0, 8)}...`;

            const catName = categoriesMap[sub.category_id] || 'Category';
            const yearName = academicYearsMap[sub.academic_year_id] || 'Academic Year';
            const semName = semestersMap[sub.semester_id] || 'Semester';
            const submittedDate = sub.submitted_at || sub.created_at;

            return (
              <div
                key={sub.id}
                data-testid={`review-card-${sub.id}`}
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  borderRadius: 'var(--radius-lg)',
                  border:
                    sub.status === 'PENDING_REVIEW'
                      ? '1px solid rgba(245, 158, 11, 0.4)'
                      : '1px solid var(--border-subtle)',
                  padding: '1.25rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.75rem',
                  transition: 'border-color 0.2s ease, transform 0.15s ease',
                }}
              >
                {/* Header row: Title + Status + Action Button */}
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: '1rem',
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ flex: 1, minWidth: '240px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                      <Link
                        href={`/dashboard/review/${sub.id}`}
                        style={{
                          fontSize: '1.125rem',
                          fontWeight: '600',
                          color: 'var(--text-primary)',
                          textDecoration: 'none',
                        }}
                      >
                        {sub.title}
                      </Link>
                    </div>

                    <div
                      style={{
                        fontSize: '0.8125rem',
                        color: 'var(--accent-primary)',
                        marginTop: '0.25rem',
                        fontWeight: '500',
                      }}
                    >
                      👤 {studentDisplayName}
                    </div>

                    {sub.description && (
                      <p
                        style={{
                          fontSize: '0.875rem',
                          color: 'var(--text-secondary)',
                          marginTop: '0.35rem',
                          display: '-webkit-box',
                          WebkitLineClamp: 2,
                          WebkitBoxOrient: 'vertical',
                          overflow: 'hidden',
                        }}
                      >
                        {sub.description}
                      </p>
                    )}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <SubmissionStatusBadge status={sub.status} />
                    <Link
                      href={`/dashboard/review/${sub.id}`}
                      className="btn btn-primary"
                      style={{
                        fontSize: '0.8125rem',
                        padding: '0.45rem 1rem',
                        backgroundColor:
                          sub.status === 'PENDING_REVIEW'
                            ? 'var(--accent-primary)'
                            : 'var(--bg-card)',
                        borderColor:
                          sub.status === 'PENDING_REVIEW'
                            ? 'transparent'
                            : 'var(--border-subtle)',
                        color: sub.status === 'PENDING_REVIEW' ? '#FFFFFF' : 'var(--text-primary)',
                      }}
                    >
                      {sub.status === 'PENDING_REVIEW' ? 'Review & Decide →' : 'View Details'}
                    </Link>
                  </div>
                </div>

                {/* Rejection notice if viewing rejected */}
                {sub.status === 'REJECTED' && sub.rejection_reason && (
                  <div
                    style={{
                      padding: '0.625rem 0.875rem',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'rgba(239, 68, 68, 0.1)',
                      borderLeft: '3px solid var(--status-rejected)',
                      fontSize: '0.8125rem',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    <strong style={{ color: 'var(--status-rejected)' }}>Rejection Reason:</strong>{' '}
                    {sub.rejection_reason}
                  </div>
                )}

                {/* Metadata tags */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '1.25rem',
                    flexWrap: 'wrap',
                    fontSize: '0.75rem',
                    color: 'var(--text-muted)',
                    borderTop: '1px solid var(--border-subtle)',
                    paddingTop: '0.75rem',
                  }}
                >
                  <span>
                    🏷️ <strong>Category:</strong> {catName}
                  </span>
                  <span>
                    📅 <strong>Session:</strong> {yearName}
                  </span>
                  <span>
                    🎓 <strong>Semester:</strong> {semName}
                  </span>
                  <span>
                    Submitted: {new Date(submittedDate).toLocaleDateString()}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
