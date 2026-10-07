import React from 'react';
import { SubmissionStatus } from '@/types';

interface SubmissionStatusBadgeProps {
  status: SubmissionStatus | string;
  className?: string;
}

export function SubmissionStatusBadge({ status, className = '' }: SubmissionStatusBadgeProps) {
  const normalizedStatus = status.toUpperCase();

  switch (normalizedStatus) {
    case 'APPROVED':
      return (
        <span
          className={`badge badge-approved ${className}`}
          aria-label="Status: Approved"
          data-testid="status-badge-approved"
        >
          <span aria-hidden="true">✓</span>
          <span>Approved</span>
        </span>
      );
    case 'REJECTED':
      return (
        <span
          className={`badge badge-rejected ${className}`}
          aria-label="Status: Rejected"
          data-testid="status-badge-rejected"
        >
          <span aria-hidden="true">✕</span>
          <span>Rejected</span>
        </span>
      );
    case 'PENDING_REVIEW':
      return (
        <span
          className={`badge badge-pending ${className}`}
          aria-label="Status: Pending Review"
          data-testid="status-badge-pending"
        >
          <span aria-hidden="true">⏳</span>
          <span>Pending Review</span>
        </span>
      );
    case 'DRAFT':
    default:
      return (
        <span
          className={`badge badge-draft ${className}`}
          aria-label="Status: Draft"
          data-testid="status-badge-draft"
        >
          <span aria-hidden="true">📝</span>
          <span>Draft</span>
        </span>
      );
  }
}
