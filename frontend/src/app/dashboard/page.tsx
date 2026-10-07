'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { useAuth } from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  SubmissionSummary,
  SubmissionStatusCount,
  CategorySubmissionCount,
} from '@/types';
import { SummaryCard } from '@/components/dashboard/SummaryCard';
import { StatusChart } from '@/components/dashboard/StatusChart';
import { CategoryTable } from '@/components/dashboard/CategoryTable';

export default function DashboardPage() {
  const { user } = useAuth();

  // State for Summary
  const [summary, setSummary] = useState<SubmissionSummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState<boolean>(true);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  // State for Status breakdown
  const [statusData, setStatusData] = useState<SubmissionStatusCount[]>([]);
  const [statusLoading, setStatusLoading] = useState<boolean>(true);
  const [statusError, setStatusError] = useState<string | null>(null);

  // State for Category breakdown
  const [categories, setCategories] = useState<CategorySubmissionCount[]>([]);
  const [categoryLoading, setCategoryLoading] = useState<boolean>(true);
  const [categoryError, setCategoryError] = useState<string | null>(null);

  const fetchDashboardData = useCallback(async () => {
    // 1. Fetch Summary
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      const summaryRes = await api.get<SubmissionSummary>('analytics/submissions/summary');
      setSummary(summaryRes);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        setSummaryError(err.message);
      } else {
        setSummaryError('Failed to load submission summary.');
      }
    } finally {
      setSummaryLoading(false);
    }

    // 2. Fetch Status Breakdown
    setStatusLoading(true);
    setStatusError(null);
    try {
      const statusRes = await api.get<SubmissionStatusCount[]>('analytics/submissions/by-status');
      setStatusData(statusRes);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        setStatusError(err.message);
      } else {
        setStatusError('Failed to load status breakdown.');
      }
    } finally {
      setStatusLoading(false);
    }

    // 3. Fetch Category Breakdown
    setCategoryLoading(true);
    setCategoryError(null);
    try {
      const catRes = await api.get<CategorySubmissionCount[]>('analytics/submissions/by-category');
      setCategories(catRes);
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        setCategoryError(err.message);
      } else {
        setCategoryError('Failed to load category statistics.');
      }
    } finally {
      setCategoryLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  const getScopeDescription = () => {
    if (!user) return '';
    switch (user.role) {
      case 'STUDENT':
        return 'Personal Submissions & Verified Achievements';
      case 'FACULTY':
      case 'HOD':
        return 'Departmental Records & Verification Pipeline';
      case 'ADMIN':
        return 'Global Institutional Analytics & Warehouse Metrics';
      default:
        return 'Analytics Overview';
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.75rem' }}>
      {/* Top Banner / Welcome */}
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '0.25rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <h1
            style={{
              fontSize: '1.5rem',
              fontWeight: '700',
              letterSpacing: '-0.025em',
              color: 'var(--text-primary)',
            }}
          >
            Analytics Overview
          </h1>
          <span className="badge badge-approved" style={{ fontSize: '0.7rem' }}>
            Live
          </span>
        </div>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
          {getScopeDescription()} — Sourced directly from Kimball-dimensional warehouse (<code>cddp_analytics</code>).
        </p>
      </div>

      {/* SUMMARY METRIC CARDS */}
      <div>
        <h2
          style={{
            fontSize: '1rem',
            fontWeight: '600',
            color: 'var(--text-secondary)',
            marginBottom: '0.875rem',
          }}
        >
          Key Performance Measures
        </h2>

        {summaryError && (
          <div className="alert alert-error">
            <span>⚠️</span>
            <div style={{ flex: 1 }}>{summaryError}</div>
            <button
              onClick={fetchDashboardData}
              className="btn btn-secondary"
              style={{ fontSize: '0.75rem', padding: '0.25rem 0.5rem' }}
            >
              Retry
            </button>
          </div>
        )}

        {summaryLoading ? (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
              gap: '1rem',
            }}
          >
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="card skeleton" style={{ height: '110px' }} />
            ))}
          </div>
        ) : summary ? (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
              gap: '1rem',
            }}
          >
            <SummaryCard
              title="Total Submissions"
              value={summary.total_submissions}
              subtitle="All workflow stages"
              icon="📑"
              variant="primary"
            />
            <SummaryCard
              title="Approved"
              value={summary.approved_submissions}
              subtitle={`${Math.round(summary.approval_rate * 100)}% verified rate`}
              icon="✅"
              variant="approved"
            />
            <SummaryCard
              title="Pending Review"
              value={summary.pending_submissions}
              subtitle="Awaiting faculty review"
              icon="⏳"
              variant="pending"
            />
            <SummaryCard
              title="Rejected"
              value={summary.rejected_submissions}
              subtitle={`${Math.round(summary.rejection_rate * 100)}% rejection rate`}
              icon="❌"
              variant="rejected"
            />
            <SummaryCard
              title="Drafts"
              value={summary.draft_submissions}
              subtitle="Incomplete student entries"
              icon="📝"
              variant="draft"
            />
            <SummaryCard
              title="Evidence Documents"
              value={summary.total_documents}
              subtitle="Attached proof files"
              icon="📎"
              variant="default"
            />
            <SummaryCard
              title="Approval Rate"
              value={`${(summary.approval_rate * 100).toFixed(1)}%`}
              subtitle="Verified outcomes"
              icon="📈"
              variant="approved"
            />
            <SummaryCard
              title="Rejection Rate"
              value={`${(summary.rejection_rate * 100).toFixed(1)}%`}
              subtitle="Review returned"
              icon="📉"
              variant="rejected"
            />
          </div>
        ) : null}
      </div>

      {/* TWO COLUMN SECTION: STATUS CHART & CATEGORY TABLE */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '1.75rem' }}>
        {/* Status Distribution Visualization */}
        <StatusChart
          data={statusData}
          isLoading={statusLoading}
          error={statusError}
          onRetry={fetchDashboardData}
        />

        {/* Category Breakdown Table */}
        <CategoryTable
          categories={categories}
          isLoading={categoryLoading}
          error={categoryError}
          onRetry={fetchDashboardData}
        />
      </div>
    </div>
  );
}
