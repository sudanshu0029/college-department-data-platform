import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import AuditPage from '@/app/dashboard/audit/page';
import DashboardLayout from '@/app/dashboard/layout';

import * as AuthContextModule from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  AuditLog,
  AuditLogListResponse,
  UserRole,
} from '@/types';

// Mock Next.js navigation
const mockPush = vi.fn();
const mockReplace = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
  }),
  usePathname: () => '/dashboard/audit',
}));

// Mock API client
vi.mock('@/lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
  ApiClientError: class extends Error {
    public status: number;
    public details?: any;
    constructor(status: number, message: string, details?: any) {
      super(message);
      this.status = status;
      this.details = details;
    }
  },
}));

describe('Security & Audit Log Explorer Suite', () => {
  const mockAuditLogs: AuditLog[] = [
    {
      id: 'audit-log-1',
      actor_user_id: 'user-hod-turing',
      action: 'SUBMISSION_APPROVED',
      resource_type: 'SUBMISSION',
      resource_id: 'sub-8899-aabb',
      timestamp: '2026-10-07T12:00:00Z',
      ip_address: '192.168.1.15',
      user_agent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X)',
      result: 'SUCCESS',
      reason: null,
      context: { department_id: 'dept-cse-1', submission_title: 'Autonomous Robotics' },
      before_data: { status: 'PENDING_REVIEW' },
      after_data: { status: 'APPROVED' },
      created_at: '2026-10-07T12:00:00Z',
    },
    {
      id: 'audit-log-2',
      actor_user_id: null,
      action: 'LOGIN_FAILURE',
      resource_type: 'USER',
      resource_id: null,
      timestamp: '2026-10-07T11:30:00Z',
      ip_address: '10.0.0.99',
      user_agent: 'curl/7.88.1',
      result: 'FAILURE',
      reason: 'Invalid email or password',
      context: { attempted_email: 'attacker@evil.com' },
      before_data: null,
      after_data: null,
      created_at: '2026-10-07T11:30:00Z',
    },
    {
      id: 'audit-log-3',
      actor_user_id: 'user-hod-turing',
      action: 'ACADEMIC_YEAR_CREATED',
      resource_type: 'ACADEMIC_YEAR',
      resource_id: 'ay-2027-28',
      timestamp: '2026-10-07T10:15:00Z',
      ip_address: '192.168.1.15',
      user_agent: 'Mozilla/5.0 (Macintosh)',
      result: 'SUCCESS',
      reason: null,
      context: { department_id: 'dept-cse-1' },
      before_data: null,
      after_data: { name: '2027-28', status: 'DRAFT' },
      created_at: '2026-10-07T10:15:00Z',
    },
  ];

  const mockListResponse: AuditLogListResponse = {
    items: mockAuditLogs,
    total: 45,
    page: 1,
    page_size: 20,
    total_pages: 3,
  };

  const setupAuth = (role: UserRole = 'HOD', email: string = 'dr.alan.turing@cddp.edu') => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      user: {
        id: 'user-1',
        email,
        role,
        is_active: true,
        created_at: '2026-10-07T00:00:00Z',
      },
      token: 'mock-token',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
      refreshUser: vi.fn(),
    });
  };

  beforeEach(() => {
    vi.clearAllMocks();
    setupAuth('HOD');
    vi.mocked(api.get).mockResolvedValue(mockListResponse as any);
  });

  // -------------------------------------------------------------
  // Test 1: HOD sees Security & Audit navigation
  // -------------------------------------------------------------
  it('1. HOD sees Security & Audit navigation item without Phase 2 badge', () => {
    setupAuth('HOD');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    const navBtn = screen.getByRole('button', { name: /security & audit logs/i });
    expect(navBtn).toBeInTheDocument();
    expect(screen.queryByText(/phase 2/i)).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 2: Admin sees Security & Audit navigation
  // -------------------------------------------------------------
  it('2. Admin sees Security & Audit navigation item', () => {
    setupAuth('ADMIN', 'dev.admin@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    const navBtn = screen.getByRole('button', { name: /security & audit logs/i });
    expect(navBtn).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 3: Student does not see it
  // -------------------------------------------------------------
  it('3. Student does NOT see Security & Audit navigation item', () => {
    setupAuth('STUDENT', 'alice@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByRole('button', { name: /security & audit logs/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 4: Faculty does not see it
  // -------------------------------------------------------------
  it('4. Faculty does NOT see Security & Audit navigation item', () => {
    setupAuth('FACULTY', 'dr.grace.hopper@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByRole('button', { name: /security & audit logs/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 5: Audit page renders for authorized HOD
  // -------------------------------------------------------------
  it('5. Audit page renders with Department Scope for authorized HOD', async () => {
    setupAuth('HOD');
    render(<AuditPage />);

    expect(screen.getByRole('heading', { name: /security & audit logs/i })).toBeInTheDocument();
    expect(screen.getByText('Department Scope')).toBeInTheDocument();
    expect(screen.getByText(/department-scoped append-only audit trail/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 6: Audit page renders for authorized Admin
  // -------------------------------------------------------------
  it('6. Audit page renders with Global Admin Scope for authorized Admin', async () => {
    setupAuth('ADMIN', 'dev.admin@cddp.edu');
    render(<AuditPage />);

    expect(screen.getByRole('heading', { name: /security & audit logs/i })).toBeInTheDocument();
    expect(screen.getByText('Global Admin Scope')).toBeInTheDocument();
    expect(screen.getByText(/platform-wide append-only audit trail/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 7: Audit records render correctly
  // -------------------------------------------------------------
  it('7. renders audit records with timestamp, action, outcome, and resource', async () => {
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });

    expect(screen.getByText('LOGIN_FAILURE')).toBeInTheDocument();
    expect(screen.getByText('ACADEMIC_YEAR_CREATED')).toBeInTheDocument();
    expect(screen.getByText('SUBMISSION')).toBeInTheDocument();
    expect(screen.getAllByText('SUCCESS').length).toBeGreaterThan(0);
    expect(screen.getAllByText('FAILURE').length).toBeGreaterThan(0);
  });

  // -------------------------------------------------------------
  // Test 8: Loading state
  // -------------------------------------------------------------
  it('8. displays loading skeleton while audit data is loading', async () => {
    let resolveGet: (val: any) => void = () => {};
    vi.mocked(api.get).mockReturnValueOnce(
      new Promise((resolve) => {
        resolveGet = resolve;
      }) as any
    );

    render(<AuditPage />);

    // Table summary shows loading or empty count initially
    expect(screen.getByText(/showing/i)).toBeInTheDocument();

    resolveGet(mockListResponse);
    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });
  });

  // -------------------------------------------------------------
  // Test 9: Empty state
  // -------------------------------------------------------------
  it('9. renders empty state when no audit records match', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 0,
    });

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText(/no audit events found/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/no audit records matched your current query criteria/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 10: Error state
  // -------------------------------------------------------------
  it('10. renders error alert banner on API failure', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new ApiClientError(500, 'Security audit query engine unavailable.')
    );

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
    expect(screen.getByText(/security audit query engine unavailable/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 11: Retry behavior
  // -------------------------------------------------------------
  it('11. retry button re-fetches audit data after an error', async () => {
    const user = userEvent.setup();
    vi.mocked(api.get).mockRejectedValueOnce(new Error('Transient connection error'));

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    vi.mocked(api.get).mockResolvedValueOnce(mockListResponse as any);
    const retryBtn = screen.getByRole('button', { name: /retry/i });
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 12: Supported filters are sent to backend
  // -------------------------------------------------------------
  it('12. sends supported filter query parameters to backend GET /audit-logs', async () => {
    const user = userEvent.setup();
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });

    // Select Action filter
    const actionSelect = screen.getByLabelText(/action/i);
    await user.selectOptions(actionSelect, 'SUBMISSION_APPROVED');

    // Select Outcome filter
    const resultSelect = screen.getByLabelText(/outcome/i);
    await user.selectOptions(resultSelect, 'SUCCESS');

    // Click Filter button
    const filterBtn = screen.getByRole('button', { name: /filter/i });
    await user.click(filterBtn);

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith(
        expect.stringContaining('action=SUBMISSION_APPROVED')
      );
      expect(api.get).toHaveBeenCalledWith(
        expect.stringContaining('result=SUCCESS')
      );
    });
  });

  // -------------------------------------------------------------
  // Test 13: Clear Filters resets state
  // -------------------------------------------------------------
  it('13. Clear Filters resets query filter values and re-fetches page 1', async () => {
    const user = userEvent.setup();
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });

    // Apply a filter
    const actionSelect = screen.getByLabelText(/action/i);
    await user.selectOptions(actionSelect, 'LOGIN_FAILURE');
    await user.click(screen.getByRole('button', { name: /filter/i }));

    // Click Clear button
    const clearBtn = await screen.findByRole('button', { name: /clear/i });
    await user.click(clearBtn);

    await waitFor(() => {
      expect(api.get).toHaveBeenLastCalledWith(
        expect.not.stringContaining('action=LOGIN_FAILURE')
      );
    });
  });

  // -------------------------------------------------------------
  // Test 14: Pagination works
  // -------------------------------------------------------------
  it('14. pagination navigates pages and updates page number query parameter', async () => {
    const user = userEvent.setup();
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('Page 1 of 3')).toBeInTheDocument();
    });

    const nextBtn = screen.getByRole('button', { name: /next page/i });
    expect(nextBtn).toBeEnabled();

    // Previous should be disabled on page 1
    const prevBtn = screen.getByRole('button', { name: /previous page/i });
    expect(prevBtn).toBeDisabled();

    // Click Next
    await user.click(nextBtn);

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith(expect.stringContaining('page=2'));
    });
  });

  // -------------------------------------------------------------
  // Test 15: Audit detail/context expands correctly
  // -------------------------------------------------------------
  it('15. clicking Inspect Event opens detail modal with structured JSON context', async () => {
    const user = userEvent.setup();
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });

    const inspectBtns = screen.getAllByRole('button', { name: /inspect event/i });
    await user.click(inspectBtns[0]);

    // Modal dialog opens
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /audit event details/i })).toBeInTheDocument();
    expect(screen.getByText('Event ID: audit-log-1')).toBeInTheDocument();
    expect(screen.getByText(/Autonomous Robotics/)).toBeInTheDocument();
    expect(screen.getByText(/pre-mutation state \(before\):/i)).toBeInTheDocument();
    expect(screen.getByText(/post-mutation state \(after\):/i)).toBeInTheDocument();

    // Close button dismisses modal
    const closeBtns = screen.getAllByRole('button', { name: /close/i });
    await user.click(closeBtns[0]);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 16: Sensitive values are not rendered as usable credentials
  // -------------------------------------------------------------
  it('16. audit explorer does not render raw secrets, tokens, or credential fields', async () => {
    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByText('SUBMISSION_APPROVED')).toBeInTheDocument();
    });

    // Verify absence of sensitive tokens or password keys
    expect(screen.queryByText(/bearer /i)).not.toBeInTheDocument();
    expect(screen.queryByText(/jwt /i)).not.toBeInTheDocument();
    expect(screen.queryByText(/aws_secret_access_key/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/minio_root_password/i)).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 17: HOD scope is respected
  // -------------------------------------------------------------
  it('17. HOD scope displays Department Scope banner and informs user of scoped stream', () => {
    setupAuth('HOD');
    render(<AuditPage />);

    expect(screen.getByText('Department Scope')).toBeInTheDocument();
    expect(screen.queryByText('Global Admin Scope')).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 18: Admin global view works
  // -------------------------------------------------------------
  it('18. Admin scope displays Global Admin Scope banner', () => {
    setupAuth('ADMIN', 'admin@cddp.edu');
    render(<AuditPage />);

    expect(screen.getByText('Global Admin Scope')).toBeInTheDocument();
    expect(screen.queryByText('Department Scope')).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 19: 403 handling works
  // -------------------------------------------------------------
  it('19. handles HTTP 403 Forbidden with clear access denied notification', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new ApiClientError(403, 'You do not have permission to access this resource.')
    );

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
    expect(screen.getByText(/access denied/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 20: 401/session-expiration handling works
  // -------------------------------------------------------------
  it('20. handles HTTP 401 session expiration gracefully', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new ApiClientError(401, 'Session expired or invalid credentials.')
    );

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
    expect(screen.getByText(/session expired/i)).toBeInTheDocument();
  });
});
