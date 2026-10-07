import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import AcademicYearsPage from '@/app/dashboard/academic-years/page';
import DashboardLayout from '@/app/dashboard/layout';

import * as AuthContextModule from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  AcademicYear,
  AcademicYearCategory,
  Category,
  Semester,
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
  usePathname: () => '/dashboard/academic-years',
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

describe('HOD Academic Year, Semester & Category Configuration Suite', () => {
  const mockActiveYear: AcademicYear = {
    id: 'year-active-1',
    department_id: 'dept-cse-1',
    name: '2027-28',
    start_date: '2027-08-01',
    end_date: '2028-05-31',
    status: 'ACTIVE',
    created_at: '2027-01-01T00:00:00Z',
    updated_at: '2027-01-01T00:00:00Z',
  };

  const mockArchivedYear: AcademicYear = {
    id: 'year-archived-1',
    department_id: 'dept-cse-1',
    name: '2026-27',
    start_date: '2026-08-01',
    end_date: '2027-05-31',
    status: 'ARCHIVED',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  };

  const mockDraftYear: AcademicYear = {
    id: 'year-draft-1',
    department_id: 'dept-cse-1',
    name: '2028-29',
    start_date: '2028-08-01',
    end_date: '2029-05-31',
    status: 'DRAFT',
    created_at: '2028-01-01T00:00:00Z',
    updated_at: '2028-01-01T00:00:00Z',
  };

  const mockSemesters: Semester[] = [
    {
      id: 'sem-odd-1',
      academic_year_id: 'year-active-1',
      name: 'Odd Semester',
      code: 'ODD',
      start_date: '2027-08-01',
      end_date: '2027-12-31',
      status: 'ACTIVE',
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
    {
      id: 'sem-even-1',
      academic_year_id: 'year-active-1',
      name: 'Even Semester',
      code: 'EVEN',
      start_date: '2028-01-01',
      end_date: '2028-05-31',
      status: 'UPCOMING',
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
  ];

  const mockGlobalCategories: Category[] = [
    {
      id: 'cat-cert-1',
      name: 'Certification Course',
      code: 'CERTIFICATE',
      description: 'Online verified course completion certificate',
      is_active: true,
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
    {
      id: 'cat-paper-1',
      name: 'Research Publication',
      code: 'RESEARCH_PAPER',
      description: 'Peer-reviewed conference or journal publication',
      is_active: true,
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
  ];

  const mockYearCategories: AcademicYearCategory[] = [
    {
      id: 'yc-1',
      academic_year_id: 'year-active-1',
      category_id: 'cat-cert-1',
      is_enabled: true,
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
    {
      id: 'yc-2',
      academic_year_id: 'year-active-1',
      category_id: 'cat-paper-1',
      is_enabled: false,
      created_at: '2027-01-01T00:00:00Z',
      updated_at: '2027-01-01T00:00:00Z',
    },
  ];

  const setupAuth = (role: UserRole = 'HOD', email: string = 'dr.alan.turing@cddp.edu') => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      user: {
        id: 'user-hod-1',
        email,
        role,
        is_active: true,
        created_at: '2026-10-07T00:00:00Z',
      },
      token: 'mock-hod-token',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
      refreshUser: vi.fn(),
    });
  };

  const setupDefaultApiMocks = () => {
    vi.mocked(api.get).mockImplementation(async (endpoint: string) => {
      if (endpoint === '/academic-years') {
        return [mockActiveYear, mockArchivedYear] as any;
      }
      if (endpoint === '/academic-years/current') {
        return mockActiveYear as any;
      }
      if (endpoint.startsWith('/categories')) {
        return mockGlobalCategories as any;
      }
      if (endpoint === `/academic-years/${mockActiveYear.id}/semesters`) {
        return mockSemesters as any;
      }
      if (endpoint === `/academic-years/${mockArchivedYear.id}/semesters`) {
        return [
          {
            ...mockSemesters[0],
            academic_year_id: mockArchivedYear.id,
            status: 'CLOSED',
          },
        ] as any;
      }
      if (endpoint === `/academic-years/${mockActiveYear.id}/categories`) {
        return mockYearCategories as any;
      }
      if (endpoint === `/academic-years/${mockArchivedYear.id}/categories`) {
        return mockYearCategories as any;
      }
      return [] as any;
    });
  };

  beforeEach(() => {
    vi.clearAllMocks();
    setupAuth('HOD');
    setupDefaultApiMocks();
  });

  // -------------------------------------------------------------
  // Test 1: HOD sees Academic Year Config navigation
  // -------------------------------------------------------------
  it('1. HOD sees Academic Year Config navigation item', () => {
    setupAuth('HOD');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    const navItem = screen.getByRole('button', { name: /academic year config/i });
    expect(navItem).toBeInTheDocument();
    expect(screen.queryByText(/coming soon/i)).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 2: Student does not see it
  // -------------------------------------------------------------
  it('2. Student does NOT see Academic Year Config navigation item', () => {
    setupAuth('STUDENT', 'alice@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByRole('button', { name: /academic year config/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 3: Faculty does not see it
  // -------------------------------------------------------------
  it('3. Faculty does NOT see Academic Year Config navigation item', () => {
    setupAuth('FACULTY', 'dr.grace.hopper@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByRole('button', { name: /academic year config/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 4: Unauthorized role cannot use the page
  // -------------------------------------------------------------
  it('4. Unauthorized role renders access restricted notice on the page', () => {
    setupAuth('STUDENT', 'alice@cddp.edu');
    render(<AcademicYearsPage />);

    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText(/access restricted/i)).toBeInTheDocument();
    expect(screen.getByText(/restricted to department heads \(hod\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/create next academic year/i)).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 5: Academic years render
  // -------------------------------------------------------------
  it('5. renders list of academic years', async () => {
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByText(/academic years \(2\)/i)).toBeInTheDocument();
    });

    // Both years should be visible in the list
    expect(screen.getAllByText('2027-28').length).toBeGreaterThan(0);
    expect(screen.getByText('2026-27')).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 6: Active academic year is identified correctly
  // -------------------------------------------------------------
  it('6. active academic year is identified and highlighted in overview banner', async () => {
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByText('Current Active Year')).toBeInTheDocument();
    });

    expect(screen.getByText('Accepting Submissions')).toBeInTheDocument();
    expect(screen.getByText(/● Department Active Year/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 7: Archived year is visually read-only
  // -------------------------------------------------------------
  it('7. archived academic year displays read-only banner and disables controls', async () => {
    const user = userEvent.setup();
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByText('2026-27')).toBeInTheDocument();
    });

    // Select the archived year card
    const archivedBtn = screen.getByRole('button', { name: /2026-27/i });
    await user.click(archivedBtn);

    await waitFor(() => {
      expect(screen.getByText(/archived & read-only academic year/i)).toBeInTheDocument();
    });

    expect(
      screen.getByText(/this academic year is archived and its configuration is read-only/i)
    ).toBeInTheDocument();

    // Checkboxes should be disabled
    const checkboxes = screen.getAllByRole('checkbox');
    checkboxes.forEach((cb) => {
      expect(cb).toBeDisabled();
    });

    // Save button should be hidden
    expect(screen.queryByRole('button', { name: /save category configuration/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 8: Semester list renders
  // -------------------------------------------------------------
  it('8. renders semesters list with codes, names, and lifecycle states', async () => {
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByText(/semesters \(2\)/i)).toBeInTheDocument();
    });

    expect(screen.getByText('Odd Semester')).toBeInTheDocument();
    expect(screen.getByText('Even Semester')).toBeInTheDocument();
    expect(screen.getByText('ODD')).toBeInTheDocument();
    expect(screen.getByText('EVEN')).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 9: Category configuration renders
  // -------------------------------------------------------------
  it('9. category configuration renders table with global categories and toggles', async () => {
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByText('Enabled')).toBeInTheDocument();
    });

    expect(screen.getByRole('heading', { name: /category configuration/i })).toBeInTheDocument();
    expect(screen.getByText('CERTIFICATE')).toBeInTheDocument();
    expect(screen.getByText('Certification Course')).toBeInTheDocument();
    expect(screen.getByText('RESEARCH_PAPER')).toBeInTheDocument();
    expect(screen.getByText('Research Publication')).toBeInTheDocument();
    expect(screen.getByText('Disabled')).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 10: Create-next confirmation opens
  // -------------------------------------------------------------
  it('10. create-next confirmation modal opens with detailed transactional explanations', async () => {
    const user = userEvent.setup();
    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /create next academic year/i })).toBeInTheDocument();
    });

    const createBtn = screen.getByRole('button', { name: /create next academic year/i });
    await user.click(createBtn);

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /create next academic year/i })).toBeInTheDocument();
    expect(screen.getByText(/odd and even semesters will be provisioned/i)).toBeInTheDocument();
    expect(screen.getByText(/no submissions, documents, or student records are copied/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 11: Create-next mutation succeeds
  // -------------------------------------------------------------
  it('11. create-next mutation calls backend endpoint and displays success alert', async () => {
    const user = userEvent.setup();
    vi.mocked(api.post).mockResolvedValueOnce({
      ...mockDraftYear,
      semesters: mockSemesters,
    } as any);

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /create next academic year/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /create next academic year/i }));
    const confirmBtn = screen.getByRole('button', { name: /confirm & create next year/i });
    await user.click(confirmBtn);

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(`/academic-years/${mockActiveYear.id}/create-next`);
    });

    expect(await screen.findByRole('status')).toBeInTheDocument();
    expect(screen.getByText(/provisioned successfully/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 12: Create-next refreshes the academic-year list
  // -------------------------------------------------------------
  it('12. create-next refreshes the academic-year list from backend on success', async () => {
    const user = userEvent.setup();
    vi.mocked(api.post).mockResolvedValueOnce({
      ...mockDraftYear,
      semesters: mockSemesters,
    } as any);

    // Mock next GET to include the new draft year
    vi.mocked(api.get).mockImplementation(async (endpoint: string) => {
      if (endpoint === '/academic-years') {
        return [mockActiveYear, mockArchivedYear, mockDraftYear] as any;
      }
      if (endpoint === '/academic-years/current') return mockActiveYear as any;
      if (endpoint.startsWith('/categories')) return mockGlobalCategories as any;
      return mockSemesters as any;
    });

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /create next academic year/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /create next academic year/i }));
    await user.click(screen.getByRole('button', { name: /confirm & create next year/i }));

    await waitFor(() => {
      expect(screen.getByText(/academic years \(3\)/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText('2028-29').length).toBeGreaterThan(0);
  });

  // -------------------------------------------------------------
  // Test 13: Duplicate create-next request is prevented while loading
  // -------------------------------------------------------------
  it('13. prevents duplicate create-next requests while mutation is in progress', async () => {
    const user = userEvent.setup();
    let resolvePost: (val: any) => void = () => {};
    const pendingPromise = new Promise((resolve) => {
      resolvePost = resolve;
    });
    vi.mocked(api.post).mockReturnValueOnce(pendingPromise as any);

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /create next academic year/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /create next academic year/i }));
    const confirmBtn = screen.getByRole('button', { name: /confirm & create next year/i });
    await user.click(confirmBtn);

    // Button should be disabled during provisioning
    expect(confirmBtn).toBeDisabled();
    expect(screen.getByText('Provisioning...')).toBeInTheDocument();

    // Resolve
    resolvePost({ ...mockDraftYear, semesters: mockSemesters });
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });

  // -------------------------------------------------------------
  // Test 14: 403 handling
  // -------------------------------------------------------------
  it('14. handles HTTP 403 Forbidden error gracefully', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new ApiClientError(403, 'HOD can only manage their own department academic years.')
    );

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(
      screen.getByText(/hod can only manage their own department academic years/i)
    ).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 15: 409 handling
  // -------------------------------------------------------------
  it('15. handles HTTP 409 Conflict when next academic year already exists', async () => {
    const user = userEvent.setup();
    vi.mocked(api.post).mockRejectedValueOnce(
      new ApiClientError(409, "Academic year '2028-29' already exists for this department.")
    );

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /create next academic year/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /create next academic year/i }));
    await user.click(screen.getByRole('button', { name: /confirm & create next year/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/already exists for this department/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 16: 423 archived-year handling
  // -------------------------------------------------------------
  it('16. handles HTTP 423 Locked error when mutating protected record', async () => {
    const user = userEvent.setup();
    vi.mocked(api.patch).mockRejectedValueOnce(
      new ApiClientError(423, 'Parent academic year is ARCHIVED and immutable.')
    );

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /close semester/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /close semester/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/http 423 locked/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 17: Category configuration mutation succeeds when authorized
  // -------------------------------------------------------------
  it('17. category configuration mutation sends PUT request and updates successfully', async () => {
    const user = userEvent.setup();
    vi.mocked(api.put).mockResolvedValueOnce([
      { ...mockYearCategories[0], is_enabled: true },
      { ...mockYearCategories[1], is_enabled: true },
    ] as any);

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /save category configuration/i })).toBeInTheDocument();
    });

    // Toggle the disabled category
    const checkboxes = screen.getAllByRole('checkbox');
    await user.click(checkboxes[1]);

    // Save changes
    await user.click(screen.getByRole('button', { name: /save category configuration/i }));

    await waitFor(() => {
      expect(api.put).toHaveBeenCalledWith(
        `/academic-years/${mockActiveYear.id}/categories`,
        expect.objectContaining({
          categories: expect.arrayContaining([
            { category_id: 'cat-cert-1', is_enabled: true },
            { category_id: 'cat-paper-1', is_enabled: true },
          ]),
        })
      );
    });

    expect(screen.getByText(/category configuration saved successfully/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 18: Category configuration error handling
  // -------------------------------------------------------------
  it('18. handles category configuration error and shows error banner', async () => {
    const user = userEvent.setup();
    vi.mocked(api.put).mockRejectedValueOnce(
      new ApiClientError(500, 'Internal server error while saving category settings.')
    );

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /save category configuration/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /save category configuration/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/internal server error while saving category settings/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 19: Cross-department access is handled safely
  // -------------------------------------------------------------
  it('19. cross-department academic-year access returns 404 and displays safe error notice', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new ApiClientError(404, 'Academic year not found.')
    );

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/academic year not found/i)).toBeInTheDocument();
  });

  // -------------------------------------------------------------
  // Test 20: Retry/error-state behavior works
  // -------------------------------------------------------------
  it('20. retry action re-fetches academic-year data after initial failure', async () => {
    const user = userEvent.setup();
    vi.mocked(api.get).mockRejectedValueOnce(new Error('Network error on load.'));

    render(<AcademicYearsPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/network error on load/i)).toBeInTheDocument();

    // Reset mock to succeed on retry
    setupDefaultApiMocks();

    const retryBtn = screen.getByRole('button', { name: /retry/i });
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByText(/academic years \(2\)/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/network error on load/i)).not.toBeInTheDocument();
  });
});
