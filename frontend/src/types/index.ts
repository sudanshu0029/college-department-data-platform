export type UserRole = 'STUDENT' | 'FACULTY' | 'HOD' | 'ADMIN';

export interface User {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface SubmissionSummary {
  total_submissions: number;
  approved_submissions: number;
  rejected_submissions: number;
  pending_submissions: number;
  draft_submissions: number;
  total_documents: number;
  approval_rate: number;
  rejection_rate: number;
}

export interface SubmissionStatusCount {
  status: string;
  submission_count: number;
}

export interface CategorySubmissionCount {
  category_key: number;
  category_name: string;
  submission_count: number;
  approved_count: number;
  rejected_count: number;
  pending_count: number;
}

export interface DepartmentSubmissionStats {
  department_code: string;
  department_name: string;
  submission_count: number;
  approved_count: number;
  rejected_count: number;
  pending_count: number;
  total_documents: number;
}

export interface StudentParticipation {
  student_key: number;
  student_id?: string;
  student_name?: string;
  department?: string;
  submission_count: number;
  approved_count: number;
  rejected_count: number;
  pending_count: number;
}

export interface ApiErrorResponse {
  detail?: string | { msg?: string; [key: string]: any }[] | any;
  message?: string;
}

export type SubmissionStatus = 'DRAFT' | 'PENDING_REVIEW' | 'APPROVED' | 'REJECTED';

export interface Submission {
  id: string;
  student_id: string;
  academic_year_id: string;
  semester_id: string;
  category_id: string;
  title: string;
  description: string | null;
  status: SubmissionStatus;
  rejection_reason: string | null;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  approved_at: string | null;
  rejected_at: string | null;
}

export interface SubmissionCreateRequest {
  academic_year_id: string;
  semester_id: string;
  category_id: string;
  title: string;
  description?: string | null;
}

export interface SubmissionUpdateRequest {
  academic_year_id?: string;
  semester_id?: string;
  category_id?: string;
  title?: string;
  description?: string | null;
}

export interface SubmissionDocument {
  id: string;
  submission_id: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  uploaded_by?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SubmissionDocumentDownloadResponse {
  download_url: string;
  expires_in: number;
}

export interface AcademicYear {
  id: string;
  department_id: string;
  name: string;
  start_date: string;
  end_date: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Semester {
  id: string;
  academic_year_id: string;
  name: string;
  code: string;
  start_date: string;
  end_date: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Category {
  id: string;
  name: string;
  code: string;
  description?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AcademicYearCategory {
  id: string;
  academic_year_id: string;
  category_id: string;
  is_enabled: boolean;
  category?: Category | null;
  created_at: string;
  updated_at: string;
}

export interface StudentProfile {
  id: string;
  user_id: string;
  department_id: string;
  roll_number: string;
  first_name: string;
  last_name: string;
  admission_year: number;
  graduation_year?: number | null;
}

export interface Department {
  id: string;
  name: string;
  code: string;
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface SubmissionRejectRequest {
  reason: string;
}

export type AcademicYearStatus = 'DRAFT' | 'ACTIVE' | 'ARCHIVED';
export type SemesterStatus = 'UPCOMING' | 'ACTIVE' | 'CLOSED';
export type SemesterCode = 'ODD' | 'EVEN';

export interface AcademicYearWithSemesters extends AcademicYear {
  semesters: Semester[];
}

export interface AcademicYearCategoryConfigItem {
  category_id: string;
  is_enabled: boolean;
}

export interface AcademicYearCategoryConfigPayload {
  categories: AcademicYearCategoryConfigItem[];
}

export interface AcademicYearStatusUpdatePayload {
  status: AcademicYearStatus;
}

export interface SemesterUpdatePayload {
  name?: string;
  start_date?: string;
  end_date?: string;
  status?: SemesterStatus;
}

export type AuditActionType =
  | 'LOGIN_SUCCESS'
  | 'LOGIN_FAILURE'
  | 'LOGOUT'
  | 'ACADEMIC_YEAR_CREATED'
  | 'ACADEMIC_YEAR_UPDATED'
  | 'ACADEMIC_YEAR_STATUS_CHANGED'
  | 'ACADEMIC_YEAR_NEXT_CREATED'
  | 'SEMESTER_CREATED'
  | 'SEMESTER_UPDATED'
  | 'SEMESTER_STATUS_CHANGED'
  | 'CATEGORY_CREATED'
  | 'CATEGORY_UPDATED'
  | 'CATEGORY_STATUS_CHANGED'
  | 'ACADEMIC_YEAR_CATEGORY_CONFIGURED'
  | 'SUBMISSION_CREATED'
  | 'SUBMISSION_UPDATED'
  | 'SUBMISSION_SUBMITTED'
  | 'SUBMISSION_APPROVED'
  | 'SUBMISSION_REJECTED'
  | 'DOCUMENT_UPLOADED'
  | 'DOCUMENT_DOWNLOADED'
  | 'DOCUMENT_DELETED'
  | 'DEPARTMENT_CREATED'
  | 'DEPARTMENT_UPDATED'
  | 'STUDENT_PROFILE_CREATED'
  | 'STUDENT_PROFILE_UPDATED'
  | 'FACULTY_PROFILE_CREATED'
  | 'FACULTY_PROFILE_UPDATED'
  | 'UNAUTHORIZED_ACCESS_ATTEMPT'
  | string;

export type AuditResultType = 'SUCCESS' | 'FAILURE' | string;

export interface AuditLog {
  id: string;
  actor_user_id: string | null;
  action: AuditActionType;
  resource_type: string;
  resource_id: string | null;
  timestamp: string;
  ip_address: string | null;
  user_agent: string | null;
  result: AuditResultType;
  reason: string | null;
  before_data: Record<string, any> | null;
  after_data: Record<string, any> | null;
  context: Record<string, any> | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLog[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AuditLogQueryParams {
  actor_user_id?: string;
  action?: string;
  resource_type?: string;
  resource_id?: string;
  result?: string;
  start_date?: string;
  end_date?: string;
  page?: number;
  page_size?: number;
}
