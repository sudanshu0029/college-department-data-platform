'use client';

import React, { Suspense, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  AuditActionType,
  AuditLog,
  AuditLogListResponse,
  AuditResultType,
} from '@/types';

const COMMON_ACTIONS: { label: string; value: string }[] = [
  { label: 'All Actions', value: '' },
  { label: 'Login Success', value: 'LOGIN_SUCCESS' },
  { label: 'Login Failure', value: 'LOGIN_FAILURE' },
  { label: 'Submission Created', value: 'SUBMISSION_CREATED' },
  { label: 'Submission Submitted', value: 'SUBMISSION_SUBMITTED' },
  { label: 'Submission Approved', value: 'SUBMISSION_APPROVED' },
  { label: 'Submission Rejected', value: 'SUBMISSION_REJECTED' },
  { label: 'Document Uploaded', value: 'DOCUMENT_UPLOADED' },
  { label: 'Document Downloaded', value: 'DOCUMENT_DOWNLOADED' },
  { label: 'Academic Year Created', value: 'ACADEMIC_YEAR_CREATED' },
  { label: 'Academic Year Category Configured', value: 'ACADEMIC_YEAR_CATEGORY_CONFIGURED' },
  { label: 'Academic Year Status Changed', value: 'ACADEMIC_YEAR_STATUS_CHANGED' },
  { label: 'Semester Created', value: 'SEMESTER_CREATED' },
  { label: 'Semester Status Changed', value: 'SEMESTER_STATUS_CHANGED' },
  { label: 'Category Created', value: 'CATEGORY_CREATED' },
];

const RESOURCE_TYPES: { label: string; value: string }[] = [
  { label: 'All Resource Types', value: '' },
  { label: 'Submission', value: 'SUBMISSION' },
  { label: 'Document', value: 'DOCUMENT' },
  { label: 'Academic Year', value: 'ACADEMIC_YEAR' },
  { label: 'Semester', value: 'SEMESTER' },
  { label: 'Category', value: 'CATEGORY' },
  { label: 'User', value: 'USER' },
  { label: 'Department', value: 'DEPARTMENT' },
];

function AuditPageContent() {
  const { user } = useAuth();

  // Audit Logs State
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [totalPages, setTotalPages] = useState<number>(0);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [pageSize] = useState<number>(20);

  // Filters State
  const [selectedAction, setSelectedAction] = useState<string>('');
  const [selectedResourceType, setSelectedResourceType] = useState<string>('');
  const [selectedResult, setSelectedResult] = useState<string>('');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');

  // UI States
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedLog, setSelectedLog] = useState<AuditLog | null>(null);

  // -------------------------------------------------------------
  // Data Fetching
  // -------------------------------------------------------------
  const fetchAuditLogs = useCallback(
    async (pageToFetch: number = 1) => {
      setIsLoading(true);
      setError(null);

      const params = new URLSearchParams();
      params.set('page', String(pageToFetch));
      params.set('page_size', String(pageSize));

      if (selectedAction) params.set('action', selectedAction);
      if (selectedResourceType) params.set('resource_type', selectedResourceType);
      if (selectedResult) params.set('result', selectedResult);
      if (startDate) params.set('start_date', `${startDate}T00:00:00`);
      if (endDate) params.set('end_date', `${endDate}T23:59:59`);

      try {
        const res = await api.get<AuditLogListResponse>(`/audit-logs?${params.toString()}`);
        setAuditLogs(res.items || []);
        setTotalCount(res.total || 0);
        setTotalPages(res.total_pages || 0);
        setCurrentPage(res.page || 1);
      } catch (err: any) {
        if (err?.status === 403) {
          setError('Access denied: You do not have permission to view audit logs.');
        } else if (err?.status === 401) {
          setError('Session expired. Please log in again.');
        } else {
          setError(err?.message || 'Failed to load audit logs from the security engine.');
        }
      } finally {
        setIsLoading(false);
      }
    },
    [selectedAction, selectedResourceType, selectedResult, startDate, endDate, pageSize]
  );

  useEffect(() => {
    if (user && (user.role === 'HOD' || user.role === 'ADMIN')) {
      fetchAuditLogs(currentPage);
    }
  }, [user, fetchAuditLogs, currentPage]);

  const handleApplyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    setCurrentPage(1);
    fetchAuditLogs(1);
  };

  const handleClearFilters = () => {
    setSelectedAction('');
    setSelectedResourceType('');
    setSelectedResult('');
    setStartDate('');
    setEndDate('');
    setCurrentPage(1);
  };

  // Keyboard accessibility for modal (ESC key to dismiss)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && selectedLog) {
        setSelectedLog(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedLog]);

  // -------------------------------------------------------------
  // Role Protection Notice
  // -------------------------------------------------------------
  if (user && user.role !== 'HOD' && user.role !== 'ADMIN') {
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
          <span style={{ fontSize: '3rem', display: 'block', marginBottom: '1rem' }}>🛡️</span>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>
            Access Restricted
          </h2>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.95rem' }}>
            Security & Audit Logs are strictly restricted to Department Heads (HOD) and System Administrators. Your role ({user.role}) is not authorized to access audit events.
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
  // Helpers
  // -------------------------------------------------------------
  const getOutcomeBadgeStyle = (result: string) => {
    if (result === 'SUCCESS') {
      return {
        backgroundColor: 'rgba(16, 185, 129, 0.15)',
        color: '#10B981',
        border: '1px solid rgba(16, 185, 129, 0.3)',
      };
    }
    return {
      backgroundColor: 'rgba(239, 68, 68, 0.15)',
      color: '#EF4444',
      border: '1px solid rgba(239, 68, 68, 0.3)',
    };
  };

  const hasActiveFilters =
    Boolean(selectedAction) ||
    Boolean(selectedResourceType) ||
    Boolean(selectedResult) ||
    Boolean(startDate) ||
    Boolean(endDate);

  const startRecord = totalCount > 0 ? (currentPage - 1) * pageSize + 1 : 0;
  const endRecord = Math.min(currentPage * pageSize, totalCount);

  // -------------------------------------------------------------
  // Main Render
  // -------------------------------------------------------------
  return (
    <div style={{ maxWidth: '1280px', margin: '0 auto', paddingBottom: '3rem' }}>
      {/* PAGE HEADER */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          marginBottom: '1.5rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.35rem' }}>
            <h1 style={{ fontSize: '1.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
              Security & Audit Logs
            </h1>
            <span
              style={{
                fontSize: '0.75rem',
                padding: '0.2rem 0.6rem',
                borderRadius: 'var(--radius-sm)',
                fontWeight: 700,
                textTransform: 'uppercase',
                backgroundColor:
                  user?.role === 'ADMIN'
                    ? 'rgba(168, 85, 247, 0.15)'
                    : 'rgba(59, 130, 246, 0.15)',
                color: user?.role === 'ADMIN' ? '#A855F7' : '#3B82F6',
                border:
                  user?.role === 'ADMIN'
                    ? '1px solid rgba(168, 85, 247, 0.3)'
                    : '1px solid rgba(59, 130, 246, 0.3)',
              }}
            >
              {user?.role === 'ADMIN' ? 'Global Admin Scope' : 'Department Scope'}
            </span>
          </div>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.925rem', margin: 0 }}>
            {user?.role === 'ADMIN'
              ? 'Platform-wide append-only audit trail monitoring authentication, submissions, and configuration.'
              : 'Department-scoped append-only audit trail monitoring actions within your academic department.'}
          </p>
        </div>
      </div>

      {/* APPEND-ONLY IMMUTABILITY NOTICE */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface-elevated)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem 1.25rem',
          marginBottom: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          fontSize: '0.875rem',
          color: 'var(--text-secondary)',
        }}
      >
        <span style={{ fontSize: '1.15rem' }}>🛡️</span>
        <div>
          <strong style={{ color: 'var(--text-primary)' }}>Append-Only Audit Stream:</strong>{' '}
          Audit records are cryptographically structured, immutable, and protected against modification or deletion at the database layer.
        </div>
      </div>

      {/* ERROR ALERT */}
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
            onClick={() => fetchAuditLogs(currentPage)}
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

      {/* FILTER CONTROLS */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-lg)',
          padding: '1.25rem',
          marginBottom: '1.5rem',
        }}
      >
        <form onSubmit={handleApplyFilters}>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
              gap: '1rem',
              alignItems: 'end',
            }}
          >
            {/* Action Filter */}
            <div>
              <label
                htmlFor="filter-action"
                style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}
              >
                Action
              </label>
              <select
                id="filter-action"
                value={selectedAction}
                onChange={(e) => setSelectedAction(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                }}
              >
                {COMMON_ACTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Resource Type Filter */}
            <div>
              <label
                htmlFor="filter-resource-type"
                style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}
              >
                Resource Type
              </label>
              <select
                id="filter-resource-type"
                value={selectedResourceType}
                onChange={(e) => setSelectedResourceType(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                }}
              >
                {RESOURCE_TYPES.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Outcome Result Filter */}
            <div>
              <label
                htmlFor="filter-result"
                style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}
              >
                Outcome
              </label>
              <select
                id="filter-result"
                value={selectedResult}
                onChange={(e) => setSelectedResult(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                }}
              >
                <option value="">All Outcomes</option>
                <option value="SUCCESS">SUCCESS</option>
                <option value="FAILURE">FAILURE</option>
              </select>
            </div>

            {/* Start Date */}
            <div>
              <label
                htmlFor="filter-start-date"
                style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}
              >
                From Date
              </label>
              <input
                id="filter-start-date"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                }}
              />
            </div>

            {/* End Date */}
            <div>
              <label
                htmlFor="filter-end-date"
                style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}
              >
                To Date
              </label>
              <input
                id="filter-end-date"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                }}
              />
            </div>

            {/* Buttons */}
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                type="submit"
                style={{
                  flex: 1,
                  padding: '0.5rem 1rem',
                  backgroundColor: 'var(--accent-primary)',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: 'var(--radius-md)',
                  fontWeight: 600,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                }}
              >
                Filter
              </button>
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={handleClearFilters}
                  style={{
                    padding: '0.5rem 1rem',
                    backgroundColor: 'transparent',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    color: 'var(--text-secondary)',
                    fontWeight: 600,
                    fontSize: '0.85rem',
                    cursor: 'pointer',
                  }}
                >
                  Clear
                </button>
              )}
            </div>
          </div>
        </form>
      </div>

      {/* AUDIT LOG TABLE & PAGINATION CONTAINER */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-lg)',
          overflow: 'hidden',
        }}
      >
        {/* TABLE HEADER SUMMARY */}
        <div
          style={{
            padding: '1rem 1.25rem',
            borderBottom: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '0.85rem',
          }}
        >
          <div style={{ color: 'var(--text-secondary)' }}>
            Showing{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              {startRecord} - {endRecord}
            </strong>{' '}
            of <strong style={{ color: 'var(--text-primary)' }}>{totalCount}</strong> audit events
          </div>

          {totalPages > 1 && (
            <div style={{ color: 'var(--text-muted)' }}>
              Page {currentPage} of {totalPages}
            </div>
          )}
        </div>

        {/* LOADING SKELETON */}
        {isLoading ? (
          <div style={{ padding: '2rem' }}>
            {[1, 2, 3, 4, 5].map((i) => (
              <div
                key={i}
                style={{
                  height: '48px',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  borderRadius: '6px',
                  marginBottom: '0.75rem',
                  animation: 'pulse 1.5s infinite',
                }}
              />
            ))}
          </div>
        ) : auditLogs.length === 0 ? (
          /* EMPTY STATE */
          <div style={{ padding: '3.5rem 1.5rem', textAlign: 'center' }}>
            <span style={{ fontSize: '2.5rem', display: 'block', marginBottom: '0.75rem' }}>🔍</span>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.35rem' }}>
              No Audit Events Found
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', maxWidth: '420px', margin: '0 auto 1.25rem auto' }}>
              No audit records matched your current query criteria. Try adjusting or clearing filters to view historical logs.
            </p>
            {hasActiveFilters && (
              <button
                onClick={handleClearFilters}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Clear All Filters
              </button>
            )}
          </div>
        ) : (
          /* AUDIT TABLE */
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
              <thead>
                <tr style={{ backgroundColor: 'var(--bg-surface-elevated)', borderBottom: '1px solid var(--border-subtle)' }}>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                    Timestamp
                  </th>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                    Outcome
                  </th>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                    Action
                  </th>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                    Resource Type
                  </th>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)' }}>
                    Actor / IP
                  </th>
                  <th style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', textTransform: 'uppercase', color: 'var(--text-muted)', textAlign: 'right' }}>
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {auditLogs.map((log) => {
                  const outcomeStyle = getOutcomeBadgeStyle(log.result);
                  const formattedTime = new Date(log.timestamp).toLocaleString();

                  return (
                    <tr
                      key={log.id}
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        transition: 'background-color 0.15s',
                      }}
                    >
                      <td style={{ padding: '0.85rem 1rem', whiteSpace: 'nowrap', color: 'var(--text-secondary)' }}>
                        {formattedTime}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        <span
                          style={{
                            ...outcomeStyle,
                            padding: '0.15rem 0.5rem',
                            borderRadius: 'var(--radius-sm)',
                            fontSize: '0.7rem',
                            fontWeight: 700,
                          }}
                        >
                          {log.result}
                        </span>
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        <span
                          style={{
                            fontFamily: 'monospace',
                            fontSize: '0.8rem',
                            backgroundColor: 'var(--bg-surface-elevated)',
                            padding: '0.2rem 0.45rem',
                            borderRadius: 'var(--radius-sm)',
                            border: '1px solid var(--border-subtle)',
                            color: 'var(--text-primary)',
                          }}
                        >
                          {log.action}
                        </span>
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        <div style={{ color: 'var(--text-primary)', fontWeight: 500 }}>
                          {log.resource_type}
                        </div>
                        {log.resource_id && (
                          <div
                            style={{
                              fontSize: '0.75rem',
                              fontFamily: 'monospace',
                              color: 'var(--text-muted)',
                              maxWidth: '120px',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                            }}
                            title={String(log.resource_id)}
                          >
                            {String(log.resource_id).substring(0, 8)}...
                          </div>
                        )}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        <div
                          style={{
                            fontSize: '0.8rem',
                            fontFamily: 'monospace',
                            color: 'var(--text-secondary)',
                            maxWidth: '130px',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                          }}
                          title={log.actor_user_id || 'System'}
                        >
                          {log.actor_user_id ? log.actor_user_id.substring(0, 8) + '...' : 'System'}
                        </div>
                        {log.ip_address && (
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            {log.ip_address}
                          </div>
                        )}
                      </td>

                      <td style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>
                        <button
                          onClick={() => setSelectedLog(log)}
                          style={{
                            padding: '0.35rem 0.75rem',
                            backgroundColor: 'var(--bg-surface-elevated)',
                            border: '1px solid var(--border-subtle)',
                            borderRadius: 'var(--radius-sm)',
                            color: 'var(--accent-primary)',
                            fontSize: '0.8rem',
                            fontWeight: 600,
                            cursor: 'pointer',
                          }}
                        >
                          Inspect Event
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* PAGINATION CONTROLS */}
        {totalPages > 1 && (
          <div
            style={{
              padding: '1rem 1.25rem',
              borderTop: '1px solid var(--border-subtle)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <button
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage <= 1 || isLoading}
              style={{
                padding: '0.45rem 1rem',
                backgroundColor: 'var(--bg-surface-elevated)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-md)',
                color: 'var(--text-primary)',
                fontSize: '0.85rem',
                fontWeight: 600,
                cursor: currentPage <= 1 || isLoading ? 'not-allowed' : 'pointer',
                opacity: currentPage <= 1 || isLoading ? 0.5 : 1,
              }}
            >
              Previous Page
            </button>

            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              Page <strong>{currentPage}</strong> of <strong>{totalPages}</strong>
            </span>

            <button
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage >= totalPages || isLoading}
              style={{
                padding: '0.45rem 1rem',
                backgroundColor: 'var(--bg-surface-elevated)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-md)',
                color: 'var(--text-primary)',
                fontSize: '0.85rem',
                fontWeight: 600,
                cursor: currentPage >= totalPages || isLoading ? 'not-allowed' : 'pointer',
                opacity: currentPage >= totalPages || isLoading ? 0.5 : 1,
              }}
            >
              Next Page
            </button>
          </div>
        )}
      </div>

      {/* ------------------------------------------------------------- */}
      {/* AUDIT EVENT DETAIL MODAL                                     */}
      {/* ------------------------------------------------------------- */}
      {selectedLog && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="audit-modal-title"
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
              maxWidth: '720px',
              width: '100%',
              maxHeight: '90vh',
              overflowY: 'auto',
              padding: '1.75rem',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)',
            }}
          >
            {/* Modal Header */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                borderBottom: '1px solid var(--border-subtle)',
                paddingBottom: '1rem',
                marginBottom: '1.25rem',
              }}
            >
              <div>
                <h3
                  id="audit-modal-title"
                  style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}
                >
                  Audit Event Details
                </h3>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                  Event ID: {selectedLog.id}
                </div>
              </div>

              <button
                onClick={() => setSelectedLog(null)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--text-secondary)',
                  fontSize: '1.25rem',
                  cursor: 'pointer',
                  padding: '0.25rem 0.5rem',
                }}
                aria-label="Close modal"
              >
                ✕
              </button>
            </div>

            {/* Key-Value Attributes */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                gap: '1rem',
                marginBottom: '1.25rem',
                fontSize: '0.85rem',
              }}
            >
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Action:</span>
                <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'monospace' }}>
                  {selectedLog.action}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Outcome:</span>
                <div>
                  <span
                    style={{
                      ...getOutcomeBadgeStyle(selectedLog.result),
                      padding: '0.15rem 0.45rem',
                      borderRadius: 'var(--radius-sm)',
                      fontSize: '0.7rem',
                      fontWeight: 700,
                    }}
                  >
                    {selectedLog.result}
                  </span>
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Timestamp:</span>
                <div style={{ color: 'var(--text-primary)' }}>
                  {new Date(selectedLog.timestamp).toLocaleString()}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Resource Type:</span>
                <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>
                  {selectedLog.resource_type}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Resource ID:</span>
                <div style={{ color: 'var(--text-primary)', fontFamily: 'monospace', fontSize: '0.8rem' }}>
                  {selectedLog.resource_id || 'N/A'}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Actor User ID:</span>
                <div style={{ color: 'var(--text-primary)', fontFamily: 'monospace', fontSize: '0.8rem' }}>
                  {selectedLog.actor_user_id || 'System / Anonymous'}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>Client IP:</span>
                <div style={{ color: 'var(--text-primary)' }}>
                  {selectedLog.ip_address || 'Not Recorded'}
                </div>
              </div>

              <div>
                <span style={{ color: 'var(--text-muted)' }}>User Agent:</span>
                <div
                  style={{
                    color: 'var(--text-secondary)',
                    fontSize: '0.75rem',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                  title={selectedLog.user_agent || ''}
                >
                  {selectedLog.user_agent || 'N/A'}
                </div>
              </div>
            </div>

            {selectedLog.reason && (
              <div
                style={{
                  backgroundColor: 'rgba(239, 68, 68, 0.08)',
                  border: '1px solid rgba(239, 68, 68, 0.25)',
                  borderRadius: 'var(--radius-md)',
                  padding: '0.75rem 1rem',
                  marginBottom: '1rem',
                  fontSize: '0.85rem',
                  color: '#EF4444',
                }}
              >
                <strong>Reason:</strong> {selectedLog.reason}
              </div>
            )}

            {/* Structured JSON Context */}
            {selectedLog.context && Object.keys(selectedLog.context).length > 0 && (
              <div style={{ marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}>
                  Structured Event Context:
                </div>
                <pre
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    padding: '0.85rem',
                    fontSize: '0.8rem',
                    color: 'var(--text-primary)',
                    overflowX: 'auto',
                    margin: 0,
                  }}
                >
                  {JSON.stringify(selectedLog.context, null, 2)}
                </pre>
              </div>
            )}

            {/* Before Data */}
            {selectedLog.before_data && Object.keys(selectedLog.before_data).length > 0 && (
              <div style={{ marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}>
                  Pre-Mutation State (Before):
                </div>
                <pre
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    padding: '0.85rem',
                    fontSize: '0.8rem',
                    color: 'var(--text-secondary)',
                    overflowX: 'auto',
                    margin: 0,
                  }}
                >
                  {JSON.stringify(selectedLog.before_data, null, 2)}
                </pre>
              </div>
            )}

            {/* After Data */}
            {selectedLog.after_data && Object.keys(selectedLog.after_data).length > 0 && (
              <div style={{ marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.35rem' }}>
                  Post-Mutation State (After):
                </div>
                <pre
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    padding: '0.85rem',
                    fontSize: '0.8rem',
                    color: '#10B981',
                    overflowX: 'auto',
                    margin: 0,
                  }}
                >
                  {JSON.stringify(selectedLog.after_data, null, 2)}
                </pre>
              </div>
            )}

            {/* Modal Close Footer */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1.25rem' }}>
              <button
                onClick={() => setSelectedLog(null)}
                style={{
                  padding: '0.5rem 1.25rem',
                  backgroundColor: 'var(--accent-primary)',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: 'var(--radius-md)',
                  fontWeight: 600,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                }}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AuditPage() {
  return (
    <Suspense
      fallback={
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Loading Security & Audit Stream...
        </div>
      }
    >
      <AuditPageContent />
    </Suspense>
  );
}
