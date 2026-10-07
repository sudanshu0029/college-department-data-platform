import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DashboardLayout from '@/app/dashboard/layout';
import * as AuthContextModule from '@/context/AuthContext';
import { UserRole } from '@/types';

const mockPush = vi.fn();
const mockReplace = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
  }),
  usePathname: () => '/dashboard',
}));

describe('Role-Aware Navigation & Shell', () => {
  const mockLogout = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  const setupAuth = (role: UserRole, email: string = 'test@cddp.edu') => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      user: {
        id: 'user-1',
        email,
        role,
        is_active: true,
        created_at: '2026-10-07T00:00:00Z',
      },
      token: 'valid-token',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      logout: mockLogout,
      refreshUser: vi.fn(),
    });
  };

  it('renders student navigation and hides administrative options', () => {
    setupAuth('STUDENT', 'alice@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText('alice@cddp.edu')).toBeInTheDocument();
    expect(screen.getByText('STUDENT')).toBeInTheDocument();

    // Student should see
    expect(screen.getByText(/my submissions/i)).toBeInTheDocument();
    expect(screen.getByText(/overview & analytics/i)).toBeInTheDocument();

    // Student should NOT see
    expect(screen.queryByText(/institutional benchmarks/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/department review queue/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/academic year config/i)).not.toBeInTheDocument();
  });

  it('renders faculty navigation with review queue and hides admin benchmarks', () => {
    setupAuth('FACULTY', 'grace@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText('grace@cddp.edu')).toBeInTheDocument();
    expect(screen.getByText('FACULTY')).toBeInTheDocument();

    // Faculty should see
    expect(screen.getByText(/department review queue/i)).toBeInTheDocument();
    expect(screen.getByText(/student participation/i)).toBeInTheDocument();

    // Faculty should NOT see
    expect(screen.queryByText(/my submissions/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/institutional benchmarks/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/academic year config/i)).not.toBeInTheDocument();
  });

  it('renders HOD navigation with academic configuration', () => {
    setupAuth('HOD', 'alan@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText('alan@cddp.edu')).toBeInTheDocument();
    expect(screen.getByText('HOD')).toBeInTheDocument();

    // HOD should see
    expect(screen.getByText(/department review queue/i)).toBeInTheDocument();
    expect(screen.getByText(/academic year config/i)).toBeInTheDocument();

    // HOD should NOT see
    expect(screen.queryByText(/my submissions/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/institutional benchmarks/i)).not.toBeInTheDocument();
  });

  it('renders ADMIN navigation with institutional benchmarks', () => {
    setupAuth('ADMIN', 'admin@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText('admin@cddp.edu')).toBeInTheDocument();
    expect(screen.getByText('ADMIN')).toBeInTheDocument();

    // Admin should see
    expect(screen.getByText(/institutional benchmarks/i)).toBeInTheDocument();
    expect(screen.getByText(/student participation/i)).toBeInTheDocument();
    // Academic Year Config is HOD-only
    expect(screen.queryByText(/academic year config/i)).not.toBeInTheDocument();
  });

  it('triggers logout when Sign Out is clicked', async () => {
    const user = userEvent.setup();
    setupAuth('ADMIN');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    const signOutBtn = screen.getByRole('button', { name: /sign out from session/i });
    await user.click(signOutBtn);

    expect(mockLogout).toHaveBeenCalledTimes(1);
  });
});
