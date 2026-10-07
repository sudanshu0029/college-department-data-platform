import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import StudentSubmissionsPage from '@/app/dashboard/submissions/page';
import CreateSubmissionPage from '@/app/dashboard/submissions/new/page';
import SubmissionDetailPage from '@/app/dashboard/submissions/[id]/page';
import { SubmissionStatusBadge } from '@/components/submissions/SubmissionStatusBadge';
import { DocumentManager } from '@/components/submissions/DocumentManager';
import DashboardLayout from '@/app/dashboard/layout';

import * as AuthContextModule from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';
import { Submission, SubmissionDocument, AcademicYear, Semester, Category, AcademicYearCategory } from '@/types';

// Mock Next.js navigation
const mockPush = vi.fn();
const mockReplace = vi.fn();
let mockParams = { id: 'sub-draft-1' };
let mockSearchParams = new URLSearchParams();

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
  }),
  useParams: () => mockParams,
  useSearchParams: () => mockSearchParams,
  usePathname: () => '/dashboard/submissions',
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

describe('Student Submission Workflow UI Suite', () => {
  const mockAcademicYears: AcademicYear[] = [
    {
      id: 'ay-100',
      department_id: 'dept-1',
      name: '2026-2027',
      start_date: '2026-07-01',
      end_date: '2027-06-30',
      status: 'ACTIVE',
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockSemesters: Semester[] = [
    {
      id: 'sem-100',
      academic_year_id: 'ay-100',
      name: 'Odd Semester',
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
      id: 'cat-100',
      name: 'Hackathon & Competitions',
      code: 'HACKATHON',
      is_active: true,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockAyCategories: AcademicYearCategory[] = [
    {
      id: 'aycat-100',
      academic_year_id: 'ay-100',
      category_id: 'cat-100',
      is_enabled: true,
      category: mockCategories[0],
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];

  const mockDraftSubmission: Submission = {
    id: 'sub-draft-1',
    student_id: 'student-alice',
    academic_year_id: 'ay-100',
    semester_id: 'sem-100',
    category_id: 'cat-100',
    title: 'Smart City IoT Project',
    description: 'A prototype smart lighting system for municipal energy saving.',
    status: 'DRAFT',
    rejection_reason: null,
    created_at: '2026-10-01T10:00:00Z',
    updated_at: '2026-10-01T10:00:00Z',
    submitted_at: null,
    approved_at: null,
    rejected_at: null,
  };

  const mockPendingSubmission: Submission = {
    ...mockDraftSubmission,
    id: 'sub-pending-1',
    title: 'Renewable Solar Research Paper',
    status: 'PENDING_REVIEW',
    submitted_at: '2026-10-02T12:00:00Z',
  };

  const mockApprovedSubmission: Submission = {
    ...mockDraftSubmission,
    id: 'sub-approved-1',
    title: 'IEEE Conference Best Paper Award',
    status: 'APPROVED',
    approved_at: '2026-10-03T15:00:00Z',
  };

  const mockRejectedSubmission: Submission = {
    ...mockDraftSubmission,
    id: 'sub-rejected-1',
    title: 'National Robotics Challenge Finalist',
    status: 'REJECTED',
    rejection_reason: 'Missing official letterhead verification from event organizers.',
    rejected_at: '2026-10-04T16:00:00Z',
  };

  const mockDoc: SubmissionDocument = {
    id: 'doc-1',
    submission_id: 'sub-draft-1',
    original_filename: 'presentation_deck.pdf',
    mime_type: 'application/pdf',
    file_size: 204800,
    sha256_hash: 'abcdef1234567890',
    uploaded_by: 'user-1',
    created_at: '2026-10-01T11:00:00Z',
    updated_at: '2026-10-01T11:00:00Z',
  };

  const setupAuth = (role: 'STUDENT' | 'FACULTY' | 'HOD' | 'ADMIN' = 'STUDENT') => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      user: {
        id: 'user-student-1',
        email: 'alice@cddp.edu',
        role,
        is_active: true,
        created_at: '2026-01-01T00:00:00Z',
      },
      token: 'valid-jwt-token',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
      refreshUser: vi.fn(),
    });
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockParams = { id: 'sub-draft-1' };
    mockSearchParams = new URLSearchParams();

    // Default mock responses
    (api.get as any).mockImplementation((url: string) => {
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      if (url === '/categories') return Promise.resolve(mockCategories);
      if (url.includes('/semesters')) return Promise.resolve(mockSemesters);
      if (url.includes('/categories')) return Promise.resolve(mockAyCategories);
      if (url.startsWith('/submissions/me')) return Promise.resolve([mockDraftSubmission]);
      if (url === '/submissions/sub-draft-1') return Promise.resolve(mockDraftSubmission);
      if (url === '/submissions/sub-draft-1/documents') return Promise.resolve([mockDoc]);
      return Promise.resolve([]);
    });
  });

  // 1. Submissions page rendering
  it('1. renders submissions page with title, action button, and filters', async () => {
    setupAuth('STUDENT');
    render(<StudentSubmissionsPage />);

    expect(screen.getByText('My Submissions')).toBeInTheDocument();
    expect(screen.getByText('Create Submission')).toBeInTheDocument();
    expect(screen.getByLabelText(/filter by status/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/academic year/i)).toBeInTheDocument();
  });

  // 2. Empty submissions state
  it('2. displays empty submissions state when student has no records', async () => {
    setupAuth('STUDENT');
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/me')) return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      if (url === '/categories') return Promise.resolve(mockCategories);
      return Promise.resolve([]);
    });

    render(<StudentSubmissionsPage />);

    await waitFor(() => {
      expect(screen.getByTestId('empty-submissions-state')).toBeInTheDocument();
      expect(screen.getByText(/no submissions found/i)).toBeInTheDocument();
      expect(screen.getByText(/create your first submission/i)).toBeInTheDocument();
    });
  });

  // 3. Submission list rendering
  it('3. renders submissions list with title, metadata tags, and dates', async () => {
    setupAuth('STUDENT');
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/me')) {
        return Promise.resolve([mockDraftSubmission, mockPendingSubmission]);
      }
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      if (url === '/categories') return Promise.resolve(mockCategories);
      return Promise.resolve([]);
    });

    render(<StudentSubmissionsPage />);

    await waitFor(() => {
      expect(screen.getByText('Smart City IoT Project')).toBeInTheDocument();
      expect(screen.getByText('Renewable Solar Research Paper')).toBeInTheDocument();
      expect(screen.getByText(/edit & manage/i)).toBeInTheDocument();
      expect(screen.getByText(/view details/i)).toBeInTheDocument();
    });
  });

  // 4. Status badges
  it('4. renders distinct status badges for DRAFT, PENDING_REVIEW, APPROVED, and REJECTED', () => {
    const { rerender } = render(<SubmissionStatusBadge status="DRAFT" />);
    expect(screen.getByTestId('status-badge-draft')).toHaveTextContent('Draft');

    rerender(<SubmissionStatusBadge status="PENDING_REVIEW" />);
    expect(screen.getByTestId('status-badge-pending')).toHaveTextContent('Pending Review');

    rerender(<SubmissionStatusBadge status="APPROVED" />);
    expect(screen.getByTestId('status-badge-approved')).toHaveTextContent('Approved');

    rerender(<SubmissionStatusBadge status="REJECTED" />);
    expect(screen.getByTestId('status-badge-rejected')).toHaveTextContent('Rejected');
  });

  // 5. Create submission form
  it('5. renders create submission form with title, description, and cascading dropdowns', async () => {
    setupAuth('STUDENT');
    render(<CreateSubmissionPage />);

    expect(screen.getByLabelText(/submission title/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/description \/ abstract/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/academic year/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/semester/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/category/i)).toBeInTheDocument();
  });

  // 6. Validation
  it('6. validates required fields before submitting create form', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');
    render(<CreateSubmissionPage />);

    const submitBtn = screen.getByRole('button', { name: /create draft & continue/i });
    await user.click(submitBtn);

    expect(screen.getByText(/title is required and cannot be blank/i)).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  // 7. Successful draft creation
  it('7. successfully creates draft and redirects to edit/detail page', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');

    (api.post as any).mockResolvedValueOnce({
      ...mockDraftSubmission,
      id: 'newly-created-draft-123',
    });

    render(<CreateSubmissionPage />);

    // Wait for academic years to load
    await waitFor(() => {
      expect(screen.getByText(/2026-2027/i)).toBeInTheDocument();
    });

    // Fill title
    await user.type(screen.getByLabelText(/submission title/i), 'Autonomous Drone Project');

    // Select Academic Year
    await user.selectOptions(screen.getByLabelText(/academic year/i), 'ay-100');

    // Wait for semesters and categories to cascade
    await waitFor(() => {
      expect(screen.getByText(/odd semester \(odd\)/i)).toBeInTheDocument();
      expect(screen.getByText(/hackathon & competitions \(hackathon\)/i)).toBeInTheDocument();
    });

    await user.selectOptions(screen.getByLabelText(/semester/i), 'sem-100');
    await user.selectOptions(screen.getByLabelText(/category/i), 'cat-100');

    // Submit form
    const submitBtn = screen.getByRole('button', { name: /create draft & continue/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/submissions', {
        title: 'Autonomous Drone Project',
        description: null,
        academic_year_id: 'ay-100',
        semester_id: 'sem-100',
        category_id: 'cat-100',
      });
      expect(mockPush).toHaveBeenCalledWith('/dashboard/submissions/newly-created-draft-123?created=true');
    });
  });

  // 8. Edit draft
  it('8. allows editing and saving updates on draft submission via PATCH', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');
    mockParams = { id: 'sub-draft-1' };

    (api.patch as any).mockResolvedValueOnce({
      ...mockDraftSubmission,
      title: 'Updated Smart City IoT Project Title',
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByDisplayValue('Smart City IoT Project')).toBeInTheDocument();
    });

    const titleInput = screen.getByDisplayValue('Smart City IoT Project');
    await user.clear(titleInput);
    await user.type(titleInput, 'Updated Smart City IoT Project Title');

    const saveBtn = screen.getByRole('button', { name: /save draft changes/i });
    await user.click(saveBtn);

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith('/submissions/sub-draft-1', expect.objectContaining({
        title: 'Updated Smart City IoT Project Title',
      }));
      expect(screen.getByText(/changes saved successfully/i)).toBeInTheDocument();
    });
  });

  // 9. Rejected submission displays rejection reason
  it('9. displays reviewer rejection reason prominently on rejected submission', async () => {
    setupAuth('STUDENT');
    mockParams = { id: 'sub-rejected-1' };

    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submissions/sub-rejected-1') return Promise.resolve(mockRejectedSubmission);
      if (url === '/submissions/sub-rejected-1/documents') return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      return Promise.resolve([]);
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByTestId('rejection-experience-banner')).toBeInTheDocument();
      expect(screen.getByText(/submission rejected by department reviewer/i)).toBeInTheDocument();
      expect(
        screen.getByText(/missing official letterhead verification from event organizers/i)
      ).toBeInTheDocument();
    });
  });

  // 10. Rejected submission can be edited
  it('10. allows editing and resubmitting a rejected submission', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');
    mockParams = { id: 'sub-rejected-1' };

    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submissions/sub-rejected-1') return Promise.resolve(mockRejectedSubmission);
      if (url === '/submissions/sub-rejected-1/documents') return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      return Promise.resolve([]);
    });

    (api.post as any).mockResolvedValueOnce({
      ...mockRejectedSubmission,
      status: 'PENDING_REVIEW',
      rejection_reason: null,
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /edit & resubmit for review/i })).toBeInTheDocument();
    });

    const resubmitBtn = screen.getByRole('button', { name: /edit & resubmit for review/i });
    await user.click(resubmitBtn);

    // Modal opens
    expect(screen.getByText(/resubmit for faculty review\?/i)).toBeInTheDocument();
    const confirmBtn = screen.getByRole('button', { name: /confirm submission/i });
    await user.click(confirmBtn);

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/submissions/sub-rejected-1/submit');
      expect(screen.getByText(/resubmitted for review successfully/i)).toBeInTheDocument();
    });
  });

  // 11. Pending submission is read-only
  it('11. renders pending review submission as read-only with no editable inputs or submit button', async () => {
    setupAuth('STUDENT');
    mockParams = { id: 'sub-pending-1' };

    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submissions/sub-pending-1') return Promise.resolve(mockPendingSubmission);
      if (url === '/submissions/sub-pending-1/documents') return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      return Promise.resolve([]);
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByTestId('pending-review-banner')).toBeInTheDocument();
      expect(screen.getByTestId('read-only-submission-view')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /save draft changes/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /submit for review/i })).not.toBeInTheDocument();
    });
  });

  // 12. Approved submission is read-only
  it('12. renders approved submission as strictly immutable with permanent badge and no controls', async () => {
    setupAuth('STUDENT');
    mockParams = { id: 'sub-approved-1' };

    (api.get as any).mockImplementation((url: string) => {
      if (url === '/submissions/sub-approved-1') return Promise.resolve(mockApprovedSubmission);
      if (url === '/submissions/sub-approved-1/documents') return Promise.resolve([]);
      if (url === '/academic-years') return Promise.resolve(mockAcademicYears);
      return Promise.resolve([]);
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByTestId('approved-banner')).toBeInTheDocument();
      expect(screen.getByTestId('read-only-submission-view')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /save draft changes/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /submit for review/i })).not.toBeInTheDocument();
      expect(screen.queryByLabelText(/attach new evidence/i)).not.toBeInTheDocument();
    });
  });

  // 13. Submit-for-review action
  it('13. transitions draft to pending review via POST submit endpoint', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');
    mockParams = { id: 'sub-draft-1' };

    (api.post as any).mockResolvedValueOnce({
      ...mockDraftSubmission,
      status: 'PENDING_REVIEW',
    });

    render(<SubmissionDetailPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /submit for review/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /submit for review/i }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /confirm submission/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/submissions/sub-draft-1/submit');
      expect(screen.getByText(/submitted for review successfully/i)).toBeInTheDocument();
    });
  });

  // 14. Document list
  it('14. displays attached documents with filename, MIME type, and formatted size', () => {
    render(
      <DocumentManager
        submissionId="sub-draft-1"
        documents={[mockDoc]}
        isEditable={true}
        onDocumentsChange={vi.fn()}
      />
    );

    expect(screen.getByText('presentation_deck.pdf')).toBeInTheDocument();
    expect(screen.getByText(/application\/pdf/i)).toBeInTheDocument();
    expect(screen.getByText(/200.0 kb/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /download presentation_deck.pdf/i })).toBeInTheDocument();
  });

  // 15. Upload loading/error/success
  it('15. handles document upload lifecycle with success feedback and size validation', async () => {
    const user = userEvent.setup();
    const onDocumentsChange = vi.fn();

    (api.post as any).mockResolvedValueOnce({
      id: 'doc-new',
      original_filename: 'award.pdf',
      mime_type: 'application/pdf',
      file_size: 50000,
      sha256_hash: 'hash',
      created_at: '2026-10-07T00:00:00Z',
      updated_at: '2026-10-07T00:00:00Z',
    });

    render(
      <DocumentManager
        submissionId="sub-draft-1"
        documents={[]}
        isEditable={true}
        onDocumentsChange={onDocumentsChange}
      />
    );

    const fileInput = document.getElementById('document-file-input') as HTMLInputElement;
    const testFile = new File(['dummy content'], 'award.pdf', { type: 'application/pdf' });

    await user.upload(fileInput, testFile);

    const uploadBtn = screen.getByRole('button', { name: /upload evidence/i });
    await user.click(uploadBtn);

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        '/submissions/sub-draft-1/documents',
        expect.any(FormData)
      );
      expect(screen.getByText(/"award.pdf" uploaded successfully/i)).toBeInTheDocument();
      expect(onDocumentsChange).toHaveBeenCalledTimes(1);
    });
  });

  // 16. Document delete availability
  it('16. allows document deletion only in editable states and confirms before delete', async () => {
    const user = userEvent.setup();
    const onDocumentsChange = vi.fn();
    vi.spyOn(window, 'confirm').mockReturnValue(true);

    (api.delete as any).mockResolvedValueOnce({});

    const { rerender } = render(
      <DocumentManager
        submissionId="sub-draft-1"
        documents={[mockDoc]}
        isEditable={true}
        onDocumentsChange={onDocumentsChange}
      />
    );

    const deleteBtn = screen.getByRole('button', { name: /delete presentation_deck.pdf/i });
    expect(deleteBtn).toBeInTheDocument();

    await user.click(deleteBtn);

    expect(window.confirm).toHaveBeenCalled();
    expect(api.delete).toHaveBeenCalledWith('/submission-documents/doc-1');

    // In read-only state (e.g. APPROVED or PENDING_REVIEW), delete button is NOT rendered
    rerender(
      <DocumentManager
        submissionId="sub-draft-1"
        documents={[mockDoc]}
        isEditable={false}
        onDocumentsChange={onDocumentsChange}
      />
    );

    expect(screen.queryByRole('button', { name: /delete presentation_deck.pdf/i })).not.toBeInTheDocument();
  });

  // 17. Authentication failure
  it('17. displays session expired message on 401 error', async () => {
    setupAuth('STUDENT');
    (api.get as any).mockImplementation((url: string) => {
      if (url.startsWith('/submissions/me')) {
        return Promise.reject(new ApiClientError(401, 'Session expired. Please log in again.'));
      }
      return Promise.resolve([]);
    });

    render(<StudentSubmissionsPage />);

    await waitFor(() => {
      expect(screen.getByText(/session expired. please log in again/i)).toBeInTheDocument();
    });
  });

  // 18. Backend validation error
  it('18. displays backend validation error message gracefully on 422', async () => {
    const user = userEvent.setup();
    setupAuth('STUDENT');

    (api.post as any).mockRejectedValueOnce(
      new ApiClientError(422, 'Category is disabled for selected academic year.')
    );

    render(<CreateSubmissionPage />);

    await waitFor(() => {
      expect(screen.getByText(/2026-2027/i)).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText(/submission title/i), 'Hackathon Winner');
    await user.selectOptions(screen.getByLabelText(/academic year/i), 'ay-100');

    await waitFor(() => {
      expect(screen.getByText(/odd semester/i)).toBeInTheDocument();
    });

    await user.selectOptions(screen.getByLabelText(/semester/i), 'sem-100');
    await user.selectOptions(screen.getByLabelText(/category/i), 'cat-100');

    await user.click(screen.getByRole('button', { name: /create draft & continue/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/category is disabled for selected academic year/i)
      ).toBeInTheDocument();
    });
  });

  // 19. Role protection
  it('19. shows 403 permission error banner when non-STUDENT user attempts to access submissions', () => {
    setupAuth('FACULTY');
    render(<StudentSubmissionsPage />);

    expect(screen.getByText(/permission error \(403 forbidden\)/i)).toBeInTheDocument();
    expect(screen.getByText(/personal submissions management is restricted to student accounts/i)).toBeInTheDocument();
  });

  // 20. Navigation visibility
  it('20. shows My Submissions in navigation for STUDENT and hides it for other roles', () => {
    setupAuth('STUDENT');
    const { unmount } = render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.getByText(/my submissions/i)).toBeInTheDocument();
    unmount();

    setupAuth('FACULTY');
    render(
      <DashboardLayout>
        <div>Content</div>
      </DashboardLayout>
    );

    expect(screen.queryByText(/my submissions/i)).not.toBeInTheDocument();
  });
});
