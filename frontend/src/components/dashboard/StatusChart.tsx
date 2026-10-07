import React from 'react';
import { SubmissionStatusCount } from '@/types';

interface StatusChartProps {
  data: SubmissionStatusCount[];
  isLoading: boolean;
  error: string | null;
  onRetry?: () => void;
}

export function StatusChart({
  data,
  isLoading,
  error,
  onRetry,
}: StatusChartProps) {
  if (isLoading) {
    return (
      <div className="card" style={{ height: '320px', display: 'flex', flexDirection: 'column' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '1.5rem' }}>
          <div className="skeleton" style={{ width: '180px', height: '24px' }} />
          <div className="skeleton" style={{ width: '80px', height: '24px' }} />
        </div>
        <div className="skeleton" style={{ width: '100%', height: '32px', marginBottom: '2rem' }} />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem', flex: 1 }}>
          <div className="skeleton" style={{ height: '100%' }} />
          <div className="skeleton" style={{ height: '100%' }} />
          <div className="skeleton" style={{ height: '100%' }} />
          <div className="skeleton" style={{ height: '100%' }} />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="card"
        style={{
          height: '320px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
          borderColor: 'rgba(239, 68, 68, 0.3)',
        }}
      >
        <span style={{ fontSize: '2rem', marginBottom: '0.75rem' }}>⚠️</span>
        <h3 style={{ fontSize: '1rem', fontWeight: '600', marginBottom: '0.5rem', color: '#FCA5A5' }}>
          Unable to Load Status Metrics
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', maxWidth: '320px', marginBottom: '1rem' }}>
          {error}
        </p>
        {onRetry && (
          <button onClick={onRetry} className="btn btn-secondary" style={{ fontSize: '0.75rem' }}>
            Retry Request
          </button>
        )}
      </div>
    );
  }

  const total = data.reduce((acc, curr) => acc + curr.submission_count, 0);

  if (!data.length || total === 0) {
    return (
      <div
        className="card"
        style={{
          height: '320px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
        }}
      >
        <span style={{ fontSize: '2rem', marginBottom: '0.75rem' }}>📭</span>
        <h3 style={{ fontSize: '1rem', fontWeight: '600', marginBottom: '0.5rem' }}>
          No Submissions Found
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', maxWidth: '300px' }}>
          There are currently no recorded submissions matching your analytical scope.
        </p>
      </div>
    );
  }

  // Map statuses
  const statusConfig: Record<string, { label: string; color: string; bg: string }> = {
    APPROVED: { label: 'Approved', color: 'var(--status-approved)', bg: 'var(--status-approved-bg)' },
    REJECTED: { label: 'Rejected', color: 'var(--status-rejected)', bg: 'var(--status-rejected-bg)' },
    PENDING_REVIEW: { label: 'Pending Review', color: 'var(--status-pending)', bg: 'var(--status-pending-bg)' },
    DRAFT: { label: 'Draft', color: 'var(--status-draft)', bg: 'var(--status-draft-bg)' },
  };

  const statusItems = ['APPROVED', 'REJECTED', 'PENDING_REVIEW', 'DRAFT'].map((key) => {
    const item = data.find((d) => d.status.toUpperCase() === key);
    const count = item ? item.submission_count : 0;
    const percentage = total > 0 ? (count / total) * 100 : 0;
    return {
      status: key,
      label: statusConfig[key]?.label || key,
      count,
      percentage: Math.round(percentage * 10) / 10,
      color: statusConfig[key]?.color || '#94A3B8',
      bg: statusConfig[key]?.bg || 'rgba(148, 163, 184, 0.1)',
    };
  });

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column' }}>
      {/* Card Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '1.25rem',
        }}
      >
        <div>
          <h3 style={{ fontSize: '1.125rem', fontWeight: '600', letterSpacing: '-0.025em' }}>
            Submission Status Distribution
          </h3>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
            Breakdown across workflow states in the data warehouse
          </p>
        </div>
        <span className="badge badge-draft" style={{ fontSize: '0.75rem' }}>
          {total} Submissions
        </span>
      </div>

      {/* Segmented Stacked Progress Bar */}
      <div
        role="progressbar"
        aria-label="Submission status breakdown"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={100}
        style={{
          display: 'flex',
          height: '14px',
          width: '100%',
          borderRadius: 'var(--radius-full)',
          overflow: 'hidden',
          backgroundColor: 'rgba(255, 255, 255, 0.05)',
          marginBottom: '1.5rem',
        }}
      >
        {statusItems.map(
          (item) =>
            item.percentage > 0 && (
              <div
                key={item.status}
                style={{
                  width: `${item.percentage}%`,
                  backgroundColor: item.color,
                  transition: 'width 0.4s ease',
                }}
                title={`${item.label}: ${item.count} (${item.percentage}%)`}
              />
            )
        )}
      </div>

      {/* Grid Metrics Breakdown */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
          gap: '0.75rem',
        }}
      >
        {statusItems.map((item) => (
          <div
            key={item.status}
            style={{
              padding: '0.875rem',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'rgba(255, 255, 255, 0.02)',
              border: `1px solid ${item.percentage > 0 ? 'var(--border-subtle)' : 'transparent'}`,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.375rem' }}>
              <span
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  backgroundColor: item.color,
                }}
                aria-hidden="true"
              />
              <span style={{ fontSize: '0.75rem', fontWeight: '500', color: 'var(--text-secondary)' }}>
                {item.label}
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between' }}>
              <span style={{ fontSize: '1.25rem', fontWeight: '700', color: 'var(--text-primary)' }}>
                {item.count}
              </span>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                {item.percentage}%
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
