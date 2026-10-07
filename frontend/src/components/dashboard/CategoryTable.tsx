import React from 'react';
import { CategorySubmissionCount } from '@/types';

interface CategoryTableProps {
  categories: CategorySubmissionCount[];
  isLoading: boolean;
  error: string | null;
  onRetry?: () => void;
}

export function CategoryTable({
  categories,
  isLoading,
  error,
  onRetry,
}: CategoryTableProps) {
  if (isLoading) {
    return (
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
          <div className="skeleton" style={{ width: '220px', height: '24px' }} />
          <div className="skeleton" style={{ width: '100px', height: '24px' }} />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="skeleton" style={{ height: '40px' }} />
          <div className="skeleton" style={{ height: '40px' }} />
          <div className="skeleton" style={{ height: '40px' }} />
          <div className="skeleton" style={{ height: '40px' }} />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="card"
        style={{
          padding: '2.5rem 1.5rem',
          textAlign: 'center',
          borderColor: 'rgba(239, 68, 68, 0.3)',
        }}
      >
        <span style={{ fontSize: '2rem', marginBottom: '0.75rem', display: 'block' }}>⚠️</span>
        <h3 style={{ fontSize: '1rem', fontWeight: '600', marginBottom: '0.5rem', color: '#FCA5A5' }}>
          Failed to Load Category Analytics
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', maxWidth: '400px', margin: '0 auto 1rem auto' }}>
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

  if (!categories.length) {
    return (
      <div className="card" style={{ padding: '2.5rem 1.5rem', textAlign: 'center' }}>
        <span style={{ fontSize: '2rem', marginBottom: '0.75rem', display: 'block' }}>📂</span>
        <h3 style={{ fontSize: '1rem', fontWeight: '600', marginBottom: '0.5rem' }}>
          No Category Data Available
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
          No category participation records exist in the current scope.
        </p>
      </div>
    );
  }

  return (
    <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
      <div
        style={{
          padding: '1.25rem 1.5rem',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <h3 style={{ fontSize: '1.125rem', fontWeight: '600', letterSpacing: '-0.025em' }}>
            Category Participation & Outcomes
          </h3>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
            Breakdown of student activity volume by achievement category
          </p>
        </div>
        <span className="badge badge-draft" style={{ fontSize: '0.75rem' }}>
          {categories.length} Categories
        </span>
      </div>

      <div className="table-responsive" style={{ border: 'none', borderRadius: 0 }}>
        <table className="cddp-table">
          <thead>
            <tr>
              <th scope="col">Category</th>
              <th scope="col" style={{ textAlign: 'right' }}>Total</th>
              <th scope="col" style={{ textAlign: 'right' }}>Approved</th>
              <th scope="col" style={{ textAlign: 'right' }}>Rejected</th>
              <th scope="col" style={{ textAlign: 'right' }}>Pending</th>
              <th scope="col" style={{ textAlign: 'right' }}>Approval Rate</th>
            </tr>
          </thead>
          <tbody>
            {categories.map((cat) => {
              const approvalRate =
                cat.submission_count > 0
                  ? Math.round((cat.approved_count / cat.submission_count) * 100)
                  : 0;

              return (
                <tr key={cat.category_key}>
                  <td style={{ fontWeight: '500' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span aria-hidden="true">🏷️</span>
                      <span>{cat.category_name}</span>
                    </div>
                  </td>
                  <td style={{ textAlign: 'right', fontWeight: '600' }}>
                    {cat.submission_count}
                  </td>
                  <td style={{ textAlign: 'right', color: 'var(--status-approved)' }}>
                    {cat.approved_count}
                  </td>
                  <td style={{ textAlign: 'right', color: 'var(--status-rejected)' }}>
                    {cat.rejected_count}
                  </td>
                  <td style={{ textAlign: 'right', color: 'var(--status-pending)' }}>
                    {cat.pending_count}
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <span
                      className={`badge ${
                        approvalRate >= 50
                          ? 'badge-approved'
                          : approvalRate > 0
                          ? 'badge-pending'
                          : 'badge-draft'
                      }`}
                      style={{ fontSize: '0.75rem' }}
                    >
                      {approvalRate}%
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
