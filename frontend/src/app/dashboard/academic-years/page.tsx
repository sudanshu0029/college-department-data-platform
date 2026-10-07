'use client';

import React, { Suspense, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  AcademicYear,
  AcademicYearCategory,
  AcademicYearStatus,
  Category,
  Semester,
  SemesterStatus,
} from '@/types';

function AcademicYearsContent() {
  const { user } = useAuth();

  // Academic Years state
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [currentActiveYear, setCurrentActiveYear] = useState<AcademicYear | null>(null);
  const [selectedYear, setSelectedYear] = useState<AcademicYear | null>(null);

  // Detail state for selected year
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [yearCategories, setYearCategories] = useState<AcademicYearCategory[]>([]);
  const [globalCategories, setGlobalCategories] = useState<Category[]>([]);
  const [categoryToggleState, setCategoryToggleState] = useState<Record<string, boolean>>({});

  // Loading and action states
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isLoadingDetail, setIsLoadingDetail] = useState<boolean>(false);
  const [isCreatingNext, setIsCreatingNext] = useState<boolean>(false);
  const [isSavingCategories, setIsSavingCategories] = useState<boolean>(false);
  const [isUpdatingSemesterId, setIsUpdatingSemesterId] = useState<string | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState<boolean>(false);

  // Modals & Feedback
  const [showCreateNextModal, setShowCreateNextModal] = useState<boolean>(false);
  const [showActivateModal, setShowActivateModal] = useState<boolean>(false);
  const [showArchiveModal, setShowArchiveModal] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // -------------------------------------------------------------
  // Data Fetching
  // -------------------------------------------------------------
  const loadInitialData = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // 1. Fetch academic years and global categories in parallel
      const [yearsRes, currentRes, catsRes] = await Promise.allSettled([
        api.get<AcademicYear[]>('/academic-years'),
        api.get<AcademicYear>('/academic-years/current'),
        api.get<Category[]>('/categories?active_only=false'),
      ]);

      let loadedYears: AcademicYear[] = [];
      if (yearsRes.status === 'fulfilled') {
        loadedYears = yearsRes.value;
        setAcademicYears(loadedYears);
      } else {
        const err = yearsRes.reason as ApiClientError;
        throw new Error(err.message || 'Failed to load academic years.');
      }

      let activeYear: AcademicYear | null = null;
      if (currentRes.status === 'fulfilled') {
        activeYear = currentRes.value;
        setCurrentActiveYear(activeYear);
      } else {
        // 404 is normal if no year is ACTIVE yet
        setCurrentActiveYear(null);
      }

      if (catsRes.status === 'fulfilled') {
        setGlobalCategories(catsRes.value);
      }

      // Default selection: currently active year if available, else first year
      if (loadedYears.length > 0) {
        const defaultSelected = activeYear || loadedYears[0];
        setSelectedYear(defaultSelected);
      } else {
        setSelectedYear(null);
      }
    } catch (err: any) {
      setError(err?.message || 'An error occurred while loading academic year configuration.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user?.role === 'HOD') {
      loadInitialData();
    }
  }, [user, loadInitialData]);

  // Load details whenever selectedYear changes
  const loadYearDetails = useCallback(async (yearId: string) => {
    setIsLoadingDetail(true);
    try {
      const [semestersRes, yearCatsRes] = await Promise.all([
        api.get<Semester[]>(`/academic-years/${yearId}/semesters`),
        api.get<AcademicYearCategory[]>(`/academic-years/${yearId}/categories`),
      ]);

      setSemesters(semestersRes);
      setYearCategories(yearCatsRes);

      // Initialize toggle state map
      const initialMap: Record<string, boolean> = {};
      yearCatsRes.forEach((yc) => {
        initialMap[yc.category_id] = yc.is_enabled;
      });
      setCategoryToggleState(initialMap);
    } catch (err: any) {
      setError(err?.message || 'Failed to load details for the selected academic year.');
    } finally {
      setIsLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    if (selectedYear) {
      loadYearDetails(selectedYear.id);
    } else {
      setSemesters([]);
      setYearCategories([]);
      setCategoryToggleState({});
    }
  }, [selectedYear, loadYearDetails]);

  // -------------------------------------------------------------
  // Actions: Create Next Academic Year
  // -------------------------------------------------------------
  const handleCreateNextYear = async () => {
    if (!selectedYear) return;
    setIsCreatingNext(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const createdYear = await api.post<AcademicYear>(
        `/academic-years/${selectedYear.id}/create-next`
      );

      setSuccessMessage(
        `Academic year '${createdYear.name}' and its Odd/Even semesters provisioned successfully.`
      );
      setShowCreateNextModal(false);

      // Refresh list and select the newly created year
      const updatedYears = await api.get<AcademicYear[]>('/academic-years');
      setAcademicYears(updatedYears);
      const found = updatedYears.find((y) => y.id === createdYear.id) || updatedYears[0];
      setSelectedYear(found);
    } catch (err: any) {
      if (err?.status === 409) {
        setError(err.message || 'The next academic year already exists for this department.');
      } else if (err?.status === 423) {
        setError('Academic year is locked and cannot be cloned.');
      } else {
        setError(err?.message || 'Failed to create next academic year.');
      }
    } finally {
      setIsCreatingNext(false);
    }
  };

  // -------------------------------------------------------------
  // Actions: Status Lifecycle Transitions (DRAFT -> ACTIVE, ACTIVE -> ARCHIVED)
  // -------------------------------------------------------------
  const handleTransitionStatus = async (targetStatus: AcademicYearStatus) => {
    if (!selectedYear) return;
    setIsUpdatingStatus(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const updated = await api.patch<AcademicYear>(
        `/academic-years/${selectedYear.id}/status`,
        { status: targetStatus }
      );

      setSuccessMessage(
        `Academic year '${updated.name}' transitioned to ${targetStatus} status.`
      );
      setShowActivateModal(false);
      setShowArchiveModal(false);

      // Refresh years list
      const updatedYears = await api.get<AcademicYear[]>('/academic-years');
      setAcademicYears(updatedYears);
      setSelectedYear(updated);

      if (targetStatus === 'ACTIVE') {
        setCurrentActiveYear(updated);
      } else if (targetStatus === 'ARCHIVED' && currentActiveYear?.id === updated.id) {
        setCurrentActiveYear(null);
      }
    } catch (err: any) {
      if (err?.status === 423) {
        setError('This academic year is ARCHIVED and immutable (HTTP 423 Locked).');
      } else if (err?.status === 409) {
        setError(err.message || 'Status transition conflict: verify active year constraints.');
      } else {
        setError(err?.message || 'Failed to update academic year status.');
      }
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  // -------------------------------------------------------------
  // Actions: Semester Lifecycle Transition (UPCOMING -> ACTIVE -> CLOSED)
  // -------------------------------------------------------------
  const handleUpdateSemesterStatus = async (
    semesterId: string,
    targetStatus: SemesterStatus
  ) => {
    if (selectedYear?.status === 'ARCHIVED') {
      setError('Cannot modify semesters: Academic year is ARCHIVED and read-only.');
      return;
    }

    setIsUpdatingSemesterId(semesterId);
    setError(null);
    setSuccessMessage(null);

    try {
      const updated = await api.patch<Semester>(`/semesters/${semesterId}`, {
        status: targetStatus,
      });

      setSuccessMessage(
        `Semester '${updated.name}' transitioned to ${targetStatus}.`
      );

      // Refresh semester list
      setSemesters((prev) =>
        prev.map((s) => (s.id === semesterId ? updated : s))
      );
    } catch (err: any) {
      if (err?.status === 423) {
        setError('Parent academic year is ARCHIVED and immutable (HTTP 423 Locked).');
      } else if (err?.status === 409) {
        setError(err.message || 'Cannot modify or reopen a closed semester.');
      } else {
        setError(err?.message || 'Failed to update semester status.');
      }
    } finally {
      setIsUpdatingSemesterId(null);
    }
  };

  // -------------------------------------------------------------
  // Actions: Category Configuration Save
  // -------------------------------------------------------------
  const handleToggleCategory = (categoryId: string) => {
    if (selectedYear?.status === 'ARCHIVED') return;
    setCategoryToggleState((prev) => ({
      ...prev,
      [categoryId]: !prev[categoryId],
    }));
  };

  const handleSaveCategories = async () => {
    if (!selectedYear) return;
    if (selectedYear.status === 'ARCHIVED') {
      setError('This academic year is ARCHIVED and category configuration cannot be modified.');
      return;
    }

    setIsSavingCategories(true);
    setError(null);
    setSuccessMessage(null);

    // Build payload: list of { category_id, is_enabled }
    const payloadItems = globalCategories.map((cat) => ({
      category_id: cat.id,
      is_enabled: !!categoryToggleState[cat.id],
    }));

    try {
      const updated = await api.put<AcademicYearCategory[]>(
        `/academic-years/${selectedYear.id}/categories`,
        { categories: payloadItems }
      );

      setYearCategories(updated);
      setSuccessMessage('Category configuration saved successfully.');
    } catch (err: any) {
      if (err?.status === 423) {
        setError('Academic year is ARCHIVED and immutable (HTTP 423 Locked).');
      } else {
        setError(err?.message || 'Failed to save category configuration.');
      }
    } finally {
      setIsSavingCategories(false);
    }
  };

  // -------------------------------------------------------------
  // Helpers
  // -------------------------------------------------------------
  const getStatusBadgeStyle = (status: string) => {
    switch (status) {
      case 'ACTIVE':
        return {
          backgroundColor: 'rgba(16, 185, 129, 0.15)',
          color: '#10B981',
          border: '1px solid rgba(16, 185, 129, 0.3)',
        };
      case 'ARCHIVED':
        return {
          backgroundColor: 'rgba(245, 158, 11, 0.15)',
          color: '#F59E0B',
          border: '1px solid rgba(245, 158, 11, 0.3)',
        };
      case 'DRAFT':
      default:
        return {
          backgroundColor: 'rgba(148, 163, 184, 0.15)',
          color: '#94A3B8',
          border: '1px solid rgba(148, 163, 184, 0.3)',
        };
    }
  };

  const getSemesterStatusBadgeStyle = (status: string) => {
    switch (status) {
      case 'ACTIVE':
        return {
          backgroundColor: 'rgba(16, 185, 129, 0.15)',
          color: '#10B981',
          border: '1px solid rgba(16, 185, 129, 0.3)',
        };
      case 'CLOSED':
        return {
          backgroundColor: 'rgba(239, 68, 68, 0.15)',
          color: '#EF4444',
          border: '1px solid rgba(239, 68, 68, 0.3)',
        };
      case 'UPCOMING':
      default:
        return {
          backgroundColor: 'rgba(59, 130, 246, 0.15)',
          color: '#3B82F6',
          border: '1px solid rgba(59, 130, 246, 0.3)',
        };
    }
  };

  // -------------------------------------------------------------
  // Role Protection Notice
  // -------------------------------------------------------------
  if (user && user.role !== 'HOD') {
    return (
      <div style={{ maxWidth: '800px', margin: '3rem auto', padding: '0 1rem' }}>
        <div
          role="alert"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-subtle)',
            borderRadius: 'var(--radius-lg)',
            padding: '2.5rem',
            textAlign: 'center',
          }}
        >
          <span style={{ fontSize: '3rem', display: 'block', marginBottom: '1rem' }}>🔒</span>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>
            Access Restricted
          </h2>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.95rem' }}>
            Academic Year and Semester configuration is strictly restricted to Department Heads (HOD). Your current role ({user.role}) is not authorized to access departmental lifecycle controls.
          </p>
          <Link
            href="/dashboard"
            style={{
              display: 'inline-flex',
              padding: '0.625rem 1.25rem',
              backgroundColor: 'var(--accent-primary)',
              color: '#FFFFFF',
              borderRadius: 'var(--radius-md)',
              fontWeight: 600,
              textDecoration: 'none',
            }}
          >
            Return to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  // -------------------------------------------------------------
  // Main Render
  // -------------------------------------------------------------
  const isArchived = selectedYear?.status === 'ARCHIVED';

  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', paddingBottom: '3rem' }}>
      {/* PAGE HEADER */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          marginBottom: '2rem',
        }}
      >
        <div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.35rem' }}>
            Academic Year & Semester Configuration
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.925rem' }}>
            Manage departmental academic cycles, semester timelines, and achievement category eligibility.
          </p>
        </div>

        {selectedYear && (
          <button
            onClick={() => setShowCreateNextModal(true)}
            disabled={isCreatingNext}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.625rem 1.25rem',
              backgroundColor: 'var(--accent-primary)',
              color: '#FFFFFF',
              borderRadius: 'var(--radius-md)',
              fontWeight: 600,
              border: 'none',
              cursor: isCreatingNext ? 'not-allowed' : 'pointer',
              opacity: isCreatingNext ? 0.7 : 1,
              transition: 'background-color 0.2s',
            }}
          >
            <span>➕</span>
            <span>{isCreatingNext ? 'Creating...' : 'Create Next Academic Year'}</span>
          </button>
        )}
      </div>

      {/* FEEDBACK ALERTS */}
      {error && (
        <div
          role="alert"
          style={{
            backgroundColor: 'rgba(239, 68, 68, 0.1)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ color: '#EF4444', fontSize: '1.25rem' }}>⚠️</span>
            <span style={{ color: '#EF4444', fontSize: '0.9rem', fontWeight: 500 }}>{error}</span>
          </div>
          <button
            onClick={loadInitialData}
            style={{
              padding: '0.4rem 0.8rem',
              backgroundColor: '#EF4444',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.8rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Retry
          </button>
        </div>
      )}

      {successMessage && (
        <div
          role="status"
          style={{
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            border: '1px solid rgba(16, 185, 129, 0.3)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ color: '#10B981', fontSize: '1.25rem' }}>✓</span>
            <span style={{ color: '#10B981', fontSize: '0.9rem', fontWeight: 500 }}>
              {successMessage}
            </span>
          </div>
          <button
            onClick={() => setSuccessMessage(null)}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#10B981',
              cursor: 'pointer',
              fontSize: '1rem',
            }}
          >
            ✕
          </button>
        </div>
      )}

      {/* CURRENT ACTIVE YEAR OVERVIEW CARD */}
      {currentActiveYear ? (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-subtle)',
            borderRadius: 'var(--radius-lg)',
            padding: '1.25rem 1.5rem',
            marginBottom: '2rem',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1.5rem',
            borderLeft: '4px solid #10B981',
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.25rem' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#10B981' }}>
                Current Active Year
              </span>
              <span
                style={{
                  ...getStatusBadgeStyle('ACTIVE'),
                  padding: '0.15rem 0.5rem',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.7rem',
                  fontWeight: 700,
                }}
              >
                ACTIVE
              </span>
            </div>
            <h2 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
              {currentActiveYear.name}
            </h2>
            <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
              Session Timeline: {new Date(currentActiveYear.start_date).toLocaleDateString()} — {new Date(currentActiveYear.end_date).toLocaleDateString()}
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
            <div style={{ textAlign: 'right' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Status</span>
              <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#10B981' }}>
                Accepting Submissions
              </div>
            </div>
            {selectedYear?.id !== currentActiveYear.id && (
              <button
                onClick={() => setSelectedYear(currentActiveYear)}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontWeight: 600,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                }}
              >
                View Details
              </button>
            )}
          </div>
        </div>
      ) : (
        <div
          style={{
            backgroundColor: 'rgba(245, 158, 11, 0.08)',
            border: '1px solid rgba(245, 158, 11, 0.25)',
            borderRadius: 'var(--radius-lg)',
            padding: '1.25rem 1.5rem',
            marginBottom: '2rem',
            display: 'flex',
            alignItems: 'center',
            gap: '1rem',
          }}
        >
          <span style={{ fontSize: '1.5rem' }}>⚡</span>
          <div>
            <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#F59E0B' }}>
              No Active Academic Year
            </div>
            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              Your department does not currently have an ACTIVE academic year. Activate an existing DRAFT year or create a new cycle to permit student submissions.
            </div>
          </div>
        </div>
      )}

      {/* LOADING STATE SKELETON */}
      {isLoading ? (
        <div style={{ display: 'grid', gridTemplateColumns: '300px 1fr', gap: '1.5rem' }}>
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderRadius: 'var(--radius-lg)',
              height: '350px',
              border: '1px solid var(--border-subtle)',
              padding: '1.5rem',
            }}
          >
            <div style={{ height: '24px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '4px', marginBottom: '1rem' }} />
            <div style={{ height: '60px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '8px', marginBottom: '0.75rem' }} />
            <div style={{ height: '60px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '8px', marginBottom: '0.75rem' }} />
          </div>
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderRadius: 'var(--radius-lg)',
              height: '350px',
              border: '1px solid var(--border-subtle)',
              padding: '1.5rem',
            }}
          >
            <div style={{ height: '28px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '4px', width: '40%', marginBottom: '1.5rem' }} />
            <div style={{ height: '120px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '8px', marginBottom: '1rem' }} />
            <div style={{ height: '120px', backgroundColor: 'var(--bg-surface-elevated)', borderRadius: '8px' }} />
          </div>
        </div>
      ) : academicYears.length === 0 ? (
        /* EMPTY STATE */
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-subtle)',
            borderRadius: 'var(--radius-lg)',
            padding: '3rem',
            textAlign: 'center',
          }}
        >
          <span style={{ fontSize: '3rem', display: 'block', marginBottom: '1rem' }}>📅</span>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>
            No Academic Years Configured
          </h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', maxWidth: '480px', margin: '0 auto 1.5rem auto' }}>
            No academic cycles have been provisioned for your department yet.
          </p>
        </div>
      ) : (
        /* MAIN SPLIT VIEW: ACADEMIC YEARS LIST + SELECTED DETAIL */
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(280px, 320px) 1fr',
            gap: '1.5rem',
            alignItems: 'start',
          }}
        >
          {/* LEFT: ACADEMIC YEARS SIDEBAR LIST */}
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              padding: '1.25rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
              <h2 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                Academic Years ({academicYears.length})
              </h2>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {academicYears.map((ay) => {
                const isSelected = selectedYear?.id === ay.id;
                const statusStyle = getStatusBadgeStyle(ay.status);

                return (
                  <button
                    key={ay.id}
                    onClick={() => setSelectedYear(ay)}
                    style={{
                      display: 'block',
                      width: '100%',
                      textAlign: 'left',
                      padding: '1rem',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: isSelected
                        ? 'var(--bg-surface-elevated)'
                        : 'transparent',
                      border: isSelected
                        ? '2px solid var(--accent-primary)'
                        : '1px solid var(--border-subtle)',
                      cursor: 'pointer',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                        {ay.name}
                      </span>
                      <span
                        style={{
                          ...statusStyle,
                          padding: '0.15rem 0.45rem',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: '0.65rem',
                          fontWeight: 700,
                          textTransform: 'uppercase',
                        }}
                      >
                        {ay.status}
                      </span>
                    </div>

                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {new Date(ay.start_date).toLocaleDateString()} — {new Date(ay.end_date).toLocaleDateString()}
                    </div>

                    {ay.id === currentActiveYear?.id && (
                      <div
                        style={{
                          marginTop: '0.5rem',
                          fontSize: '0.7rem',
                          color: '#10B981',
                          fontWeight: 600,
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                        }}
                      >
                        ● Department Active Year
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* RIGHT: SELECTED ACADEMIC YEAR CONFIGURATION PANEL */}
          {selectedYear && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
              {/* ARCHIVED READ-ONLY IMMUTABLE BANNER */}
              {isArchived && (
                <div
                  role="alert"
                  style={{
                    backgroundColor: 'rgba(245, 158, 11, 0.12)',
                    border: '1px solid rgba(245, 158, 11, 0.35)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1rem 1.25rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.75rem',
                  }}
                >
                  <span style={{ fontSize: '1.5rem' }}>🔒</span>
                  <div>
                    <div style={{ fontWeight: 700, color: '#F59E0B', fontSize: '0.95rem' }}>
                      Archived & Read-Only Academic Year
                    </div>
                    <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                      This academic year is archived and its configuration is read-only. Semesters, categories, and attributes cannot be modified.
                    </div>
                  </div>
                </div>
              )}

              {/* OVERVIEW & LIFECYCLE CONTROLS */}
              <div
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '1rem',
                    borderBottom: '1px solid var(--border-subtle)',
                    paddingBottom: '1.25rem',
                    marginBottom: '1.25rem',
                  }}
                >
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                      <h2 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                        {selectedYear.name}
                      </h2>
                      <span
                        style={{
                          ...getStatusBadgeStyle(selectedYear.status),
                          padding: '0.2rem 0.6rem',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: '0.75rem',
                          fontWeight: 700,
                        }}
                      >
                        {selectedYear.status}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
                      Duration: {new Date(selectedYear.start_date).toLocaleDateString()} to {new Date(selectedYear.end_date).toLocaleDateString()}
                    </div>
                  </div>

                  {/* Lifecycle status transition controls */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    {selectedYear.status === 'DRAFT' && (
                      <button
                        onClick={() => setShowActivateModal(true)}
                        disabled={isUpdatingStatus}
                        style={{
                          padding: '0.5rem 1rem',
                          backgroundColor: '#10B981',
                          color: '#FFFFFF',
                          border: 'none',
                          borderRadius: 'var(--radius-md)',
                          fontWeight: 600,
                          fontSize: '0.85rem',
                          cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                        }}
                      >
                        Activate Academic Year
                      </button>
                    )}

                    {selectedYear.status === 'ACTIVE' && (
                      <button
                        onClick={() => setShowArchiveModal(true)}
                        disabled={isUpdatingStatus}
                        style={{
                          padding: '0.5rem 1rem',
                          backgroundColor: 'rgba(245, 158, 11, 0.2)',
                          color: '#F59E0B',
                          border: '1px solid rgba(245, 158, 11, 0.4)',
                          borderRadius: 'var(--radius-md)',
                          fontWeight: 600,
                          fontSize: '0.85rem',
                          cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                        }}
                      >
                        Archive Academic Year
                      </button>
                    )}
                  </div>
                </div>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                    gap: '1rem',
                    fontSize: '0.875rem',
                  }}
                >
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Created At:</span>{' '}
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>
                      {new Date(selectedYear.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Last Updated:</span>{' '}
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>
                      {new Date(selectedYear.updated_at).toLocaleString()}
                    </span>
                  </div>
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Configured Semesters:</span>{' '}
                    <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>
                      {semesters.length}
                    </span>
                  </div>
                </div>
              </div>

              {/* SEMESTERS CONFIGURATION */}
              <div
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
                  <div>
                    <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                      Semesters ({semesters.length})
                    </h3>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '0.2rem 0 0 0' }}>
                      Lifecycle state machine: UPCOMING → ACTIVE → CLOSED.
                    </p>
                  </div>
                </div>

                {isLoadingDetail ? (
                  <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                    Loading semester schedules...
                  </div>
                ) : semesters.length === 0 ? (
                  <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                    No semesters provisioned for this academic year.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                    {semesters.map((sem) => {
                      const semStatusStyle = getSemesterStatusBadgeStyle(sem.status);
                      const isUpdatingThisSem = isUpdatingSemesterId === sem.id;

                      return (
                        <div
                          key={sem.id}
                          style={{
                            border: '1px solid var(--border-subtle)',
                            borderRadius: 'var(--radius-md)',
                            padding: '1rem 1.25rem',
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: '1rem',
                            backgroundColor: 'var(--bg-surface-elevated)',
                          }}
                        >
                          <div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '0.35rem' }}>
                              <span style={{ fontSize: '1rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                                {sem.name}
                              </span>
                              <span
                                style={{
                                  fontSize: '0.7rem',
                                  padding: '0.15rem 0.45rem',
                                  borderRadius: 'var(--radius-sm)',
                                  backgroundColor: 'rgba(59, 130, 246, 0.1)',
                                  color: 'var(--accent-primary)',
                                  fontWeight: 600,
                                }}
                              >
                                {sem.code}
                              </span>
                              <span
                                style={{
                                  ...semStatusStyle,
                                  fontSize: '0.7rem',
                                  padding: '0.15rem 0.45rem',
                                  borderRadius: 'var(--radius-sm)',
                                  fontWeight: 700,
                                }}
                              >
                                {sem.status}
                              </span>
                            </div>

                            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                              Schedule: {new Date(sem.start_date).toLocaleDateString()} to {new Date(sem.end_date).toLocaleDateString()}
                            </div>
                          </div>

                          {/* Semester Lifecycle Action Button */}
                          {!isArchived && (
                            <div>
                              {sem.status === 'UPCOMING' && (
                                <button
                                  onClick={() => handleUpdateSemesterStatus(sem.id, 'ACTIVE')}
                                  disabled={isUpdatingThisSem}
                                  style={{
                                    padding: '0.45rem 0.9rem',
                                    backgroundColor: '#10B981',
                                    color: '#FFFFFF',
                                    border: 'none',
                                    borderRadius: 'var(--radius-md)',
                                    fontSize: '0.8rem',
                                    fontWeight: 600,
                                    cursor: isUpdatingThisSem ? 'not-allowed' : 'pointer',
                                  }}
                                >
                                  {isUpdatingThisSem ? 'Updating...' : 'Activate Semester'}
                                </button>
                              )}

                              {sem.status === 'ACTIVE' && (
                                <button
                                  onClick={() => handleUpdateSemesterStatus(sem.id, 'CLOSED')}
                                  disabled={isUpdatingThisSem}
                                  style={{
                                    padding: '0.45rem 0.9rem',
                                    backgroundColor: '#EF4444',
                                    color: '#FFFFFF',
                                    border: 'none',
                                    borderRadius: 'var(--radius-md)',
                                    fontSize: '0.8rem',
                                    fontWeight: 600,
                                    cursor: isUpdatingThisSem ? 'not-allowed' : 'pointer',
                                  }}
                                >
                                  {isUpdatingThisSem ? 'Updating...' : 'Close Semester'}
                                </button>
                              )}

                              {sem.status === 'CLOSED' && (
                                <span
                                  style={{
                                    fontSize: '0.8rem',
                                    color: 'var(--text-muted)',
                                    fontWeight: 500,
                                  }}
                                >
                                  Closed (Immutable)
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* ACHIEVEMENT CATEGORIES CONFIGURATION */}
              <div
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '1rem',
                    marginBottom: '1.25rem',
                  }}
                >
                  <div>
                    <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                      Category Configuration
                    </h3>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '0.2rem 0 0 0' }}>
                      Configure which achievement categories students can select for submissions under {selectedYear.name}.
                    </p>
                  </div>

                  {!isArchived && (
                    <button
                      onClick={handleSaveCategories}
                      disabled={isSavingCategories}
                      style={{
                        padding: '0.5rem 1.15rem',
                        backgroundColor: 'var(--accent-primary)',
                        color: '#FFFFFF',
                        border: 'none',
                        borderRadius: 'var(--radius-md)',
                        fontSize: '0.85rem',
                        fontWeight: 600,
                        cursor: isSavingCategories ? 'not-allowed' : 'pointer',
                        opacity: isSavingCategories ? 0.7 : 1,
                      }}
                    >
                      {isSavingCategories ? 'Saving Settings...' : 'Save Category Configuration'}
                    </button>
                  )}
                </div>

                {isLoadingDetail ? (
                  <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                    Loading category options...
                  </div>
                ) : globalCategories.length === 0 ? (
                  <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                    No achievement categories exist in the platform.
                  </div>
                ) : (
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                          <th style={{ padding: '0.75rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                            Status for Year
                          </th>
                          <th style={{ padding: '0.75rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                            Category Code
                          </th>
                          <th style={{ padding: '0.75rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                            Name & Description
                          </th>
                          <th style={{ padding: '0.75rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                            Global Status
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {globalCategories.map((cat) => {
                          const isEnabled = !!categoryToggleState[cat.id];

                          return (
                            <tr
                              key={cat.id}
                              style={{
                                borderBottom: '1px solid var(--border-subtle)',
                                backgroundColor: isEnabled ? 'rgba(59, 130, 246, 0.03)' : 'transparent',
                              }}
                            >
                              <td style={{ padding: '0.85rem 0.75rem' }}>
                                <label
                                  style={{
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '0.5rem',
                                    cursor: isArchived ? 'not-allowed' : 'pointer',
                                    opacity: isArchived ? 0.6 : 1,
                                  }}
                                >
                                  <input
                                    type="checkbox"
                                    checked={isEnabled}
                                    disabled={isArchived}
                                    onChange={() => handleToggleCategory(cat.id)}
                                    style={{
                                      width: '18px',
                                      height: '18px',
                                      accentColor: 'var(--accent-primary)',
                                      cursor: isArchived ? 'not-allowed' : 'pointer',
                                    }}
                                  />
                                  <span
                                    style={{
                                      fontSize: '0.8rem',
                                      fontWeight: 600,
                                      color: isEnabled ? '#10B981' : 'var(--text-muted)',
                                    }}
                                  >
                                    {isEnabled ? 'Enabled' : 'Disabled'}
                                  </span>
                                </label>
                              </td>

                              <td style={{ padding: '0.85rem 0.75rem' }}>
                                <span
                                  style={{
                                    fontSize: '0.75rem',
                                    fontFamily: 'monospace',
                                    padding: '0.2rem 0.45rem',
                                    borderRadius: 'var(--radius-sm)',
                                    backgroundColor: 'var(--bg-surface-elevated)',
                                    border: '1px solid var(--border-subtle)',
                                    color: 'var(--text-secondary)',
                                  }}
                                >
                                  {cat.code}
                                </span>
                              </td>

                              <td style={{ padding: '0.85rem 0.75rem' }}>
                                <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '0.9rem' }}>
                                  {cat.name}
                                </div>
                                {cat.description && (
                                  <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem', marginTop: '0.15rem' }}>
                                    {cat.description}
                                  </div>
                                )}
                              </td>

                              <td style={{ padding: '0.85rem 0.75rem' }}>
                                <span
                                  style={{
                                    fontSize: '0.75rem',
                                    color: cat.is_active ? '#10B981' : 'var(--text-muted)',
                                    fontWeight: 500,
                                  }}
                                >
                                  {cat.is_active ? 'Active' : 'Inactive'}
                                </span>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ------------------------------------------------------------- */}
      {/* MODAL: CREATE NEXT ACADEMIC YEAR CONFIRMATION                */}
      {/* ------------------------------------------------------------- */}
      {showCreateNextModal && selectedYear && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-next-modal-title"
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem',
            zIndex: 50,
          }}
        >
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '540px',
              width: '100%',
              padding: '1.75rem',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)',
            }}
          >
            <h3
              id="create-next-modal-title"
              style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem' }}
            >
              Create Next Academic Year
            </h3>

            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', lineHeight: 1.5, marginBottom: '1rem' }}>
              You are about to provision the next sequential academic year based on{' '}
              <strong style={{ color: 'var(--text-primary)' }}>{selectedYear.name}</strong>.
            </p>

            <div
              style={{
                backgroundColor: 'var(--bg-surface-elevated)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-md)',
                padding: '1rem',
                marginBottom: '1.25rem',
                fontSize: '0.85rem',
                color: 'var(--text-secondary)',
              }}
            >
              <div style={{ fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>
                Automated Transaction Steps:
              </div>
              <ul style={{ paddingLeft: '1.25rem', margin: 0, lineHeight: 1.6 }}>
                <li>The next academic year label will be calculated and created in <strong>DRAFT</strong> status.</li>
                <li>Odd and Even semesters will be provisioned in <strong>UPCOMING</strong> status.</li>
                <li>Category configuration will be initialized according to backend defaults.</li>
                <li>Previous academic years remain intact and unchanged.</li>
                <li><strong>No submissions, documents, or student records are copied.</strong></li>
              </ul>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                onClick={() => setShowCreateNextModal(false)}
                disabled={isCreatingNext}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'transparent',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-secondary)',
                  fontWeight: 600,
                  fontSize: '0.85rem',
                  cursor: isCreatingNext ? 'not-allowed' : 'pointer',
                }}
              >
                Cancel
              </button>
              <button
                onClick={handleCreateNextYear}
                disabled={isCreatingNext}
                style={{
                  padding: '0.5rem 1.25rem',
                  backgroundColor: 'var(--accent-primary)',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: 'var(--radius-md)',
                  fontWeight: 600,
                  fontSize: '0.85rem',
                  cursor: isCreatingNext ? 'not-allowed' : 'pointer',
                }}
              >
                {isCreatingNext ? 'Provisioning...' : 'Confirm & Create Next Year'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------- */}
      {/* MODAL: ACTIVATE ACADEMIC YEAR CONFIRMATION                   */}
      {/* ------------------------------------------------------------- */}
      {showActivateModal && selectedYear && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="activate-modal-title"
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem',
            zIndex: 50,
          }}
        >
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '500px',
              width: '100%',
              padding: '1.75rem',
            }}
          >
            <h3
              id="activate-modal-title"
              style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem' }}
            >
              Activate Academic Year
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.25rem' }}>
              Are you sure you want to transition <strong>{selectedYear.name}</strong> to <strong>ACTIVE</strong> status?
              A department may only have one active academic year at a time. Active academic years accept student submissions.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                onClick={() => setShowActivateModal(false)}
                disabled={isUpdatingStatus}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'transparent',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-secondary)',
                  fontWeight: 600,
                  cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                }}
              >
                Cancel
              </button>
              <button
                onClick={() => handleTransitionStatus('ACTIVE')}
                disabled={isUpdatingStatus}
                style={{
                  padding: '0.5rem 1.25rem',
                  backgroundColor: '#10B981',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: 'var(--radius-md)',
                  fontWeight: 600,
                  cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                }}
              >
                {isUpdatingStatus ? 'Activating...' : 'Confirm Activation'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------- */}
      {/* MODAL: ARCHIVE ACADEMIC YEAR CONFIRMATION                    */}
      {/* ------------------------------------------------------------- */}
      {showArchiveModal && selectedYear && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="archive-modal-title"
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(0, 0, 0, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem',
            zIndex: 50,
          }}
        >
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '500px',
              width: '100%',
              padding: '1.75rem',
            }}
          >
            <h3
              id="archive-modal-title"
              style={{ fontSize: '1.25rem', fontWeight: 700, color: '#F59E0B', marginBottom: '0.75rem' }}
            >
              Archive Academic Year
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.25rem' }}>
              Archiving <strong>{selectedYear.name}</strong> will lock this cycle permanently.
              Archived academic years are <strong>immutable (HTTP 423 Locked)</strong>: semesters cannot be modified and categories cannot be altered.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                onClick={() => setShowArchiveModal(false)}
                disabled={isUpdatingStatus}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'transparent',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-secondary)',
                  fontWeight: 600,
                  cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                }}
              >
                Cancel
              </button>
              <button
                onClick={() => handleTransitionStatus('ARCHIVED')}
                disabled={isUpdatingStatus}
                style={{
                  padding: '0.5rem 1.25rem',
                  backgroundColor: '#F59E0B',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: 'var(--radius-md)',
                  fontWeight: 600,
                  cursor: isUpdatingStatus ? 'not-allowed' : 'pointer',
                }}
              >
                {isUpdatingStatus ? 'Archiving...' : 'Confirm Archival'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AcademicYearsPage() {
  return (
    <Suspense
      fallback={
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Loading Academic Year Configuration...
        </div>
      }
    >
      <AcademicYearsContent />
    </Suspense>
  );
}
