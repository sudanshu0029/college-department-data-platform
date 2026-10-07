# Role & Permission Matrix (RPM)
## College Departmental Data Platform (CDDP)

**Document Version:** 1.0.0  
**Status:** Baseline Specification  
**Target Architecture:** FastAPI + PostgreSQL (OLTP `cddp_core` / OLAP `cddp_analytics`) + S3/MinIO Object Storage + Next.js/React  
**File Reference:** `02_Role_Permission_Matrix.md`  

---

## Table of Contents
1. [Purpose](#1-purpose)
2. [Role Definitions](#2-role-definitions)
3. [Permission Model](#3-permission-model)
4. [Complete Role-Permission Matrix](#4-complete-role-permission-matrix)
5. [Student Permissions](#5-student-permissions)
6. [Faculty Permissions](#6-faculty-permissions)
7. [HOD Permissions](#7-hod-permissions)
8. [Admin Permissions](#8-admin-permissions)
9. [Document Access Rules](#9-document-access-rules)
10. [Approval Workflow Permissions](#10-approval-workflow-permissions)
11. [Academic-Year Permissions](#11-academic-year-permissions)
12. [Analytics Permissions](#12-analytics-permissions)
13. [Report-Generation Permissions](#13-report-generation-permissions)
14. [Audit-Log Permissions](#14-audit-log-permissions)
15. [Security Rules](#15-security-rules)
16. [Historical/Archive Access Rules](#16-historicalarchive-access-rules)
17. [Permission Inheritance Rules](#17-permission-inheritance-rules)
18. [API Authorization Rules (FastAPI & Database Mapping)](#18-api-authorization-rules-fastapi--database-mapping)
19. [Acceptance Criteria](#19-acceptance-criteria)
20. [Security Edge Cases & Privilege Escalation Defenses](#20-security-edge-cases--privilege-escalation-defenses)

---

## 1. Purpose
The purpose of this document is to establish a deterministic, cryptographically enforceable Role-Based Access Control (RBAC) and Object-Level Authorization policy for the College Departmental Data Platform (CDDP).

This specification guarantees:
1. **Principle of Least Privilege (PoLP):** Every actor possesses only the minimal set of permissions required to fulfill their academic and administrative obligations.
2. **Separation of Concerns:** Distinct administrative controls divide system IT configuration from departmental academic verification, ensuring that Technical Administrators (`ROLE_ADMIN`) do not act as unmonitored academic arbiters or arbitrary readers of confidential student files.
3. **Immutability of Audit Trails and History:** Strict append-only mechanics and read-only constraints on archived academic sessions prevent unauthorized tampering with compliance records.
4. **Implementation Readiness:** Permissions are mapped directly into unique identifiers (`PERM-*`), FastAPI dependency guards (`Depends(...)`), and PostgreSQL Row-Level Security (RLS) predicates.

---

## 2. Role Definitions

The CDDP enforces four non-overlapping user roles. User accounts belong to exactly one primary role within the departmental boundary:

| Role ID | Role Title | Archetype & Responsibility | Scope of Authority |
|---|---|---|---|
| `ROLE_STUDENT` | Student | Enrolled department student. Submits proof of achievements, research, projects, internships, and certifications. | **Subject-Level Scope:** Bound exclusively to their own created submissions, personal profile, and uploaded documents. |
| `ROLE_FACULTY` | Faculty Member | Teaching staff, academic mentors, class coordinators, and project guides. Reviews student claims and logs personal academic achievements. | **Queue & Batch Scope:** Authorized to inspect and verify/reject assigned student submissions; full read access to verified departmental records; full write access to own faculty profile. |
| `ROLE_HOD` | Head of Department | Academic leader and chief departmental coordinator. Governs academic years, approves exceptional records, and oversees accreditation data. | **Departmental Academic Scope:** Unrestricted academic oversight over all department records, verification workflows, annual rollover execution, and institutional reports. |
| `ROLE_ADMIN` | Department IT / System Admin | Technical system administrator responsible for user account provisioning, role assignments, system health, and backup coordination. | **System Infrastructure Scope:** Manages system configuration, master metadata, and user accounts. **Strictly bounded:** Does not possess arbitrary read access to private student proof files or academic verification rights without an explicit audit-logged escalation. |

---

## 3. Permission Model

### 3.1 Permission Levels
The CDDP permission model evaluates authorization across nine discrete operational verbs:

* `CREATE`: Authorizes the instantiation and persistent creation of a new entity instance.
* `READ`: Authorizes the retrieval, query, or inspection of an entity's metadata or attributes.
* `UPDATE`: Authorizes modifying mutable attributes of an existing entity in eligible lifecycle states.
* `DELETE`: Authorizes soft-deleting or purging an entity where referential constraints allow.
* `APPROVE`: Authorizes transitioning a pending workflow entity to the locked `APPROVED` state.
* `REJECT`: Authorizes transitioning a pending workflow entity to `REJECTED` (with mandatory reason).
* `DOWNLOAD`: Authorizes retrieving raw binary files (PDFs, images) via time-limited presigned URLs.
* `EXPORT`: Authorizes bulk tabular extraction into structured formats (`.xlsx`, `.csv`, `.pdf`).
* `MANAGE`: High-level operational authority to configure schema definitions, lifecycle toggles, and metadata.

### 3.2 Permission Granularity & Scopes
Permissions evaluate both **Action** and **Data Scope**:
* `[OWN]`: Restricted exclusively to records created by or belonging to the authenticated subject.
* `[ASSIGNED]`: Restricted to records assigned to the faculty member (e.g., mentee batch, guided project).
* `[DEPT]`: Applicable to all records across the department.
* `[SYSTEM]`: Applicable to platform-level configuration and operational infrastructure.
* `[NONE]`: Explicitly prohibited.

### 3.3 Unique Permission Identifiers Catalog

```
+---------------------------------------------------------------------------------------------------+
| Unique Permission Identifier  | Description                                                       |
+-------------------------------+-------------------------------------------------------------------+
| PERM-STU-SUBMIT               | Create a new student submission with attached proof               |
| PERM-STU-READ-OWN             | Read own submissions and profile metadata                         |
| PERM-STU-UPDATE-OWN           | Update own draft or rejected submission                           |
| PERM-STU-DOWNLOAD-OWN         | Download proof documents attached to own submission               |
| PERM-FAC-READ-QUEUE           | Read submissions in the verification queue                        |
| PERM-FAC-REVIEW               | Execute APPROVE or REJECT on a pending student submission         |
| PERM-FAC-RECORD-OWN           | Create and update faculty personal academic records               |
| PERM-FAC-EXPORT-CLASS         | Export tabular summaries for assigned batches/classes             |
| PERM-HOD-OVERRIDE             | Departmental override on verification statuses                    |
| PERM-HOD-YEAR-ROLLOVER        | Execute "Create Next Academic Year" lifecycle rollover            |
| PERM-HOD-REPORT               | Generate official departmental accreditation dossiers (NAAC/NBA)  |
| PERM-HOD-AUDIT-READ           | Read comprehensive department audit logs                          |
| PERM-ADM-USER-MANAGE          | Create, deactivate, and manage user accounts and role assignments |
| PERM-ADM-SYS-CONFIG           | Manage system-level configurations and category master lists      |
| PERM-ADM-ETL-RUN              | Trigger and inspect ETL data pipeline runs                        |
| PERM-ADM-DOC-AUDITED-READ     | Break-glass / audited technical read of storage objects           |
+---------------------------------------------------------------------------------------------------+
```

---

## 4. Complete Role-Permission Matrix

The following matrix defines the authoritative permissions across all core platform entities:

| Entity / Resource | Student (`ROLE_STUDENT`) | Faculty (`ROLE_FACULTY`) | HOD (`ROLE_HOD`) | Admin (`ROLE_ADMIN`) |
|---|---|---|---|---|
| **User Accounts** | READ `[OWN]` | READ `[OWN]` | READ `[DEPT]` | CREATE, READ, UPDATE, MANAGE `[DEPT]` |
| **Student Profiles** | READ, UPDATE `[OWN]` (non-identity fields) | READ `[DEPT]` | READ `[DEPT]` | READ, UPDATE, MANAGE `[DEPT]` |
| **Faculty Profiles** | READ `[DEPT]` (directory only) | READ, UPDATE `[OWN]` | READ, UPDATE `[DEPT]` | READ, MANAGE `[DEPT]` |
| **Academic Years** | READ `[DEPT]` (view lists) | READ `[DEPT]` | CREATE, READ, UPDATE, MANAGE | READ, MANAGE (technical flags) |
| **Semesters** | READ `[DEPT]` | READ `[DEPT]` | READ, UPDATE, MANAGE | READ, MANAGE |
| **Categories** | READ `[DEPT]` | READ `[DEPT]` | READ, MANAGE (enable/disable) | READ, CREATE, UPDATE, MANAGE |
| **Submissions (Draft/Pending)** | CREATE, READ, UPDATE, DELETE `[OWN]` | READ `[DEPT]` | READ `[DEPT]` | READ `[DEPT]` (metadata only) |
| **Submissions (Approved)** | READ `[OWN]`, DOWNLOAD `[OWN]` | READ `[DEPT]`, DOWNLOAD `[DEPT]` | READ, DOWNLOAD, EXPORT `[DEPT]` | READ `[DEPT]` (metadata only) |
| **Submissions (Rejected)** | READ, UPDATE, RESUBMIT `[OWN]` | READ `[DEPT]` | READ `[DEPT]` | READ `[DEPT]` (metadata only) |
| **Reviews & Feedback** | READ `[OWN]` | CREATE, READ `[DEPT]` | CREATE, READ, UPDATE `[DEPT]` | READ `[DEPT]` |
| **Workflow: APPROVE** | *NO ACCESS* | APPROVE `[ASSIGNED/DEPT]` | APPROVE `[DEPT]` | *NO ACCESS* (Strictly Segregated) |
| **Workflow: REJECT** | *NO ACCESS* | REJECT `[ASSIGNED/DEPT]` | REJECT `[DEPT]` | *NO ACCESS* (Strictly Segregated) |
| **Proof Documents (Raw S3)** | CREATE `[OWN]`, DOWNLOAD `[OWN]` | DOWNLOAD `[DEPT]` | DOWNLOAD `[DEPT]` | DOWNLOAD (Requires Explicit Audit Flag) |
| **Notifications** | READ, UPDATE `[OWN]` (mark read) | READ, UPDATE `[OWN]` | READ, UPDATE `[OWN]` | READ, UPDATE `[OWN]`, CREATE `[DEPT]` (broadcast) |
| **Audit Logs** | *NO ACCESS* | READ `[OWN actions]` | READ `[DEPT]`, EXPORT | READ `[SYSTEM]`, EXPORT (Append-Only) |
| **Analytics Dashboard** | READ `[OWN Metrics]` | READ `[DEPT Trends]` | READ `[DEPT Complete]`, EXPORT | READ `[System Health & Volumes]` |
| **ETL Pipeline & Runs** | *NO ACCESS* | *NO ACCESS* | READ (Status & Health Index) | READ, EXECUTE, MANAGE |
| **Data Quality Quarantines**| *NO ACCESS* | *NO ACCESS* | READ, EXPORT | READ, MANAGE (rerun DQ rules) |
| **Accreditation Reports** | *NO ACCESS* | READ, EXPORT `[ASSIGNED]` | CREATE, READ, EXPORT `[DEPT]` | *NO ACCESS* (Academic reports belong to HOD) |
| **System Configuration** | *NO ACCESS* | *NO ACCESS* | READ `[DEPT Config]` | CREATE, READ, UPDATE, MANAGE |

---

## 5. Student Permissions

Students represent the primary data-contributing constituency. Their permissions enforce strict personal containment:

```
STUDENT AUTHORIZATION BOUNDARY:
+-----------------------------------------------------------------------------+
| Allowed:                                                                    |
|  - Create submissions for active Academic Year / active Semester.          |
|  - Upload supporting proof documents (.pdf, .jpg, .png <= 10MB).            |
|  - Read own submissions, approval states, and reviewer comments.           |
|  - Update metadata or replace proof for REJECTED records and resubmit.      |
|  - Download own uploaded proof documents.                                   |
|  - Export personal verified academic portfolio (PDF/Excel).                 |
|                                                                             |
| Prohibited (Blocked by Middleware & RLS):                                   |
|  - Modify submission once APPROVED (Immutable).                             |
|  - Execute APPROVE or REJECT on any submission (including own).             |
|  - Alter Student Roll Number, PRN, Department, or Year linkage.             |
|  - Read or query other students' submissions or uploaded proof files.       |
|  - Access audit logs, ETL configuration, or system settings.                |
+-----------------------------------------------------------------------------+
```

### Student Permission Identifiers:
* `PERM-STU-SUBMIT`: Grant write on `/api/v1/submissions` where `owner_id == auth.user_id`.
* `PERM-STU-READ-OWN`: Grant read on `/api/v1/submissions/me` and `/api/v1/profile/me`.
* `PERM-STU-UPDATE-OWN`: Grant patch on `/api/v1/submissions/{id}` where `owner_id == auth.user_id AND status IN ('DRAFT', 'REJECTED')`.
* `PERM-STU-RESUBMIT`: Grant post on `/api/v1/submissions/{id}/resubmit` where `owner_id == auth.user_id AND status == 'REJECTED'`.
* `PERM-STU-DOWNLOAD-OWN`: Grant get presigned URL on `/api/v1/documents/{id}/download` where `document.owner_id == auth.user_id`.
* `PERM-STU-EXPORT-PORTFOLIO`: Grant get on `/api/v1/reports/student-portfolio/me`.

---

## 6. Faculty Permissions

Faculty members act as academic validators and independent contributors:

```
FACULTY AUTHORIZATION BOUNDARY:
+-----------------------------------------------------------------------------+
| Allowed:                                                                    |
|  - Access department verification queue (all pending student submissions).  |
|  - Inspect metadata and preview/download attached proof documents.          |
|  - APPROVE pending student submissions.                                     |
|  - REJECT pending student submissions (mandatory >=10 char justification).  |
|  - Create and manage own faculty contributions (Papers, Grants, Patents).   |
|  - Export student performance and verified records for assigned batches.    |
|  - Read department-level analytics trends and distribution charts.          |
|                                                                             |
| Prohibited:                                                                 |
|  - Modify student core identity attributes (Name, Roll Number, Batch).      |
|  - Create, rollover, or archive Academic Years.                             |
|  - Manage user accounts, role definitions, or system master tables.         |
|  - Delete verified audit logs or alter historical approvals.                |
+-----------------------------------------------------------------------------+
```

### Faculty Permission Identifiers:
* `PERM-FAC-QUEUE-READ`: Grant read on `/api/v1/verification/queue`.
* `PERM-FAC-VERIFY-ACTION`: Grant post on `/api/v1/verification/{id}/decision` (`APPROVE` or `REJECT`).
* `PERM-FAC-DOC-DOWNLOAD`: Grant get on `/api/v1/documents/{id}/download` for any departmental document.
* `PERM-FAC-RECORD-MANAGE`: Grant CRUD on `/api/v1/faculty/records/me`.
* `PERM-FAC-BATCH-EXPORT`: Grant post on `/api/v1/reports/batch-export`.
* `PERM-FAC-ANALYTICS-READ`: Grant read on `/api/v1/analytics/department-overview`.

---

## 7. HOD Permissions

The Head of Department retains supreme academic and evaluative authority across the department:

```
HOD AUTHORIZATION BOUNDARY:
+-----------------------------------------------------------------------------+
| Allowed:                                                                    |
|  - Department-wide read, download, and export across all records and proofs. |
|  - Full verification authority (Approve / Reject) across all categories.    |
|  - Administrative override on erroneous decisions (with mandatory audit).   |
|  - Trigger "Create Next Academic Year" rollover workflow.                   |
|  - Open / Close active semesters (Odd vs. Even).                            |
|  - Enable / Disable departmental categories for the academic year.          |
|  - Generate official Accreditation Dossiers (NAAC, NBA, NIRF, Annual AQAR). |
|  - Read departmental audit logs and data quality health metrics.            |
|                                                                             |
| Prohibited:                                                                 |
|  - Delete system audit logs (Audit logs are append-only for everyone).      |
|  - Directly edit database schema or server infrastructure.                  |
|  - Bypass data quality quarantine into reporting warehouse manually.        |
+-----------------------------------------------------------------------------+
```

### HOD Permission Identifiers:
* `PERM-HOD-FULL-ACADEMIC-READ`: Read access across all departmental submissions and records.
* `PERM-HOD-VERIFY-OVERRIDE`: Execute status overrides on `/api/v1/verification/{id}/override`.
* `PERM-HOD-YEAR-ROLLOVER`: Execute `/api/v1/academic-years/create-next`.
* `PERM-HOD-SEMESTER-TOGGLE`: Modify semester status on `/api/v1/semesters/{id}/status`.
* `PERM-HOD-CATEGORY-TOGGLE`: Enable/disable category on `/api/v1/categories/{id}/status`.
* `PERM-HOD-REPORT-GENERATE`: Execute `/api/v1/reports/accreditation/{type}`.
* `PERM-HOD-AUDIT-INSPECT`: Access `/api/v1/audit/logs`.

---

## 8. Admin Permissions

The System Admin manages technical, operational, and user infrastructure without becoming a rogue academic superuser:

```
ADMIN AUTHORIZATION BOUNDARY (Least Privilege Principle):
+-----------------------------------------------------------------------------+
| Allowed:                                                                    |
|  - Provision, activate, deactivate, and reset credentials for user accounts.|
|  - Manage system-level configuration parameters, DB connection parameters.  |
|  - Configure category taxonomy schema definitions (field requirements).     |
|  - Execute, schedule, and troubleshoot ETL data pipeline runs.              |
|  - Inspect ETL logs, error traces, and system health metrics.               |
|  - Read system audit logs and security event triggers.                      |
|                                                                             |
| Strictly Prohibited / Segregated by Architecture:                           |
|  - CANNOT execute academic APPROVE or REJECT on student submissions.        |
|  - CANNOT create academic years (Academic governance belongs to HOD).       |
|  - CANNOT download private student proof files arbitrarily; any access to  |
|    file payloads requires Break-Glass logging with mandatory reason string. |
|  - CANNOT modify or truncate audit logs.                                    |
|  - CANNOT bypass ETL data-quality validation rules.                         |
+-----------------------------------------------------------------------------+
```

### Admin Permission Identifiers:
* `PERM-ADM-USER-MANAGE`: Full CRUD on `/api/v1/admin/users`.
* `PERM-ADM-SYS-CONFIG`: Read and update `/api/v1/admin/config`.
* `PERM-ADM-CATEGORY-SCHEMA`: Create and update field schemas on `/api/v1/admin/categories`.
* `PERM-ADM-ETL-OPERATE`: Execute `/api/v1/etl/trigger` and view `/api/v1/etl/status`.
* `PERM-ADM-AUDIT-VIEW`: Access `/api/v1/admin/audit-logs`.
* `PERM-ADM-DOC-BREAKGLASS`: Emergency access to `/api/v1/documents/{id}/break-glass-download` requiring an explicit, non-empty ticket/reason parameter.

---

## 9. Document Access Rules

Binary storage access (PDF, PNG, JPG) follows strict cryptographic presigned URL mechanisms:

1. **No Public Bucket Access:** The S3/MinIO bucket `cddp-proof-documents` has direct public access completely disabled (`BlockPublicAcls = true`, `BlockPublicPolicy = true`).
2. **Presigned URL Expiration:** All document download and view requests return temporary presigned GET URLs with a maximum Time-To-Live (TTL) of **15 minutes (900 seconds)**.
3. **Subject-Ownership Check for Students:** When `ROLE_STUDENT` requests a document download, the backend query must verify:
   $$\text{document.submission.student\_id} == \text{current\_user.id}$$
   If false, return `HTTP 403 Forbidden`.
4. **Faculty & HOD Departmental Boundary:** When `ROLE_FACULTY` or `ROLE_HOD` requests a document download, verify:
   $$\text{document.submission.department\_id} == \text{current\_user.department\_id}$$
5. **Admin Break-Glass Access:** An Admin requesting a document download must provide a query parameter `?reason=<justification>`. The request generates an immediate `CRITICAL` severity audit entry: `ADMIN_DOCUMENT_ACCESS_OVERRIDE`.

---

## 10. Approval Workflow Permissions

The verification state machine is protected by the following role constraints:

```
+----------------------------------------------------------------------------------------------------+
| Transition                | Eligible Roles    | Mandatory Conditions                               |
+----------------------------------------------------------------------------------------------------+
| DRAFT -> PENDING_REVIEW   | STUDENT           | Proof document uploaded; mandatory fields non-null.|
| PENDING_REVIEW -> APPROVED| FACULTY, HOD      | Reviewer != Student (No self-approval).            |
| PENDING_REVIEW -> REJECTED| FACULTY, HOD      | Rejection reason string >= 10 non-whitespace chars.|
| REJECTED -> PENDING_REVIEW| STUDENT           | Record owner == current user; metadata or proof    |
|                           |                   | updated since rejection timestamp.                 |
| APPROVED -> REJECTED      | HOD ONLY          | Administrative Override; mandatory reason logged;  |
|                           |                   | removes record from reporting warehouse on next ETL|
+----------------------------------------------------------------------------------------------------+
```

* **Prohibition of Self-Approval:** Under zero circumstances may a faculty member or HOD approve a submission where `student_id == current_user.id` or `created_by == current_user.id`.

---

## 11. Academic-Year Permissions

```
+----------------------------------------------------------------------------------------------------+
| Operation                          | Permitted Roles | System & Data Safeguards                    |
+----------------------------------------------------------------------------------------------------+
| View Academic Years List           | ALL ROLES       | Read-only query.                            |
| View Past Archived Records         | ALL ROLES       | Filtered by user RBAC boundary.             |
| Create Next Academic Year          | HOD ONLY        | 1. Evaluates current active year.          |
|                                    |                 | 2. Creates sequential Year Entity (N+1).   |
|                                    |                 | 3. Initializes Odd and Even Semesters.     |
|                                    |                 | 4. Copies active Category taxonomy.        |
|                                    |                 | 5. ZERO records/documents copied.          |
|                                    |                 | 6. Sets Year (N) to ARCHIVED (Read-Only).  |
| Close Active Semester              | HOD ONLY        | Disables new student submissions.          |
| Modify Archived Year Records       | NO USER (NONE)  | Database trigger rejects UPDATE/DELETE.    |
+----------------------------------------------------------------------------------------------------+
```

---

## 12. Analytics Permissions

Access to analytical insights is partitioned by organizational responsibility:

1. **Student Personal Analytics (`ROLE_STUDENT`):**
   * Accessible Views: Personal submission counts, approval rate, earned activity points, verified certifications list.
   * Prohibited: Aggregated peer rankings, salary distribution histograms, unanonymized batch placements.
2. **Faculty Class & Department Analytics (`ROLE_FACULTY`):**
   * Accessible Views: Mentee submission progress, category breakdown for guided batches, department publication totals, patent counts.
3. **HOD Executive Analytics (`ROLE_HOD`):**
   * Accessible Views: Department KPI cards, 5-year longitudinal trends, placement CTC percentiles (Highest, Average, Median), Odd vs. Even semester comparison, faculty research impact factors.
4. **Admin System Analytics (`ROLE_ADMIN`):**
   * Accessible Views: Storage consumption (GB), API throughput and latency, active user session counts, ETL duration and pipeline success rate.

---

## 13. Report-Generation Permissions

Official reporting engines utilize isolated data warehouse schemas to prevent resource contention:

| Report Type | Target Output | Permitted Roles | Underlying Data Source |
|---|---|---|---|
| **Student Portfolio Dossier** | PDF, Excel | Student (Own), Faculty, HOD | `cddp_core.submissions` (Approved only) |
| **NAAC Criterion 3 (Research)** | Excel, PDF | HOD, Faculty (Read-only) | `cddp_analytics.fact_research_publications` |
| **NAAC Criterion 5 (Placements/Progression)**| Excel, PDF | HOD | `cddp_analytics.fact_placements` |
| **NBA Criterion 4 & 5 (Projects/Outcomes)** | Excel, PDF | HOD, Faculty | `cddp_analytics.fact_submissions` |
| **Annual Departmental Report** | PDF, Excel | HOD | `cddp_analytics` Aggregate Views |
| **Data Quality Audit Report** | CSV, Excel | HOD, Admin | `cddp_analytics.data_quality_issues` |

---

## 14. Audit-Log Permissions

To guarantee legal and accreditation defensibility:

1. **Append-Only Invariance:** The `cddp_core.audit_logs` table grants `INSERT` permissions exclusively to the backend service role. `UPDATE` and `DELETE` permissions are revoked at the PostgreSQL engine level for all database users including `db_admin`.
2. **Read Access:**
   * `ROLE_HOD`: Authorized to search and read all audit events within their department.
   * `ROLE_ADMIN`: Authorized to search and read all system and authentication audit events.
   * `ROLE_FACULTY`: Authorized to read audit entries concerning their own reviews and profile updates.
   * `ROLE_STUDENT`: No direct access to raw audit tables; audit revision timestamps are presented on individual submission detail screens.
3. **Export Authority:** Only `ROLE_HOD` and `ROLE_ADMIN` may export audit logs to CSV for compliance inspections.

---

## 15. Security Rules

* **Rule SEC-01 (Mandatory Authentication):** All endpoints except `/api/v1/auth/login` and `/api/v1/health` require a valid, non-expired Bearer JWT token.
* **Rule SEC-02 (Token Binding):** JWT payload must contain `sub` (User UUID), `role` (`ROLE_*`), and `department_id`. Every API query implicitly filters data by the token's `department_id`.
* **Rule SEC-03 (No Cross-Tenant Data Leakage):** Even if an attacker manipulates submission IDs in URL paths (IDOR attempt), the database query must join on `department_id` and check role ownership.
* **Rule SEC-04 (Formula Injection Defense):** All Excel/CSV exports must prefix cell values starting with `=, +, -, @` with a single quote (`'`) to neutralize CSV injection attacks.
* **Rule SEC-05 (Read-Replica Routing):** Analytics dashboards and report exports must query the analytics database schema (`cddp_analytics`), preserving OLTP database performance for live student submissions.

---

## 16. Historical/Archive Access Rules

When an Academic Year transitions to `ARCHIVED`:

1. **Enforced Immutability:** Any API request with `POST`, `PUT`, `PATCH`, or `DELETE` targeting an archived academic year's submissions, categories, or records shall immediately fail with `HTTP 423 Locked` ("Academic Year is archived and read-only").
2. **Perpetual Read Access:** Archived academic years remain fully visible in historical drop-down selectors for Students (their past records), Faculty, and HOD.
3. **Document Longevity:** Proof documents associated with archived years retain persistent storage keys in S3/MinIO and remain downloadable indefinitely by authorized roles.

---

## 17. Permission Inheritance Rules

To eliminate ambiguity, permissions do **NOT** follow complex hierarchical inheritance trees. Instead, an explicit **Role-to-Permission Mapping Table** is utilized:

```
        [ROLE_ADMIN]              [ROLE_HOD]
             |                         |
    (System/User Scope)       (Academic Scope)
             |                         |
             v                         v
     PERM-ADM-*                PERM-HOD-*
                                       | (Inherits all Faculty Review Rights)
                                       v
                                [ROLE_FACULTY]
                                       |
                                       v
                               PERM-FAC-*
                                       | (Does NOT inherit Student Scope)
                                       v
                                [ROLE_STUDENT]
                                       |
                                       v
                               PERM-STU-*
```

* **Explicit Overrides:** HOD inherits all review capabilities of `ROLE_FACULTY`.
* **Strict Admin Isolation:** `ROLE_ADMIN` does **NOT** inherit `ROLE_HOD` or `ROLE_FACULTY` academic review rights. Administrative privileges are strictly orthogonal to academic verification privileges.

---

## 18. API Authorization Rules (FastAPI & Database Mapping)

### 18.1 FastAPI Dependency Architecture
FastAPI endpoints declare authorization requirements using reusable dependency guards:

```python
# app/core/security.py
from fastapi import Depends, HTTPException, status
from app.models.user import UserRole

def require_role(*allowed_roles: UserRole):
    """Enforces role-based endpoint gating."""
    async def role_checker(current_user: User = Depends(get_current_active_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted for role '{current_user.role.value}'"
            )
        return current_user
    return role_checker

def require_permission(permission_id: str):
    """Enforces fine-grained permission identifier verification."""
    async def permission_checker(current_user: User = Depends(get_current_active_user)):
        if not current_user.has_permission(permission_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: '{permission_id}'"
            )
        return current_user
    return permission_checker
```

### 18.2 Endpoint Route Authorization Table

```
+------------------------------------------+---------+--------------------------+------------------------------+
| API Route Path                           | Method  | Required Role(s)         | Permission Identifier        |
+------------------------------------------+---------+--------------------------+------------------------------+
| /api/v1/auth/login                       | POST    | PUBLIC                   | None                         |
| /api/v1/users/me                         | GET     | ALL ROLES                | None (Subject token)         |
| /api/v1/submissions                      | POST    | STUDENT                  | PERM-STU-SUBMIT              |
| /api/v1/submissions/me                   | GET     | STUDENT                  | PERM-STU-READ-OWN            |
| /api/v1/submissions/{id}                 | PATCH   | STUDENT                  | PERM-STU-UPDATE-OWN          |
| /api/v1/verification/queue               | GET     | FACULTY, HOD             | PERM-FAC-QUEUE-READ          |
| /api/v1/verification/{id}/decision       | POST    | FACULTY, HOD             | PERM-FAC-VERIFY-ACTION       |
| /api/v1/academic-years/create-next       | POST    | HOD                      | PERM-HOD-YEAR-ROLLOVER       |
| /api/v1/documents/{id}/download          | GET     | STUDENT, FACULTY, HOD    | Object-Level Ownership Check |
| /api/v1/documents/{id}/break-glass       | GET     | ADMIN                    | PERM-ADM-DOC-BREAKGLASS      |
| /api/v1/admin/users                      | POST    | ADMIN                    | PERM-ADM-USER-MANAGE         |
| /api/v1/admin/users/{id}/deactivate      | PUT     | ADMIN                    | PERM-ADM-USER-MANAGE         |
| /api/v1/etl/trigger                      | POST    | ADMIN                    | PERM-ADM-ETL-OPERATE         |
| /api/v1/reports/accreditation/{framework}| GET     | HOD                      | PERM-HOD-REPORT              |
| /api/v1/audit/logs                       | GET     | HOD, ADMIN               | PERM-HOD-AUDIT-READ          |
+------------------------------------------+---------+--------------------------+------------------------------+
```

### 18.3 PostgreSQL Row-Level Security (RLS) Policy Example
For defense-in-depth, PostgreSQL Row-Level Security policies reinforce application-layer controls:

```sql
-- Enable RLS on submissions table
ALTER TABLE cddp_core.submissions ENABLE ROW LEVEL SECURITY;

-- Policy 1: Students can only read their own records
CREATE POLICY student_view_own_submissions ON cddp_core.submissions
    FOR SELECT
    TO cddp_app_role
    USING (
        current_setting('app.current_user_role') = 'ROLE_STUDENT'
        AND student_id = current_setting('app.current_user_id')::UUID
    );

-- Policy 2: Faculty and HOD can view all records within their department
CREATE POLICY staff_view_dept_submissions ON cddp_core.submissions
    FOR SELECT
    TO cddp_app_role
    USING (
        current_setting('app.current_user_role') IN ('ROLE_FACULTY', 'ROLE_HOD')
        AND department_id = current_setting('app.current_user_dept_id')::UUID
    );
```

---

## 19. Acceptance Criteria

### Test Scenario AC-01: Unauthorized Student Verification Attempt
* **Given** a student user authenticated with `ROLE_STUDENT`,
* **When** the student sends a `POST` request to `/api/v1/verification/4f1e.../decision` with payload `{"decision": "APPROVE"}`,
* **Then** the FastAPI security dependency intercepts the request,
* **And** the server returns `HTTP 403 Forbidden` with body `{"detail": "Operation not permitted for role 'ROLE_STUDENT'"}`,
* **And** a security alert event `UNAUTHORIZED_WORKFLOW_ATTEMPT` is recorded in the audit log.

### Test Scenario AC-02: Student Attempting to Mutate Approved Record
* **Given** a student has an existing submission with status `APPROVED`,
* **When** the student sends a `PATCH` request to modify the submission title or replace the proof document,
* **Then** the database lock check validates `status == 'APPROVED'`,
* **And** the server rejects the request with `HTTP 400 Bad Request` or `HTTP 423 Locked` with message `"Approved records cannot be modified"`.

### Test Scenario AC-03: Admin Break-Glass Document Access Enforcement
* **Given** an administrator authenticated with `ROLE_ADMIN`,
* **When** the admin attempts a standard document download via `/api/v1/documents/{id}/download`,
* **Then** the server responds with `HTTP 403 Forbidden` ("Direct document access restricted to academic roles"),
* **When** the admin accesses `/api/v1/documents/{id}/break-glass?reason=IT_Auditing_Ticket_882`,
* **Then** the server issues the presigned URL,
* **And** a high-priority audit log entry is written containing the admin user ID, target document ID, and the stated ticket reason.

### Test Scenario AC-04: Non-Propagation on Academic Year Rollover
* **Given** active academic year `2026-2027` with 300 approved student submissions,
* **When** the HOD triggers `/api/v1/academic-years/create-next`,
* **Then** new year `2027-2028` is created with status `ACTIVE`,
* **And** year `2026-2027` status transitions to `ARCHIVED`,
* **And** `SELECT COUNT(*) FROM cddp_core.submissions WHERE academic_year_id = '2027-2028-uuid'` evaluates to exactly `0`,
* **And** attempting to insert a new submission linked to `2026-2027` returns `HTTP 423 Locked`.

---

## 20. Security Edge Cases & Privilege Escalation Defenses

### 20.1 Insecure Direct Object Reference (IDOR) on Proof Downloads
* **Vulnerability Threat:** An attacker modifies the document UUID in `/api/v1/documents/{uuid}/download` to enumerate and download sensitive offer letters or grades belonging to another student.
* **Backend Mitigation:** The API layer never relies strictly on the document UUID. The database query enforces a mandatory join between `documents`, `submissions`, and `users`. If the requester is a student, the query injects `WHERE submissions.student_id = current_user.id`. If no matching row is returned, the endpoint raises `HTTP 404 Not Found` (to prevent ID enumeration) or `HTTP 403 Forbidden`.

### 20.2 Privilege Escalation via User Profile Payload Injection
* **Vulnerability Threat:** A student submits a `PUT /api/v1/users/me` request containing `"role": "ROLE_HOD"` or `"is_active": true`.
* **Backend Mitigation:** Strict Pydantic schema validation (`UserProfileUpdateSchema`) which explicitly whitelist-permits only editable personal attributes (e.g., `phone_number`, `profile_photo_url`). System fields (`role`, `student_id`, `department_id`, `is_verified`) are excluded from the schema; unexpected fields are ignored or rejected with `422 Unprocessable Entity`.

### 20.3 Race Condition in Verification Status Transitions
* **Vulnerability Threat:** A student resubmits a rejected record at the exact millisecond a faculty member attempts to review it, or two faculty members attempt conflicting actions simultaneously.
* **Backend Mitigation:** Explicit database row locking using `SELECT ... FOR UPDATE` within an isolated PostgreSQL transaction during status transition execution. The status must be validated to be in the expected predecessor state before committing the update.

### 20.4 CSV/Excel Formula Injection via Student Input Fields
* **Vulnerability Threat:** A student inputs `=CMD|' /C calc'!A0` or `=SUM(A1:A10)` as their Project Title or Paper Title. When an HOD exports the department report to Excel, the spreadsheet executes malicious payloads.
* **Backend Mitigation:** The export utility implements automated string sanitization. Any text cell starting with `=, +, -, @` is automatically escaped with an initial apostrophe (`'`), rendering it as inert literal text in Microsoft Excel and LibreOffice Calc.

### 20.5 Accidental Deletion of Audit Records via Superuser DB Roles
* **Vulnerability Threat:** A rogue database admin or compromised backend connection deletes traces of unauthorized modifications.
* **Backend Mitigation:** Dedicated PostgreSQL user accounts for the application (`cddp_app_user`) have grants restricted to `SELECT, INSERT, UPDATE` on application tables and `SELECT, INSERT` on audit tables. The `DELETE` and `TRUNCATE` privileges on `cddp_core.audit_logs` are revoked for all non-postgres superusers, and audit rows are protected by a `BEFORE DELETE OR UPDATE` trigger that raises an unbypassable PostgreSQL exception:
  ```sql
  CREATE OR REPLACE FUNCTION cddp_core.prevent_audit_tampering()
  RETURNS TRIGGER AS $$
  BEGIN
      RAISE EXCEPTION 'Audit log entries are strictly immutable and cannot be updated or deleted.';
  END;
  $$ LANGUAGE plpgsql;

  CREATE TRIGGER trg_audit_immutable
  BEFORE UPDATE OR DELETE ON cddp_core.audit_logs
  FOR EACH ROW EXECUTE FUNCTION cddp_core.prevent_audit_tampering();
  ```

---
*End of Role & Permission Matrix (RPM) - College Departmental Data Platform (CDDP)*
