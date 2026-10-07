'use client';

import React, { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import {
  Submission,
  AcademicYear,
  Semester,
  AcademicYearCategory,
  Category,
  SubmissionStatus,
} from '@/types';
import { api, ApiClientError } from '@/lib/api';
import { SubmissionStatusBadge } from '@/components/submissions/SubmissionStatusBadge';

export default function StudentSubmissionsPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();
  const router = useRouter();

  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoriesMap, setCategoriesMap] = useState<Record<string, string>>({});
  const [academicYearsMap, setAcademicYearsMap] = useState<Record<string, string>>({});
  const [semestersMap, setSemestersMap] = useState<Record<string, string>>({});

  // Filter state
  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [selectedAcademicYear, setSelectedAcademicYear] = useState<string>('');
  const [selectedSemester, setSelectedSemester] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('');

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 1. Initial Reference Data Fetch
  useEffect(() => {
    if (!isAuthenticated || user?.role !== 'STUDENT') return;

    const loadMetadata = async () => {
      try {
        const [yearsData, catsData] = await Promise.all([
          api.get<AcademicYear[]>('/academic-years'),
          api.get<Category[]>('/categories'),
        ]);

        setAcademicYears(yearsData || []);
        const yearMap: Record<string, string> = {};
        (yearsData || []).forEach((y) => {
          yearMap[y.id] = y.name;
        });
        setAcademicYearsMap(yearMap);

        setCategories(catsData || []);
        const catMap: Record<string, string> = {};
        (catsData || []).forEach((c) => {
          catMap[c.id] = c.name;
        });
        setCategoriesMap(catMap);
      } catch (err: any) {
        // Fallback for filter dropdowns if metadata fails
        console.error('Failed to load filter metadata:', err);
      }
    };

    loadMetadata();
  }, [isAuthenticated, user]);

  // 2. Cascade Semesters & Categories when selectedAcademicYear changes
  useEffect(() => {
    if (!selectedAcademicYear) {
      setSemesters([]);
      setSelectedSemester('');
      return;
    }

    const loadYearDetails = async () => {
      try {
        const [semData, ayCatData] = await Promise.all([
          api.get<Semester[]>(`/academic-years/${selectedAcademicYear}/semesters`),
          api.get<AcademicYearCategory[]>(`/academic-years/${selectedAcademicYear}/categories`),
        ]);

        setSemesters(semData || []);
        const sMap: Record<string, string> = {};
        (semData || []).forEach((s) => {
          sMap[s.id] = `${s.name} (${s.code})`;
        });
        setSemestersMap((prev) => ({ ...prev, ...sMap }));

        if (ayCatData && ayCatData.length > 0) {
          const enabledCats = ayCatData
            .filter((ac) => ac.category)
            .map((ac) => ac.category as Category);
          if (enabledCats.length > 0) {
            setCategories(enabledCats);
          }
        }
      } catch (err) {
        console.error('Error fetching academic year details:', err);
      }
    };

    loadYearDetails();
  }, [selectedAcademicYear]);

  // 3. Fetch Submissions with active filters
  const fetchSubmissions = useCallback(async () => {
    if (!isAuthenticated || user?.role !== 'STUDENT') return;

    setIsLoading(true);
    setError(null);

    const queryParams = new URLSearchParams();
    if (selectedStatus) queryParams.set('status', selectedStatus);
    if (selectedAcademicYear) queryParams.set('academic_year_id', selectedAcademicYear);
    if (selectedSemester) queryParams.set('semester_id', selectedSemester);
    if (selectedCategory) queryParams.set('category_id', selectedCategory);

    const queryString = queryParams.toString();
    const endpoint = `/submissions/me${queryString ? `?${queryString}` : ''}`;

    try {
      const data = await api.get<Submission[]>(endpoint);
      setSubmissions(data || []);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 403) {
          setError('Permission denied: personal submissions are accessible only by student accounts.');
        } else if (err.status === 401) {
          setError('Session expired. Please log in again.');
        } else {
          setError(err.message || 'Failed to load submissions.');
        }
      } else {
        setError('Network error loading submissions. Please check your connection.');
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
  ]);

  useEffect(() => {
    fetchSubmissions();
  }, [fetchSubmissions]);

  // Role validation: Non-STUDENT role guard
  if (!authLoading && user && user.role !== 'STUDENT') {
    return (
      <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
        <div className="alert alert-danger" role="alert">
          <span style={{ fontSize: '1.25rem' }}>🚫</span>
          <div>
            <div style={{ fontWeight: '600', marginBottom: '0.25rem' }}>
              Permission Error (403 Forbidden)
            </div>
            <div>
              Personal submissions management is restricted to student accounts. Your current role is{' '}
              <strong>{user.role}</strong>.
            </div>
          </div>
        </div>
      </div>
    );
  }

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
          <h1
            style={{
              fontSize: '1.75rem',
              fontWeight: '700',
              color: 'var(--text-primary)',
              letterSpacing: '-0.025em',
            }}
          >
            My Submissions
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.25rem' }}>
            Manage, upload evidence, and track verification of your achievements and activities.
          </p>
        </div>

        <Link
          href="/dashboard/submissions/new"
          className="btn btn-primary"
          style={{ textDecoration: 'none' }}
        >
          <span>＋</span>
          <span>Create Submission</span>
        </Link>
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
              htmlFor="filter-status"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Filter by Status
            </label>
            <select
              id="filter-status"
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="form-input"
              style={{ height: '42px', fontSize: '0.875rem' }}
            >
              <option value="">All Statuses</option>
              <option value="DRAFT">Draft</option>
              <option value="PENDING_REVIEW">Pending Review</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>

          {/* Academic Year Filter */}
          <div>
            <label
              htmlFor="filter-academic-year"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Academic Year
            </label>
            <select
              id="filter-academic-year"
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
              htmlFor="filter-semester"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Semester
            </label>
            <select
              id="filter-semester"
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
              {semesters.map((sem) => (
                <option key={sem.id} value={sem.id}>
                  {sem.name} ({sem.code})
                </option>
              ))}
            </select>
          </div>

          {/* Category Filter */}
          <div>
            <label
              htmlFor="filter-category"
              className="form-label"
              style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}
            >
              Category
            </label>
            <select
              id="filter-category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="form-input"
              style={{ height: '42px', fontSize: '0.875rem' }}
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>

          {/* Clear Filters Button */}
          {(selectedStatus || selectedAcademicYear || selectedSemester || selectedCategory) && (
            <div style={{ display: 'flex', alignItems: 'center' }}>
              <button
                type="button"
                onClick={() => {
                  setSelectedStatus('');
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
              onClick={fetchSubmissions}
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
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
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
          data-testid="empty-submissions-state"
          style={{
            padding: '4rem 2rem',
            textAlign: 'center',
            backgroundColor: 'var(--bg-surface)',
            borderRadius: 'var(--radius-lg)',
            border: '1px dashed var(--border-subtle)',
          }}
        >
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>📁</div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: '600', marginBottom: '0.5rem' }}>
            No submissions found
          </h2>
          <p
            style={{
              color: 'var(--text-secondary)',
              fontSize: '0.9rem',
              maxWidth: '450px',
              margin: '0 auto 1.5rem auto',
            }}
          >
            {selectedStatus || selectedAcademicYear || selectedSemester || selectedCategory
              ? 'No submissions match your active filter criteria. Try resetting the filters.'
              : "You haven't created any activity or achievement submissions yet. Start by creating your first draft."}
          </p>
          <Link
            href="/dashboard/submissions/new"
            className="btn btn-primary"
            style={{ textDecoration: 'none' }}
          >
            Create Your First Submission
          </Link>
        </div>
      )}

      {/* SUBMISSION LIST CARDS */}
      {!isLoading && submissions.length > 0 && (
        <div
          data-testid="submissions-list"
          style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
        >
          {submissions.map((sub) => {
            const isRejected = sub.status === 'REJECTED';
            const catName = categoriesMap[sub.category_id] || 'Category';
            const yearName = academicYearsMap[sub.academic_year_id] || 'Academic Year';
            const semName = semestersMap[sub.semester_id] || 'Semester';

            return (
              <div
                key={sub.id}
                data-testid={`submission-card-${sub.id}`}
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  borderRadius: 'var(--radius-lg)',
                  border: isRejected
                    ? '1px solid rgba(239, 68, 68, 0.4)'
                    : '1px solid var(--border-subtle)',
                  padding: '1.25rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.75rem',
                  transition: 'border-color 0.2s ease, transform 0.15s ease',
                }}
              >
                {/* Header row: Title + Status */}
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
                        href={`/dashboard/submissions/${sub.id}`}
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
                    {sub.description && (
                      <p
                        style={{
                          fontSize: '0.875rem',
                          color: 'var(--text-secondary)',
                          marginTop: '0.25rem',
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
                      href={`/dashboard/submissions/${sub.id}`}
                      className="btn btn-secondary"
                      style={{ fontSize: '0.8125rem', padding: '0.4rem 0.85rem' }}
                    >
                      {sub.status === 'DRAFT' || sub.status === 'REJECTED' ? 'Edit & Manage' : 'View Details'}
                    </Link>
                  </div>
                </div>

                {/* Rejection callout if rejected */}
                {isRejected && sub.rejection_reason && (
                  <div
                    data-testid="rejection-reason-callout"
                    style={{
                      padding: '0.75rem 1rem',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'rgba(239, 68, 68, 0.1)',
                      borderLeft: '4px solid var(--status-rejected)',
                      fontSize: '0.875rem',
                    }}
                  >
                    <div
                      style={{
                        fontWeight: '600',
                        color: 'var(--status-rejected)',
                        marginBottom: '0.25rem',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                      }}
                    >
                      <span>✕</span> Reviewer Feedback:
                    </div>
                    <div style={{ color: 'var(--text-primary)' }}>{sub.rejection_reason}</div>
                  </div>
                )}

                {/* Metadata tags & dates */}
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
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    🏷️ <strong>Category:</strong> {catName}
                  </span>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    📅 <strong>Session:</strong> {yearName}
                  </span>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    🎓 <strong>Semester:</strong> {semName}
                  </span>
                  <span>
                    Created: {new Date(sub.created_at).toLocaleDateString()}
                  </span>
                  <span>
                    Updated: {new Date(sub.updated_at).toLocaleDateString()}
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
