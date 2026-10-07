import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DashboardPage from '@/app/dashboard/page';
import { api, ApiClientError } from '@/lib/api';

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 'admin-1',
      email: 'dev.admin@cddp.edu',
      role: 'ADMIN',
      is_active: true,
      created_at: '2026-10-07T00:00:00Z',
    },
    isAuthenticated: true,
    isLoading: false,
  }),
}));

describe('Dashboard Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders dashboard with summary metrics, status chart, and category table on success', async () => {
    vi.spyOn(api, 'get').mockImplementation(async (endpoint: string) => {
      if (endpoint === 'analytics/submissions/summary') {
        return {
          total_submissions: 20,
          approved_submissions: 6,
          rejected_submissions: 6,
          pending_submissions: 4,
          draft_submissions: 4,
          total_documents: 10,
          approval_rate: 0.3,
          rejection_rate: 0.3,
        };
      }
      if (endpoint === 'analytics/submissions/by-status') {
        return [
          { status: 'APPROVED', submission_count: 6 },
          { status: 'REJECTED', submission_count: 6 },
          { status: 'PENDING_REVIEW', submission_count: 4 },
          { status: 'DRAFT', submission_count: 4 },
        ];
      }
      if (endpoint === 'analytics/submissions/by-category') {
        return [
          {
            category_key: 1,
            category_name: 'Hackathon',
            submission_count: 4,
            approved_count: 2,
            rejected_count: 1,
            pending_count: 1,
          },
        ];
      }
      return {};
    });

    render(<DashboardPage />);

    // Verify Heading
    expect(screen.getByRole('heading', { name: /analytics overview/i })).toBeInTheDocument();

    // Verify Summary Cards
    await waitFor(() => {
      expect(screen.getByText('20')).toBeInTheDocument(); // Total submissions
      expect(screen.getAllByText('30.0%').length).toBe(2); // Approval & rejection rate
      expect(screen.getByText('Total Submissions')).toBeInTheDocument();
      expect(screen.getByText('Evidence Documents')).toBeInTheDocument();
    });

    // Verify Status Section
    expect(screen.getByText(/submission status distribution/i)).toBeInTheDocument();

    // Verify Category Table
    expect(screen.getByText('Hackathon')).toBeInTheDocument();
  });

  it('handles API error state gracefully', async () => {
    vi.spyOn(api, 'get').mockRejectedValue(
      new ApiClientError(500, 'Internal warehouse query error')
    );

    render(<DashboardPage />);

    await waitFor(() => {
      const errorElements = screen.getAllByText(/internal warehouse query error/i);
      expect(errorElements.length).toBeGreaterThan(0);
    });
  });

  it('handles empty analytics data gracefully', async () => {
    vi.spyOn(api, 'get').mockImplementation(async (endpoint: string) => {
      if (endpoint === 'analytics/submissions/summary') {
        return {
          total_submissions: 0,
          approved_submissions: 0,
          rejected_submissions: 0,
          pending_submissions: 0,
          draft_submissions: 0,
          total_documents: 0,
          approval_rate: 0.0,
          rejection_rate: 0.0,
        };
      }
      if (endpoint === 'analytics/submissions/by-status') {
        return [];
      }
      if (endpoint === 'analytics/submissions/by-category') {
        return [];
      }
      return {};
    });

    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText(/no submissions found/i)).toBeInTheDocument();
      expect(screen.getByText(/no category data available/i)).toBeInTheDocument();
    });
  });
});
