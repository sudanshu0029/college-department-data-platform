import React from 'react';

export interface SummaryCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: string;
  variant?: 'default' | 'approved' | 'rejected' | 'pending' | 'draft' | 'primary';
}

export function SummaryCard({
  title,
  value,
  subtitle,
  icon,
  variant = 'default',
}: SummaryCardProps) {
  const getVariantStyles = () => {
    switch (variant) {
      case 'approved':
        return {
          border: 'rgba(16, 185, 129, 0.25)',
          color: 'var(--status-approved)',
          bg: 'var(--status-approved-bg)',
        };
      case 'rejected':
        return {
          border: 'rgba(239, 68, 68, 0.25)',
          color: 'var(--status-rejected)',
          bg: 'var(--status-rejected-bg)',
        };
      case 'pending':
        return {
          border: 'rgba(245, 158, 11, 0.25)',
          color: 'var(--status-pending)',
          bg: 'var(--status-pending-bg)',
        };
      case 'draft':
        return {
          border: 'rgba(100, 116, 139, 0.25)',
          color: 'var(--status-draft)',
          bg: 'var(--status-draft-bg)',
        };
      case 'primary':
        return {
          border: 'rgba(59, 130, 246, 0.3)',
          color: 'var(--accent-primary)',
          bg: 'rgba(59, 130, 246, 0.1)',
        };
      default:
        return {
          border: 'var(--border-subtle)',
          color: 'var(--text-primary)',
          bg: 'rgba(255, 255, 255, 0.02)',
        };
    }
  };

  const styles = getVariantStyles();

  return (
    <div
      className="card"
      style={{
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        borderColor: styles.border,
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div>
          <p
            style={{
              fontSize: '0.75rem',
              fontWeight: '600',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              color: 'var(--text-muted)',
              marginBottom: '0.375rem',
            }}
          >
            {title}
          </p>
          <div
            style={{
              fontSize: '1.75rem',
              fontWeight: '700',
              color: styles.color,
              lineHeight: 1.2,
            }}
          >
            {value}
          </div>
        </div>
        {icon && (
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: 'var(--radius-md)',
              backgroundColor: styles.bg,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '1.25rem',
            }}
            aria-hidden="true"
          >
            {icon}
          </div>
        )}
      </div>
      {subtitle && (
        <p
          style={{
            fontSize: '0.75rem',
            color: 'var(--text-secondary)',
            marginTop: '0.75rem',
          }}
        >
          {subtitle}
        </p>
      )}
    </div>
  );
}
