import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import ReviewQueuePage from '@/app/dashboard/review/page';
import SubmissionReviewPage from '@/app/dashboard/review/[id]/page';
import DashboardLayout from '@/app/dashboard/layout';

import * as AuthContextModule from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import {
  Submission,
  SubmissionDocument,
  StudentProfile,
  AcademicYear,
  Semester,
  Category,
  UserRole,
} from '@/types';

// Mock Next.js navigation
const mockPush = vi.fn();
const mockReplace = vi.fn();
let mockParams = { id: 'sub-review-1' };
let mockSearchParams = new URLSearchParams();

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
  }),
  useParams: () => mockParams,
  useSearchParams: () => mockSearchParams,
  usePathname: () => '/dashboard/review',
}));

// Mock API client
vi.mock('@/lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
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

describe('Faculty / HOD Review Queue & Approval Workflow UI Suite', () => {
  const mockStudent: StudentProfile = {
    id: 'student-charlie-id',
    user_id: 'user-charlie',
    department_id: 'dept-cse-id',
    roll_number: 'CSE-2026-042',
    first_name: 'Charlie',
    last_name: 'Brown',
    admission_year: 2024,
    graduation_year: 2028,
  };

  const mockAcademicYears: AcademicYear[] = [
    {
      id: 'ay-2026-id',
      department_id: 'dept-cse-id',
      name: '2026-27',
      start_date: '2026-07-01',
      end_date: '2027-06-30',
      status: 'ACTIVE',
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockSemesters: Semester[] = [
    {
      id: 'sem-odd-id',
      academic_year_id: 'ay-2026-id',
      name: 'Odd Semester 2026-27',
      code: 'ODD',
      start_date: '2026-07-01',
      end_date: '2026-12-31',
      status: 'ACTIVE',
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockCategories: Category[] = [
    {
      id: 'cat-hackathon-id',
      name: 'Hackathon & Competitions',
      code: 'HACKATHON',
      description: 'National and state hackathons',
      is_active: true,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockPendingSubmission: Submission = {
    id: 'sub-review-1',
    student_id: 'student-charlie-id',
    academic_year_id: 'ay-2026-id',
    semester_id: 'sem-odd-id',
    category_id: 'cat-hackathon-id',
    title: 'Smart Agriculture Sensor Network',
    description: 'An automated IoT sensor network prototype monitoring crop soil moisture.',
    status: 'PENDING_REVIEW',
    rejection_reason: null,
    created_at: '2026-10-01T09:00:00Z',
    updated_at: '2026-10-02T10:00:00Z',
    submitted_at: '2026-10-02T10:00:00Z',
    approved_at: null,
    rejected_at: null,
  };

  const mockApprovedSubmission: Submission = {
    ...mockPendingSubmission,
    id: 'sub-approved-1',
    status: 'APPROVED',
    approved_at: '2026-10-03T11:00:00Z',
  };

  const mockRejectedSubmission: Submission = {
    ...mockPendingSubmission,
    id: 'sub-rejected-1',
    status: 'REJECTED',
    rejection_reason: 'Missing official IEEE attendance certificate and proof of presentation.',
    rejected_at: '2026-10-04T12:00:00Z',
  };

  const mockDoc: SubmissionDocument = {
    id: 'doc-review-1',
    submission_id: 'sub-review-1',
    original_filename: 'sensor_specs.pdf',
    mime_type: 'application/pdf',
    file_size: 153600,
    sha256_hash: '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
    uploaded_by: 'user-charlie',
    created_at: '2026-10-02T09:30:00Z',
    updated_at: '2026-10-02T09:30:00Z',
  };

  const setupAuth = (role: UserRole = 'FACULTY', email: string = 'faculty@cddp.edu') => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      user: {
        id: 'user-reviewer-1',
        email,
        role,
        is_active: true,
        created_at: '2026-01-01T00:00:00Z',
      },
      token: 'valid-reviewer-token',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
      refreshUser: vi.fn(),
    });
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockParams = { id: 'sub-review-1' };
    mockSearchParams = new URLSearchParams();

    // Default API mocks
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/review')) return Promise.resolve([mockPendingSubmission]);
      if (url === '/submissions/sub-review-1') return Promise.resolve(mockPendingSubmission);
      if (url === '/submissions/sub-review-1/documents') return Promise.resolve([mockDoc]);
      if (url === '/students/student-charlie-id') return Promise.resolve(mockStudent);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      if (url.includes('/semesters')) return Promise.resolve(mockSemesters);
      if (url === '/categories') return Promise.resolve(mockCategories);
      return Promise.resolve([]);
    });
  });

  // 1. Faculty sees Review Queue navigation
  it('1. displays Review Queue navigation item for FACULTY role', () => {
    setupAuth('FACULTY');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText(/department review queue/i)).toBeInTheDocument();
  });

  // 2. Student does not see Review Queue navigation
  it('2. hides Review Queue navigation item for STUDENT role', () => {
    setupAuth('STUDENT', 'student@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByText(/department review queue/i)).not.toBeInTheDocument();
  });

  // 3. HOD sees Review Queue navigation
  it('3. displays Review Queue navigation item for HOD role', () => {
    setupAuth('HOD', 'hod@cddp.edu');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText(/department review queue/i)).toBeInTheDocument();
  });

  // 4. Review queue renders submissions
  it('4. renders review queue submissions with title, student identity, and category', async () => {
    setupAuth('FACULTY');
    render(<ReviewQueuePage />);

    await waitFor(() => {
      expect(screen.getByText('Smart Agriculture Sensor Network')).toBeInTheDocument();
      expect(screen.getByText(/charlie brown \(cse-2026-042\)/i)).toBeInTheDocument();
      expect(screen.getAllByText(/hackathon & competitions/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/review & decide →/i)).toBeInTheDocument();
    });
  });

  // 5. Review queue loading state
  it('5. displays loading skeleton while fetching submissions', () => {
    setupAuth('FACULTY');
    (api.get as any).mockReturnValue(new Promise(() => {})); // Never resolves

    render(<ReviewQueuePage />);

    expect(screen.getByTestId('review-queue-loading')).toBeInTheDocument();
  });

  // 6. Review queue empty state
  it('6. displays empty review queue state when no submissions are pending', async () => {
    setupAuth('FACULTY');
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/review')) return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      if (url === '/categories') return Promise.resolve(mockCategories);
      return Promise.resolve([]);
    });

    render(<ReviewQueuePage />);

    await waitFor(() => {
      expect(screen.getByTestId('empty-review-queue')).toBeInTheDocument();
      expect(screen.getByText(/no submissions pending review/i)).toBeInTheDocument();
    });
  });

  // 7. Review queue error state
  it('7. displays error banner when fetching review queue fails', async () => {
    setupAuth('FACULTY');
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/review')) {
        return Promise.reject(new ApiClientError(500, 'Internal server error fetching review queue.'));
      }
      return Promise.resolve([]);
    });

    render(<ReviewQueuePage />);

    await waitFor(() => {
      expect(screen.getByText(/internal server error fetching review queue/i)).toBeInTheDocument();
    });
  });

  // 8. Review queue retry behavior
  it('8. retries loading submissions when Retry button is clicked', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');

    let attempt = 0;
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/review')) {
        attempt++;
        if (attempt === 1) {
          return Promise.reject(new ApiClientError(500, 'Temporary connection failure.'));
        }
        return Promise.resolve([mockPendingSubmission]);
      }
      return Promise.resolve([]);
    });

    render(<ReviewQueuePage />);

    await waitFor(() => {
      expect(screen.getByText(/temporary connection failure/i)).toBeInTheDocument();
    });

    const retryBtn = screen.getByRole('button', { name: /retry/i });
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByText('Smart Agriculture Sensor Network')).toBeInTheDocument();
    });
  });

  // 9. Review submission detail renders metadata
  it('9. renders complete submission detail metadata and student profile information', async () => {
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByText('Smart Agriculture Sensor Network')).toBeInTheDocument();
      expect(screen.getByText('Charlie Brown')).toBeInTheDocument();
      expect(screen.getByText(/cse-2026-042/i)).toBeInTheDocument();
      expect(screen.getByText('2026-27')).toBeInTheDocument();
      expect(screen.getByText('Hackathon & Competitions')).toBeInTheDocument();
      expect(
        screen.getByText(/an automated iot sensor network prototype monitoring crop soil moisture/i)
      ).toBeInTheDocument();
    });
  });

  // 10. Evidence documents render
  it('10. renders evidence documents with filename, MIME type, and formatted size', async () => {
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByText('sensor_specs.pdf')).toBeInTheDocument();
      expect(screen.getByText(/application\/pdf/i)).toBeInTheDocument();
      expect(screen.getByText(/150.0 kb/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /download sensor_specs.pdf/i })).toBeInTheDocument();
    });
  });

  // 11. Document download action works
  it('11. fetches presigned URL and triggers download when Download Document is clicked', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');
    const windowOpenSpy = vi.spyOn(window, 'open').mockImplementation(() => null);

    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submission-documents/doc-review-1/download') {
        return Promise.resolve({
          download_url: 'https://minio.cddp.internal/download-presigned-url-123',
          expires_in: 900,
        });
      }
      if (url === '/submissions/sub-review-1') return Promise.resolve(mockPendingSubmission);
      if (url === '/submissions/sub-review-1/documents') return Promise.resolve([mockDoc]);
      if (url === '/students/student-charlie-id') return Promise.resolve(mockStudent);
      return Promise.resolve([]);
    });

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /download sensor_specs.pdf/i })).toBeInTheDocument();
    });

    const downloadBtn = screen.getByRole('button', { name: /download sensor_specs.pdf/i });
    await user.click(downloadBtn);

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/submission-documents/doc-review-1/download');
      expect(windowOpenSpy).toHaveBeenCalledWith(
        'https://minio.cddp.internal/download-presigned-url-123',
        '_blank',
        'noopener,noreferrer'
      );
    });
  });

  // 12. Approve confirmation modal opens
  it('12. opens confirmation modal warning about immutability when Approve is clicked', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /approve submission/i })).toBeInTheDocument();
    });

    const approveBtn = screen.getByRole('button', { name: /approve submission/i });
    await user.click(approveBtn);

    expect(screen.getByRole('dialog', { name: /confirm submission approval/i })).toBeInTheDocument();
    expect(screen.getByText(/approval marks this record as officially verified and permanently immutable/i)).toBeInTheDocument();
  });

  // 13. Approval succeeds and changes state to APPROVED
  it('13. approves submission via POST endpoint and transitions UI to APPROVED immutable state', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');

    (api.post as any).mockResolvedValueOnce(mockApprovedSubmission);

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /approve submission/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /approve submission/i }));
    await user.click(screen.getByRole('button', { name: /confirm approval/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/submissions/sub-review-1/approve');
      expect(screen.getByTestId('reviewer-approved-banner')).toBeInTheDocument();
      expect(screen.getByText(/submission approved successfully/i)).toBeInTheDocument();
      expect(screen.queryByTestId('reviewer-actions')).not.toBeInTheDocument();
    });
  });

  // 14. Approval error handling
  it('14. handles approval error response gracefully without crashing', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');

    (api.post as any).mockRejectedValueOnce(
      new ApiClientError(403, 'Permission denied: You cannot approve submissions in this department.')
    );

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /approve submission/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /approve submission/i }));
    await user.click(screen.getByRole('button', { name: /confirm approval/i }));

    await waitFor(() => {
      expect(screen.getByText(/permission denied: you cannot approve submissions in this department/i)).toBeInTheDocument();
    });
  });

  // 15. Reject confirmation/modal opens
  it('15. opens rejection modal with textarea and character counter when Reject is clicked', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /reject/i }));

    expect(screen.getByRole('dialog', { name: /reject submission/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/rejection rationale/i)).toBeInTheDocument();
    expect(screen.getByText(/minimum 10 non-whitespace characters required/i)).toBeInTheDocument();
  });

  // 16. Reject validation blocks empty reason
  it('16. disables confirm rejection button when reason is empty', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /reject/i }));

    const confirmRejectBtn = screen.getByRole('button', { name: /confirm rejection/i });
    expect(confirmRejectBtn).toBeDisabled();
    expect(api.post).not.toHaveBeenCalled();
  });

  // 17. Reject validation blocks reason shorter than 10 characters
  it('17. blocks submission when rejection reason is shorter than 10 characters', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');
    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /reject/i }));

    const textarea = screen.getByLabelText(/rejection rationale/i);
    await user.type(textarea, 'Too short'); // 9 characters

    const confirmRejectBtn = screen.getByRole('button', { name: /confirm rejection/i });
    expect(confirmRejectBtn).toBeDisabled();
    expect(screen.getByText('9 characters')).toBeInTheDocument();
  });

  // 18. Rejection succeeds and displays REJECTED state
  it('18. submits valid rejection reason via POST and updates UI to REJECTED state', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');

    (api.post as any).mockResolvedValueOnce({
      ...mockPendingSubmission,
      status: 'REJECTED',
      rejection_reason: 'Project documentation lacks official faculty mentor signoff.',
    });

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /reject/i }));

    const textarea = screen.getByLabelText(/rejection rationale/i);
    await user.type(
      textarea,
      'Project documentation lacks official faculty mentor signoff.'
    );

    const confirmRejectBtn = screen.getByRole('button', { name: /confirm rejection/i });
    expect(confirmRejectBtn).not.toBeDisabled();
    await user.click(confirmRejectBtn);

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/submissions/sub-review-1/reject', {
        reason: 'Project documentation lacks official faculty mentor signoff.',
      });
      expect(screen.getByTestId('reviewer-rejected-banner')).toBeInTheDocument();
      expect(
        screen.getByText(/project documentation lacks official faculty mentor signoff/i)
      ).toBeInTheDocument();
      expect(screen.queryByTestId('reviewer-actions')).not.toBeInTheDocument();
    });
  });

  // 19. Approved submission has no reviewer mutation controls
  it('19. hides approve and reject buttons when submission is already in APPROVED state', async () => {
    setupAuth('FACULTY');
    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submissions/sub-review-1') return Promise.resolve(mockApprovedSubmission);
      if (url === '/submissions/sub-review-1/documents') return Promise.resolve([mockDoc]);
      if (url === '/students/student-charlie-id') return Promise.resolve(mockStudent);
      return Promise.resolve([]);
    });

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByTestId('reviewer-approved-banner')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /approve submission/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /reject/i })).not.toBeInTheDocument();
    });
  });

  // 20. Concurrent/stale mutation error refreshes the submission
  it('20. refreshes submission state when concurrent mutation error 409 Conflict occurs', async () => {
    const user = userEvent.setup();
    setupAuth('FACULTY');

    (api.post as any).mockRejectedValueOnce(
      new ApiClientError(
        409,
        "Cannot approve submission with status 'APPROVED'. Only PENDING_REVIEW submissions can be approved."
      )
    );

    render(<SubmissionReviewPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /approve submission/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /approve submission/i }));
    await user.click(screen.getByRole('button', { name: /confirm approval/i }));

    await waitFor(() => {
      expect(screen.getByText(/submission status changed concurrently/i)).toBeInTheDocument();
      // Verifies that reload was triggered
      expect(api.get).toHaveBeenCalledWith('/submissions/sub-review-1');
    });
  });
});
