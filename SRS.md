# Software Requirements Specification (SRS)
## College Departmental Data & Analytics Platform (CDDP)

**Document Version:** 1.0.0  
**Status:** Approved for Baseline Implementation  
**Target Environment:** Single Academic Department (e.g., Computer Science & Engineering)  
**Primary Engineering Focus:** Data Engineering, OLTP/OLAP Workflows, Role-Based Records Management & Departmental Analytics  

---

## Table of Contents
1. [Project Title](#1-project-title)
2. [Project Overview](#2-project-overview)
3. [Problem Statement](#3-problem-statement)
4. [Project Objectives](#4-project-objectives)
5. [Target Users](#5-target-users)
6. [User Roles](#6-user-roles)
7. [Functional Requirements Overview](#7-functional-requirements-overview)
8. [Non-Functional Requirements Overview](#8-non-functional-requirements-overview)
9. [Student Requirements](#9-student-requirements)
10. [Faculty Requirements](#10-faculty-requirements)
11. [HOD/Admin Requirements](#11-hodadmin-requirements)
12. [Authentication Requirements](#12-authentication-requirements)
13. [Role-Based Authorization Requirements](#13-role-based-authorization-requirements)
14. [Academic-Year Requirements](#14-academic-year-requirements)
15. [Semester Requirements](#15-semester-requirements)
16. [Category Requirements](#16-category-requirements)
17. [Student Upload Requirements](#17-student-upload-requirements)
18. [Verification/Approval Workflow](#18-verificationapproval-workflow)
19. [Document Management Requirements](#19-document-management-requirements)
20. [Search Requirements](#20-search-requirements)
21. [Download Requirements](#21-download-requirements)
22. [Archive Requirements](#22-archive-requirements)
23. [Audit-Log Requirements](#23-audit-log-requirements)
24. [Analytics Requirements](#24-analytics-requirements)
25. [ETL/Data-Engineering Requirements](#25-etldata-engineering-requirements)
26. [Data-Quality Requirements](#26-data-quality-requirements)
27. [Data Warehouse/Reporting Requirements](#27-data-warehousereporting-requirements)
28. [Accreditation Report Requirements](#28-accreditation-report-requirements)
29. [PDF/Excel/CSV Export Requirements](#29-pdfexcelcsv-export-requirements)
30. [Security Requirements](#30-security-requirements)
31. [Privacy Requirements](#31-privacy-requirements)
32. [Backup and Recovery Requirements](#32-backup-and-recovery-requirements)
33. [Notification Requirements](#33-notification-requirements)
34. [System Architecture Requirements](#34-system-architecture-requirements)
35. [Database Requirements](#35-database-requirements)
36. [Performance Requirements](#36-performance-requirements)
37. [Scalability Requirements](#37-scalability-requirements)
38. [Availability Requirements](#38-availability-requirements)
39. [Error-Handling Requirements](#39-error-handling-requirements)
40. [Logging Requirements](#40-logging-requirements)
41. [Testing Requirements](#41-testing-requirements)
42. [Deployment Requirements](#42-deployment-requirements)
43. [Future Enhancements](#43-future-enhancements)
44. [MVP Scope](#44-mvp-scope)
45. [Features Explicitly Excluded from MVP](#45-features-explicitly-excluded-from-mvp)

---

## 1. Project Title
**College Departmental Data Platform (CDDP): An Integrated Academic Records, Verification Workflow, and Analytics Engineering Platform.**

---

## 2. Project Overview
The College Departmental Data Platform (CDDP) is an enterprise-grade departmental records repository, verification system, and data analytics pipeline purpose-built for a single collegiate academic department (such as Computer Science, Information Technology, or Electrical Engineering).

The platform serves as the single source of truth for all departmental activities, including student accomplishments, research publications, patents, faculty development, hackathons, capstone projects, internships, industrial placements, and co-curricular events. It bridges transactional departmental workflows (document submission, multi-tier faculty verification, rejection feedback loops) with analytical data engineering practices (data validation, batch ETL pipelines, dimensional star-schema modeling, automated reporting, and interactive KPI dashboards).

The system enforces strict academic lifecycle partitioning—organizing data across Academic Years and Semesters (Odd/Even)—while maintaining historical immutability, complete auditability, and accreditation-ready reporting mechanisms (e.g., NBA, NAAC, NIRF).

---

## 3. Problem Statement
Academic departments in higher education institutions grapple with fragmented, manual, and unreliable record-keeping mechanisms:

1. **Decentralized & Unstructured Data:** Records and proof certificates reside in isolated silos (Google Forms, shared Google Drives, personal WhatsApp groups, emails, and physical paper files), resulting in recurring data loss.
2. **Exhausting Accreditation Audits:** Accreditation cycles (NAAC, NBA, NIRF, Annual Quality Assurance Reports) cause frantic end-of-year data collection, duplicate entries, missing proofs, and unverified student claims.
3. **Absence of Accountability:** Submissions lack a traceable verification lifecycle. There is no formalized audit trail of who reviewed, approved, or rejected a record, nor why a record was disqualified.
4. **Data Contamination Across Academic Sessions:** Departmental staff frequently overwrite spreadsheets or carry forward outdated records into new academic sessions without clear boundary enforcement between Odd and Even semesters.
5. **No Analytics or Data Engineering Integration:** Traditional campus software functions strictly as transactional data storage with basic tabular forms, offering zero dimensional modeling, no automated data-quality validation, and no aggregated departmental trend insights.

---

## 4. Project Objectives
The CDDP is engineered to achieve the following core objectives:

* **O-01:** Centralize all departmental academic, co-curricular, research, and placement data into a single, relational schema.
* **O-02:** Provide dedicated, authenticated portals for Students, Faculty, and Head of Department (HOD)/Administrators with strict Role-Based Access Control (RBAC).
* **O-03:** Enforce a strict academic-year and semester hierarchy (e.g., `2026-2027 -> Odd Semester -> Categories`) with isolated annual state transitions.
* **O-04:** Establish a transparent verification and approval workflow wherein faculty verify student proofs, requiring mandatory justification for rejections.
* **O-05:** Implement a robust data engineering foundation using Python, SQL, and Pandas that extracts transactional data, validates quality dimensions, transforms records into a star-schema reporting warehouse, and drives analytics.
* **O-06:** Automate the generation of accreditation-compliant metrics and one-click exports (PDF, Excel, CSV) for departmental annual reporting.
* **O-07:** Maintain immutable historical archives with permanent read-only access to prior academic sessions.

---

## 5. Target Users
1. **Undergraduate/Postgraduate Students:** Enrolled department students submitting records and verification proofs for projects, internships, papers, hackathons, and certifications.
2. **Departmental Faculty Members:** Professors, Associate Professors, and Assistant Professors assigned as mentors, project guides, or verification coordinators who review student records and log their own academic contributions.
3. **Head of Department (HOD) & Department System Administrators:** Academic leadership and assigned department coordinators managing annual lifecycles, user privileges, category taxonomy, system audits, and accreditation compliance.

---

## 6. User Roles
The platform defines three discrete, non-overlapping roles:

| Role ID | Role Name | Description | Key Responsibilities |
|---|---|---|---|
| `ROLE_STUDENT` | Student | Enrolled department student | Create submissions, upload proofs, view verification status, edit rejected submissions, view personal profile analytics. |
| `ROLE_FACULTY` | Faculty Member | Department teaching staff & mentors | Review and approve/reject assigned student submissions, provide rejection feedback, record personal research/awards, view batch/class analytics. |
| `ROLE_ADMIN` | HOD / Department Admin | Head of Department and System Coordinator | Full administrative authority: initialize academic years, manage semesters, configure categories, audit all transactions, execute ETL/data pipeline, generate departmental reports. |

---

## 7. Functional Requirements Overview
All functional requirements are indexed with unique IDs formatted as `FR-XXX`. The system comprises core transactional subsystems, administrative controls, analytical pipelines, and reporting tools.

```
+-----------------------------------------------------------------------------------+
|                        College Department Data Platform                          |
+-----------------------------------------------------------------------------------+
|  [Authentication & RBAC]   --> [Academic Lifecycle & Taxonomy]                    |
|  [Student Submission Hub]  --> [Faculty Verification & Audit Loop]                |
|  [Document Vault (S3/MinIO)]-> [ETL Pipeline & Data Quality Engine]               |
|  [Reporting Warehouse]     --> [Analytics Dashboard & Accreditation Exports]      |
+-----------------------------------------------------------------------------------+
```

---

## 8. Non-Functional Requirements Overview
All non-functional requirements are indexed with unique IDs formatted as `NFR-XXX`. They govern security, reliability, availability, performance, data governance, and testability.

---

## 9. Student Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-STU-001** | The system shall provide a personalized student dashboard displaying submission summaries, approval status breakdown (Approved, Pending, Rejected), and pending action items. | High |
| **FR-STU-002** | The system shall allow students to select the target Academic Year, Semester (Odd/Even), and Category when creating a new record submission. | High |
| **FR-STU-003** | The system shall allow students to input category-specific metadata (e.g., paper DOI, project repository URL, event rank, company stipend, patent application number) alongside uploaded evidence documents. | High |
| **FR-STU-004** | The system shall allow students to view the real-time review status of all their submissions with reviewer identity and timestamp. | High |
| **FR-STU-005** | The system shall display the mandatory rejection reason whenever a submission is marked as "Rejected" by reviewing faculty. | High |
| **FR-STU-006** | The system shall allow students to edit and resubmit previously rejected submissions, transitioning the status back to "Pending Review". | High |
| **FR-STU-007** | The system shall prevent students from editing or deleting any submission that has achieved "Approved" status. | High |
| **FR-STU-008** | The system shall permit students to download their previously uploaded proof files for verification reference. | Medium |
| **FR-STU-009** | The system shall provide students with a summary export of their verified departmental portfolio in PDF and Excel format. | Medium |

### Acceptance Criteria: Student Resubmission Workflow
* **Given** a student has a submission with status `REJECTED` and an associated rejection note,  
* **When** the student navigates to the edit screen, modifies the metadata or replaces the proof document, and clicks "Resubmit Record",  
* **Then** the submission state changes to `PENDING_REVIEW`, the updated timestamp is recorded, a new revision history record is logged, and the reviewing faculty member is notified.

---

## 10. Faculty Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-FAC-001** | The system shall provide faculty members with a centralized "Verification Queue" showing pending student submissions filtered by academic year, semester, category, and student batch. | High |
| **FR-FAC-002** | The system shall allow faculty to inspect submission metadata side-by-side with an embedded document viewer for uploaded proofs (PDF/PNG/JPEG). | High |
| **FR-FAC-003** | The system shall allow faculty to approve a pending submission with a single action, permanently locking the record from student edits. | High |
| **FR-FAC-004** | The system shall require faculty to provide a written rejection reason (minimum 10 characters) prior to confirming a "Reject" action. | High |
| **FR-FAC-005** | The system shall allow faculty to record and manage their own academic outputs (Faculty Publications, Patents, FDPs, Workshops, Consultancies, and Grants) with proof uploads. | High |
| **FR-FAC-006** | The system shall allow faculty to filter and search verified departmental records for assigned mentoring groups or project batches. | Medium |
| **FR-FAC-007** | The system shall allow faculty to export filtered student records to Excel/CSV for grading, NAAC file preparation, and departmental evaluation. | Medium |

### Acceptance Criteria: Faculty Rejection Verification
* **Given** a faculty member is reviewing a pending student paper submission with an illegible certificate,  
* **When** the faculty clicks the "Reject" button without entering feedback in the rejection text box,  
* **Then** the system blocks the action, highlights the field as required, and prevents the status transition.  
* **When** the faculty enters "Certificate image is blurry; please upload a clear scanned PDF issued by the conference" and confirms rejection,  
* **Then** the record status updates to `REJECTED`, the reason is committed to the database, and an audit trail entry is created.

---

## 11. HOD/Admin Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-HOD-001** | The system shall provide HOD/Admin with an overarching departmental executive dashboard displaying aggregate student, faculty, category, and approval statistics. | High |
| **FR-HOD-002** | The system shall provide HOD/Admin with exclusive access to the "Create Next Academic Year" workflow to initialize subsequent academic calendars. | High |
| **FR-HOD-003** | The system shall allow HOD/Admin to manage Semesters (activate Odd, switch to Even, lock past semesters). | High |
| **FR-HOD-004** | The system shall allow HOD/Admin to manage departmental categories (enable, disable, update required metadata schema) without hardcoded code changes. | High |
| **FR-HOD-005** | The system shall allow HOD/Admin to manage user accounts (create, activate, deactivate, reset credentials, assign roles). | High |
| **FR-HOD-006** | The system shall provide HOD/Admin with administrative override capability to revert an erroneous approval or rejection with mandatory audit reasoning. | High |
| **FR-HOD-007** | The system shall provide HOD/Admin with full access to the immutable system Audit Logs with multi-field search and export capabilities. | High |
| **FR-HOD-008** | The system shall provide HOD/Admin with the ability to trigger on-demand ETL synchronization runs between the transactional database and the reporting warehouse. | High |
| **FR-HOD-009** | The system shall allow HOD/Admin to generate comprehensive Annual Departmental Reports and Accreditation Summary dossiers (NBA/NAAC/NIRF). | High |

---

## 12. Authentication Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-AUTH-001** | The system shall authenticate users via unique institutional identifiers (Student Roll Number / PRN, Faculty Employee ID, or Institutional Email) and a secure password. | High |
| **FR-AUTH-002** | The system shall enforce strong password complexity: minimum 8 characters, at least one uppercase letter, one lowercase letter, one digit, and one special character. | High |
| **FR-AUTH-003** | The system shall hash all passwords using the bcrypt algorithm with a minimum work factor of 12 before persistence. | High |
| **FR-AUTH-004** | The system shall issue industry-standard JSON Web Tokens (JWT) upon successful authentication containing `user_id`, `role`, `department_id`, and expiration timestamps (`exp`). | High |
| **FR-AUTH-005** | The system shall enforce token lifetimes: Access Tokens shall expire after 60 minutes; Refresh Tokens shall expire after 7 days and be stored in HTTP-only, Secure cookies. | High |
| **FR-AUTH-006** | The system shall provide secure password reset functionality via time-limited, cryptographically random, single-use tokens sent to registered email addresses. | Medium |
| **FR-AUTH-007** | The system shall automatically terminate user sessions and invalidate tokens upon explicit logout. | High |

---

## 13. Role-Based Authorization Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-RBAC-001** | The system shall enforce endpoint-level and query-level authorization using a strict Role-Based Access Control (RBAC) model implemented in the API gateway/middleware. | High |
| **FR-RBAC-002** | A user with `ROLE_STUDENT` shall be restricted to creating records, reading their own records, editing rejected records owned by their user ID, and viewing personal metrics. | High |
| **FR-RBAC-003** | A user with `ROLE_STUDENT` shall be strictly forbidden from accessing faculty review queues, approving/rejecting any records, or modifying academic year structures (HTTP 403 Forbidden). | High |
| **FR-RBAC-004** | A user with `ROLE_FACULTY` shall be authorized to inspect, approve, and reject any student submission within their department, as well as create their own faculty records. | High |
| **FR-RBAC-005** | A user with `ROLE_FACULTY` shall be forbidden from creating academic years, altering system configuration, or deleting user accounts. | High |
| **FR-RBAC-006** | A user with `ROLE_ADMIN` shall possess unrestricted authorization across all departmental endpoints, subject to audit logging for all mutations. | High |
| **FR-RBAC-007** | The system shall reject unauthorized API requests with standardized JSON error payloads and HTTP 401 (Unauthorized) or HTTP 403 (Forbidden) response codes. | High |

---

## 14. Academic-Year Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-AY-001** | The system shall represent academic years using standard institutional naming conventions (e.g., `2026-2027` or short label `2027`). | High |
| **FR-AY-002** | The system shall support exactly one "Active" Academic Year for write operations at any given time, while all past years are placed in "Archived/Read-Only" mode. | High |
| **FR-AY-003** | The system shall provide an explicit, authenticated "Create Next Academic Year" action in the HOD/Admin control panel. | High |
| **FR-AY-004** | Upon triggering "Create Next Academic Year", the system shall instantiate the next sequential academic year entity (e.g., `2027-2028`), initialize its dual-semester schema (Odd and Even), and replicate active category definitions and departmental configuration rules. | High |
| **FR-AY-005** | **Zero Data Propagation Constraint:** The system shall strictly NEVER clone, duplicate, or migrate student records, submissions, approval states, or files from the prior academic year into the newly created academic year. | High |
| **FR-AY-006** | Upon creation of the new academic year, the prior academic year shall be automatically set to `ARCHIVED` status, preventing any new submissions, approvals, or modifications. | High |
| **FR-AY-007** | The system shall maintain all records from prior academic years indefinitely in an immutable, read-only state, accessible via year-selector filters. | High |

### Acceptance Criteria: Create Next Academic Year Execution
* **Given** the current active academic year is `2026-2027` containing 450 verified student submissions and 12 categories,  
* **When** the HOD clicks "Create Next Academic Year" and confirms the modal dialog,  
* **Then** the system creates academic year `2027-2028`, initializes Odd and Even semesters for `2027-2028`, links the 12 active category schemas to `2027-2028`, marks `2026-2027` as `ARCHIVED`, and verifies that total submissions in `2027-2028` equals 0.

---

## 15. Semester Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-SEM-001** | Each Academic Year shall contain exactly two sequential semesters: `Odd Semester` (typically Months 1–6 / Autumn) and `Even Semester` (typically Months 7–12 / Spring). | High |
| **FR-SEM-002** | Every departmental submission shall be strictly bound to both an `academic_year_id` and a `semester_type` (`ODD` or `EVEN`). | High |
| **FR-SEM-003** | The HOD/Admin shall have controls to set the currently active semester (`ODD` or `EVEN`) for the department. | High |
| **FR-SEM-004** | When a semester is marked as `CLOSED` by the HOD, students shall be prevented from submitting new records under that semester unless explicitly granted an extension by Admin. | Medium |
| **FR-SEM-005** | The system shall allow users across all roles to query and filter all historical data by Semester across any Academic Year. | High |

---

## 16. Category Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-CAT-001** | The system shall support the following 14 core departmental record categories out of the box: | High |
| | 1. Research Papers (Journals / Conferences) | |
| | 2. Patents (Filed / Published / Granted) | |
| | 3. Capstone & Research Projects | |
| | 4. Student Internships | |
| | 5. Placement Offers & Campus Drives | |
| | 6. Departmental Events (Organized / Hosted) | |
| | 7. Workshops & Seminars Attended/Conducted | |
| | 8. Sports & Athletic Achievements | |
| | 9. Hackathons & Coding Competitions | |
| | 10. Student Academic & Extracurricular Achievements | |
| | 11. Faculty Achievements, Honors & Awards | |
| | 12. Conferences Attended / Keynote Talks | |
| | 13. Professional Certifications (NPTEL, Coursera, AWS, etc.) | |
| | 14. Other Departmental Records & MoUs | |
| **FR-CAT-002** | Each category shall enforce structured, typed metadata schemas (e.g., Research Papers requires `Title`, `Authors`, `Journal/Conference Name`, `ISSN/ISBN`, `DOI`, `Indexing [SCI/Scopus/UGC]`, `Publication Date`). | High |
| **FR-CAT-003** | The system shall allow HOD/Admin to enable or disable categories dynamically per academic year without modifying database DDL. | High |

---

## 17. Student Upload Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-UPL-001** | The system shall provide an intuitive multi-step or responsive single-page submission form with dynamic category-dependent fields. | High |
| **FR-UPL-002** | The system shall mandate the upload of at least one supporting proof document (e.g., certificate, published paper PDF, offer letter, score sheet) for every record submission. | High |
| **FR-UPL-003** | The system shall restrict allowed upload file formats strictly to: `.pdf`, `.png`, `.jpg`, and `.jpeg`. All executable files (`.exe`, `.sh`, `.bat`, `.js`, etc.) shall be rejected. | High |
| **FR-UPL-004** | The system shall enforce a strict file size ceiling of 10 MB per individual proof document. | High |
| **FR-UPL-005** | The system shall perform server-side MIME-type inspection (magic byte verification) to prevent file extension spoofing attacks. | High |
| **FR-UPL-006** | The system shall generate a unique cryptographic hash (SHA-256) for every uploaded document to detect duplicate uploads and ensure file integrity. | Medium |
| **FR-UPL-007** | The system shall provide real-time client-side upload progress indicators and validation feedback before network submission. | Medium |

---

## 18. Verification/Approval Workflow

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-VER-001** | Every newly submitted student record shall be initialized with the workflow status `PENDING_REVIEW`. | High |
| **FR-VER-002** | The system shall support a three-state core verification lifecycle: `PENDING_REVIEW`, `APPROVED`, and `REJECTED`. | High |
| **FR-VER-003** | Faculty and HOD users shall have authorization to review any `PENDING_REVIEW` submission within their department. | High |
| **FR-VER-004** | Approval action shall permanently transition the record to `APPROVED`, record `verified_by_user_id`, log the verification timestamp, and lock the record from further modification by students. | High |
| **FR-VER-005** | Rejection action shall strictly require a non-empty `rejection_reason` string (minimum 10 characters), update the status to `REJECTED`, record `verified_by_user_id`, and log the action timestamp. | High |
| **FR-VER-006** | Upon rejection, the submission shall become editable again by the submitting student. Once edited and resubmitted, the status must transition back to `PENDING_REVIEW`. | High |
| **FR-VER-007** | The system shall record a complete immutable version log of every status transition, including previous state, new state, actor ID, comments, and timestamp. | High |

```
+---------------------------------------------------------------------------------+
|                         Verification State Machine                              |
+---------------------------------------------------------------------------------+
|                                                                                 |
|   [Student Draft/Form]                                                          |
|            |                                                                    |
|            v (Submit)                                                           |
|    +------------------+                                                         |
|    |  PENDING_REVIEW  |<-----------------------------------+                     |
|    +------------------+                                    |                     |
|         |        |                                         |                     |
| (Approve)|        |(Reject + mandatory reason)              | (Resubmit with fix) |
|         |        |                                         |                     |
|         v        v                                         |                     |
|   +----------+  +----------+                               |                     |
|   | APPROVED |  | REJECTED |-------------------------------+                     |
|   +----------+  +----------+                                                     |
|    (Locked)      (Student Editable)                                              |
|                                                                                 |
+---------------------------------------------------------------------------------+
```

---

## 19. Document Management Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-DOC-001** | The system shall store all uploaded binary documents in an S3-compatible Object Storage service (e.g., AWS S3, MinIO, or Cloudflare R2). Raw files shall never be stored in the relational database. | High |
| **FR-DOC-002** | The relational database shall store file metadata only: `document_id`, `original_filename`, `storage_key`, `file_size_bytes`, `mime_type`, `sha256_hash`, and `uploaded_at`. | High |
| **FR-DOC-003** | Object storage keys shall follow a deterministic, partitioned directory structure: `documents/{academic_year}/{semester}/{category_code}/{uuid}_{sanitized_filename}`. | High |
| **FR-DOC-004** | All direct public read access to the storage bucket shall be blocked. Documents must only be accessible via time-limited, signed URLs (presigned URLs with max 15-minute validity) generated by the backend API. | High |
| **FR-DOC-005** | Uploaded documents associated with approved records shall be protected by retention locks against deletion during the active academic year. | High |

---

## 20. Search Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-SCH-001** | The system shall provide a multi-faceted search interface allowing users to search submissions across text fields (Student Name, Roll Number, Title, Guide Name, Company Name, Event Name). | High |
| **FR-SCH-002** | The search engine shall support concurrent filtering by: Academic Year, Semester (Odd/Even), Category, Verification Status (`APPROVED`, `PENDING_REVIEW`, `REJECTED`), and Date Range. | High |
| **FR-SCH-003** | The system shall utilize PostgreSQL GIN indexes or trigram matching (`pg_trgm`) to deliver search responses in under 200 ms for datasets up to 100,000 records. | High |
| **FR-SCH-004** | Search results shall enforce user role restrictions: students only see their own search hits; faculty and HOD see department-wide hits. | High |

---

## 21. Download Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-DWN-001** | The system shall permit users to download original proof documents strictly through authenticated API endpoints enforcing RBAC. | High |
| **FR-DWN-002** | Students shall only be permitted to download proof documents attached to their own submissions. | High |
| **FR-DWN-003** | Faculty and HOD/Admin shall be permitted to download proof documents for any submission within their department. | High |
| **FR-DWN-004** | The system shall support bulk-downloading of verified proof documents for an entire category or academic year, bundled into a single organized ZIP archive, restricted to HOD/Admin. | Medium |
| **FR-DWN-005** | Every document download event shall log the requesting user ID, IP address, and timestamp in the security audit log. | High |

---

## 22. Archive Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-ARC-001** | The system shall automatically archive an Academic Year upon the activation of the subsequent academic year by HOD/Admin. | High |
| **FR-ARC-002** | All data entities, records, and files associated with an archived academic year shall enter an immutable read-only state. | High |
| **FR-ARC-003** | The system shall guarantee permanent, non-expiring read and export access to all historical academic years for authorized faculty and administrators. | High |
| **FR-ARC-004** | The system shall provide an explicit "Academic Year Selector" in the navigation bar enabling seamless switching between current active records and historical archives. | High |
| **FR-ARC-005** | Archived records shall remain fully indexed and available for analytical queries, multi-year trend comparisons, and historical accreditation audit lookups. | High |

---

## 23. Audit-Log Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-AUD-001** | The system shall maintain an append-only, tamper-evident audit log table (`audit_logs`) in the database. | High |
| **FR-AUD-002** | Every state-altering action shall trigger an audit log record containing: `log_id`, `actor_user_id`, `actor_role`, `action_type` (`LOGIN`, `LOGOUT`, `CREATE`, `UPDATE`, `APPROVE`, `REJECT`, `DOWNLOAD`, `YEAR_ROLLOVER`), `entity_name`, `entity_id`, `old_value` (JSONB), `new_value` (JSONB), `ip_address`, `user_agent`, and `timestamp_utc`. | High |
| **FR-AUD-003** | The system shall strictly prevent updates (`UPDATE`) or deletions (`DELETE`) on the `audit_logs` table via database-level trigger restrictions and role permission revocations. | High |
| **FR-AUD-004** | The HOD/Admin portal shall provide an Audit Log Viewer with filtering by actor, action type, date range, and entity ID. | High |
| **FR-AUD-005** | Audit logs shall be retained for a minimum of 5 years to meet institutional accreditation compliance guidelines. | High |

---

## 24. Analytics Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-ANA-001** | The system shall deliver an interactive Analytics Dashboard powered by aggregated reporting tables, providing actionable departmental insights. | High |
| **FR-ANA-002** | The dashboard shall feature Key Performance Indicator (KPI) cards displaying: Total Submissions, Approval Rate (%), Total Research Publications, Patents Filed/Granted, Student Placement Percentage, and Total Internship Stipend Value. | High |
| **FR-ANA-003** | The system shall provide categorical breakdowns: Bar/Donut visualizations showing volume of activities across all 14 categories for any selected academic year. | High |
| **FR-ANA-004** | The system shall provide Semester Comparative Analytics: Side-by-side performance metrics comparing Odd Semester vs. Even Semester for any academic year. | High |
| **FR-ANA-005** | The system shall provide Multi-Year Trend Visualizations: Longitudinal graphs tracking research output, placement packages (Average/Highest CTC), and hackathon participation over the past 3 to 5 academic years. | High |
| **FR-ANA-006** | The system shall allow filtering analytics by student graduation batch, faculty guide, company name, and publication indexing tier (SCI, Scopus, UGC CARE). | Medium |

---

## 25. ETL/Data-Engineering Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-ETL-001** | The platform shall implement a decoupled, automated Python-based ETL (Extract, Transform, Load) pipeline using Pandas and SQLAlchemy. | High |
| **FR-ETL-002** | **Extraction Stage:** The ETL pipeline shall extract all verified records (`status = 'APPROVED'`) and relevant transactional metadata from the OLTP relational database. | High |
| **FR-ETL-003** | **Transformation Stage:** The ETL pipeline shall perform data normalization, type casting, date standardization (ISO 8601), null handling, deduplication, surrogate key generation, and metric aggregation. | High |
| **FR-ETL-004** | **Loading Stage:** The pipeline shall load transformed records into a dimensional star-schema reporting database (or designated reporting schema `warehouse_*` within PostgreSQL). | High |
| **FR-ETL-005** | The ETL pipeline shall support both automated scheduled batch execution (e.g., nightly cron job) and on-demand trigger execution initiated by HOD/Admin. | High |
| **FR-ETL-006** | The ETL pipeline shall maintain an `etl_pipeline_runs` metadata ledger recording `run_id`, `start_time`, `end_time`, `rows_extracted`, `rows_loaded`, `status` (`SUCCESS`, `FAILED`), and `error_trace`. | High |
| **FR-ETL-007** | The ETL pipeline shall execute idempotently: executing the pipeline repeatedly against the same source snapshot must produce identical data warehouse states without duplicate records. | High |

```
+-----------------------------------------------------------------------------------+
|                         Data Engineering & ETL Workflow                           |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  [OLTP Database]              [Data Quality Engine]            [Reporting Warehouse]|
|   - submissions (Approved)      - Schema Validation             - fact_submissions |
|   - users                       - Range / Regex Checks          - dim_student      |
|   - categories                  - Anomaly Flags                 - dim_category     |
|   - academic_years                      |                       - dim_academic_year|
|         |                               |                       - dim_semester     |
|         v (Extract)                     v (Cleanse & Transform)         |          |
|    +---------+       SQL / Pandas     +-------------+      Load         v          |
|    | Extractor| --------------------> | Transformer | ----------------> [Star      |
|    +---------+                        +-------------+                  Schema]     |
|                                                                             |      |
|                                                                             v      |
|                                                                       [Dashboard & |
|                                                                        Accreditation|
|                                                                        Reports]    |
+-----------------------------------------------------------------------------------+
```

---

## 26. Data-Quality Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-DQ-001** | The data pipeline shall execute automated Data Quality (DQ) validation checks prior to loading transformed batches into the reporting tables. | High |
| **FR-DQ-002** | **Completeness Validation:** The system shall flag and quarantine records missing mandatory categorical fields (e.g., publication missing DOI/ISSN, placement missing CTC/package). | High |
| **FR-DQ-003** | **Format & Range Validation:** The system shall validate field constraints (e.g., GPA between 0.00 and 10.00, salary CTC >= 0, date ranges where event end date >= event start date). | High |
| **FR-DQ-004** | **Referential Integrity Validation:** The system shall verify that all foreign keys link to valid, active student, faculty, and academic year entities. | High |
| **FR-DQ-005** | **Quarantine Management:** Records failing DQ checks shall be logged into a `data_quality_issues` table with error codes and descriptions, without halting the entire pipeline run for valid records. | High |
| **FR-DQ-006** | The HOD/Admin portal shall display a Data Quality Health Index (%) and list of quarantined items requiring administrative review. | Medium |

---

## 27. Data Warehouse/Reporting Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-DWH-001** | The platform shall maintain a dimensional Data Warehouse schema designed under Kimball dimensional modeling principles (Star Schema). | High |
| **FR-DWH-002** | The warehouse shall implement the following Conformed Dimensions: | High |
| | - `dim_academic_year` (Year PK, Year Name, Start Date, End Date, Status) | |
| | - `dim_semester` (Semester PK, Semester Code [ODD/EVEN], Academic Calendar Term) | |
| | - `dim_category` (Category PK, Category Code, Category Name, Domain) | |
| | - `dim_student` (Student PK, Roll Number, Enrollment Year, Batch, Gender) | |
| | - `dim_faculty` (Faculty PK, Employee ID, Designation, Specialization) | |
| | - `dim_date` (Date PK, Calendar Date, Month, Quarter, Year, DayOfWeek) | |
| **FR-DWH-003** | The warehouse shall implement the following Central Fact Tables: | High |
| | - `fact_submissions` (Submission PK, Dim Foreign Keys, Submission Count, Approval Duration Days, Impact Score) | |
| | - `fact_placements` (Placement PK, Dim Foreign Keys, CTC LPA, Stipend Monthly, Placement Count) | |
| | - `fact_research_publications` (Publication PK, Dim Foreign Keys, Citations Count, Impact Factor, Indexing Tier) | |
| **FR-DWH-004** | The reporting schema shall provide pre-aggregated materialized views for high-frequency queries (e.g., annual publications summary, semester placement statistics). | Medium |

---

## 28. Accreditation Report Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-ACC-001** | The system shall provide automated report generators tailored to Indian and international accreditation frameworks: NAAC (Criteria 3 & 5), NBA (Criteria 4 & 5), and NIRF. | High |
| **FR-ACC-002** | **NAAC Criterion 3 Report:** The system shall compile certified tables of Faculty Research Papers in indexed journals, Books/Chapters published, and Sponsored Research Projects for any target assessment window. | High |
| **FR-ACC-003** | **NAAC Criterion 5 Report:** The system shall compile certified tables of Student Placements, Higher Education Progression, Competitive Exam Qualifiers (GATE/GRE), and Sports/Cultural achievements. | High |
| **FR-ACC-004** | **NBA Criterion 4 & 5 Report:** The system shall aggregate Student Performance in Capstone Projects, Industry Internships, Professional Society activities, and Faculty Contribution metrics. | High |
| **FR-ACC-005** | Every generated accreditation report shall include direct hyperlinked document reference codes matching physical/S3 proof identifiers for seamless audit verification. | High |

---

## 29. PDF/Excel/CSV Export Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-EXP-001** | The system shall support one-click exports of any filtered data table or report into standard `.xlsx` (Excel), `.csv`, and `.pdf` formats. | High |
| **FR-EXP-002** | **Excel/CSV Export Structure:** Exported spreadsheets shall feature clean tabular layouts, sanitized strings (preventing CSV formula injection attacks), explicit column headers, and UTF-8 encoding. | High |
| **FR-EXP-003** | **PDF Export Layout:** Exported PDF documents shall feature formal institutional headers (College Name, Department Logo, Academic Year, Date of Generation), structured data tables with zebra striping, and an official HOD sign-off block. | High |
| **FR-EXP-004** | The system shall stream large exports in chunks to prevent server memory exhaustion when exporting datasets exceeding 10,000 rows. | Medium |
| **FR-EXP-005** | All export actions shall be authorized based on user role: students export personal portfolios; faculty export class/category data; HOD/Admin export full departmental data. | High |

---

## 30. Security Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-SEC-001** | **Transport Encryption:** All network traffic between client browsers, API servers, and storage backends shall be strictly encrypted using TLS 1.3 (with TLS 1.2 minimum). | High |
| **NFR-SEC-002** | **Cryptographic Storage:** All user passwords shall be hashed using bcrypt (cost factor 12). Sensitive secrets (API keys, JWT signing keys, S3 credentials) shall be stored in secure environment variables and never committed to source control. | High |
| **NFR-SEC-003** | **Input Sanitization & Injection Prevention:** The system shall utilize parameterized SQL queries (via SQLAlchemy ORM) to prevent SQL injection. All user-supplied strings shall be sanitized to protect against Cross-Site Scripting (XSS). | High |
| **NFR-SEC-004** | **CSRF & CORS Defense:** The API shall configure explicit Cross-Origin Resource Sharing (CORS) whitelists restricting origins to designated domain names. CSRF protection shall be enforced on state-changing endpoints. | High |
| **NFR-SEC-005** | **File Upload Security:** Uploaded files shall undergo strict MIME validation, size limit checks, file name sanitization (stripping relative path characters `../`), and storage under randomized UUID keys. | High |
| **NFR-SEC-006** | **Brute-Force Rate Limiting:** The API gateway shall enforce rate limiting on authentication endpoints (maximum 5 failed login attempts per IP per 15 minutes before lockout). | High |

---

## 31. Privacy Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-PRV-001** | The platform shall enforce student data privacy by restricting access to personal contact details (phone, personal address) exclusively to authorized faculty and HOD. | High |
| **NFR-PRV-002** | Students shall have zero visibility into other students' private records, grades, or placement stipend amounts unless anonymized in aggregate department dashboards. | High |
| **NFR-PRV-003** | The system shall comply with institutional data handling policies and national digital personal data protection principles regarding consent, storage limitation, and purpose specification. | Medium |

---

## 32. Backup and Recovery Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-BCK-001** | **Database Automated Backups:** The system shall execute daily automated physical or logical backups (`pg_dump`) of the PostgreSQL database at 02:00 AM UTC. | High |
| **NFR-BCK-002** | **Point-in-Time Recovery (PITR):** The production database shall maintain Write-Ahead Logging (WAL) archiving enabling recovery to any specific point in time within the preceding 7 days. | High |
| **NFR-BCK-003** | **Object Storage Redundancy:** Document storage shall utilize versioned buckets or cross-region replication to safeguard against accidental file deletion. | High |
| **NFR-BCK-004** | **Recovery Objectives:** The system shall achieve a Recovery Point Objective (RPO) of <= 24 hours and a Recovery Time Objective (RTO) of <= 2 hours in the event of hardware or cluster failure. | High |
| **NFR-BCK-005** | Backup restoration procedures shall be tested and verified at least once per academic semester. | Medium |

---

## 33. Notification Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-NOT-001** | The platform shall feature an in-app notification center displaying real-time and persistent alerts to users regarding submission status updates. | High |
| **FR-NOT-002** | The system shall generate an immediate notification to a student whenever a submission is approved or rejected (including rejection reason preview). | High |
| **FR-NOT-003** | The system shall alert faculty members when new submissions are submitted to their assigned verification queue. | Medium |
| **FR-NOT-004** | The system shall alert HOD/Admin upon the successful completion or unexpected failure of scheduled ETL pipeline runs. | Medium |

---

## 34. System Architecture Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-ARC-001** | The platform shall follow a modular, three-tier architecture comprising: Client Presentation Layer (SPA), Application Backend API Layer (REST), and Persistence & Analytical Storage Layer. | High |
| **NFR-ARC-002** | **Frontend Technology:** Built using modern TypeScript/JavaScript with React or Next.js, implementing a responsive UI, state management, and accessible components. | High |
| **NFR-ARC-003** | **Backend Technology:** Built using Python with the FastAPI framework, leveraging asynchronous request handling, Pydantic data validation, and SQLAlchemy ORM. | High |
| **NFR-ARC-004** | **Relational Storage:** PostgreSQL 15+ configured with separate schemas for OLTP transactional data (`cddp_core`) and OLAP reporting data (`cddp_analytics`). | High |
| **NFR-ARC-005** | **Object Storage:** S3-compatible API (AWS S3 or locally hosted MinIO instance for on-premise departmental servers). | High |
| **NFR-ARC-006** | **Decoupled Analytics:** Analytical queries and heavy export jobs shall target the reporting warehouse tables to eliminate query contention on transactional OLTP tables. | High |

```
+-----------------------------------------------------------------------------------+
|                           System Architecture Diagram                             |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  [Client Layer]         Web Browser (React / Next.js SPA)                         |
|                                |                                                  |
|                                v HTTPS / TLS 1.3 (REST API + JWT)                 |
|  [API Gateway / App Layer] FastAPI Application Server (Python 3.11+)             |
|                                |                                                  |
|            +-------------------+--------------------+                             |
|            |                                        |                             |
|            v SQL (OLTP queries)                     v S3 API (Presigned URLs)     |
|  [OLTP Database] PostgreSQL            [Secure Object Storage] MinIO / AWS S3     |
|   Schema: cddp_core                     Bucket: cddp-proof-documents             |
|   (Users, Submissions, Audits)          (Partitioned PDFs/Images)                 |
|            |                                                                      |
|            v (Extract)                                                            |
|  [ETL & Analytics Pipeline] Python / Pandas ETL Engine                            |
|            |                                                                      |
|            v (Load Star Schema)                                                   |
|  [OLAP Warehouse] PostgreSQL Schema: cddp_analytics                               |
|   (dim_*, fact_submissions, fact_placements)                                      |
|            |                                                                      |
|            v (Serve KPIs & Reports)                                               |
|  [Analytics & Reporting] Executive Dashboard / PDF & Excel Export Generators     |
|                                                                                   |
+-----------------------------------------------------------------------------------+
```

---

## 35. Database Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **FR-DB-001** | The database shall enforce Third Normal Form (3NF) across all transactional OLTP tables to ensure referential integrity, eliminate data duplication, and avoid update anomalies. | High |
| **FR-DB-002** | Foreign key constraints with `ON DELETE RESTRICT` shall be enforced on critical relationships (e.g., cannot delete an academic year that has associated submissions). | High |
| **FR-DB-003** | Soft deletes (`is_active = FALSE` or `deleted_at`) shall be utilized for user accounts and categories to maintain historical referential validity. | High |
| **FR-DB-004** | Database migrations shall be fully versioned and managed using Alembic, allowing deterministic forward and rollback schema migrations. | High |
| **FR-DB-005** | Strategic B-tree and composite indexes shall be established on foreign keys and high-frequency search fields (`academic_year_id`, `semester_type`, `category_id`, `status`, `student_id`). | High |

---

## 36. Performance Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-PRF-001** | **API Response Time:** 95% of standard transactional API requests (fetching submissions, viewing dashboard stats) shall respond within <= 250 milliseconds under standard departmental load (100 concurrent users). | High |
| **NFR-PRF-002** | **Search Latency:** Full-text and faceted search queries shall return results within <= 200 milliseconds. | High |
| **NFR-PRF-003** | **Document Upload Latency:** Proof file upload endpoints shall achieve processing hand-off to object storage within <= 1.5 seconds for a 5 MB payload on standard campus broadband. | Medium |
| **NFR-PRF-004** | **Report Generation Time:** Standard PDF and Excel reports (< 1,000 rows) shall render and initiate client download within <= 3.0 seconds. | High |
| **NFR-PRF-005** | **Batch ETL Runtime:** The scheduled ETL transformation pipeline shall complete processing of up to 50,000 academic records in under 3 minutes. | Medium |

---

## 37. Scalability Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-SCL-001** | The platform shall effortlessly handle the data volume of an active collegiate department: up to 2,000 active students, 100 faculty members, and 20,000 annual submission records over a 10-year lifespan without architectural redesign. | High |
| **NFR-SCL-002** | The backend FastAPI service shall run as stateless containers capable of horizontal scaling behind a reverse proxy (e.g., NGINX) if concurrent request volume increases. | Medium |
| **NFR-SCL-003** | The database connection pool (via SQLAlchemy and asyncpg) shall be dynamically configured with max connections and pool recycling to prevent connection starvation. | High |

---

## 38. Availability Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-AVL-001** | The platform shall maintain a minimum operational uptime of 99.5% during active academic semesters, excluding scheduled maintenance windows. | High |
| **NFR-AVL-002** | Routine maintenance, schema migrations, and updates shall be scheduled during off-peak windows (between 11:00 PM and 04:00 AM IST) with advance notice displayed on the dashboard. | Medium |
| **NFR-AVL-003** | The API server shall expose a `/health` endpoint providing live dependency status (Database connection, Object Storage ping, Redis/cache status). | High |

---

## 39. Error-Handling Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-ERR-001** | The API shall intercept all unhandled exceptions and return consistent RFC 7807 problem details in JSON format: `{ "error_code": "...", "message": "...", "details": {...}, "timestamp": "..." }`. | High |
| **NFR-ERR-002** | Raw server stack traces, database schema details, or environment secrets shall never be leaked in client-facing error responses. | High |
| **NFR-ERR-003** | The frontend application shall implement React Error Boundaries to prevent full-screen crashes, providing graceful retry prompts when a component fails. | High |
| **NFR-ERR-004** | Failed background tasks and ETL jobs shall capture complete stack traces into the `etl_pipeline_runs` table and trigger administrative alerts. | High |

---

## 40. Logging Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-LOG-001** | The application backend shall implement structured JSON logging using Python's `structlog` or `logging` library. | High |
| **NFR-LOG-002** | Every incoming HTTP request shall be assigned a unique `X-Correlation-ID` (UUIDv4) that propagates through all log messages generated during request execution. | High |
| **NFR-LOG-003** | Log severity levels (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) shall be strictly categorized. In production, logs shall default to `INFO` level. | High |
| **NFR-LOG-004** | Personally Identifiable Information (passwords, JWT tokens, personal phone numbers) shall be explicitly masked or redacted from application logs. | High |

---

## 41. Testing Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-TST-001** | **Unit Testing:** Backend business logic, Pydantic schemas, and data transformation scripts shall have unit tests with a target minimum code coverage of 80% using `pytest`. | High |
| **NFR-TST-002** | **Integration Testing:** All REST API endpoints and database transaction flows (submission, approval, rejection, rollover) shall be verified via integration tests against a test PostgreSQL instance. | High |
| **NFR-TST-003** | **ETL & Data Quality Testing:** The ETL pipeline shall include automated tests validating that sample raw transactional datasets produce accurate star-schema aggregations and trigger expected data-quality quarantine flags. | High |
| **NFR-TST-004** | **End-to-End (E2E) Testing:** Critical user journeys (Student submission -> Faculty review & reject -> Student resubmit -> Faculty approve -> HOD view in report) shall be verified via automated browser testing (Playwright or Cypress). | Medium |

---

## 42. Deployment Requirements

| Requirement ID | Requirement Description | Priority |
|---|---|---|
| **NFR-DEP-001** | The entire platform shall be fully containerized using Docker and orchestratable via a production-grade `docker-compose.yml` specification. | High |
| **NFR-DEP-002** | Containers shall include: `cddp-frontend` (NGINX serving Next.js/React static build), `cddp-backend` (FastAPI / Uvicorn), `cddp-db` (PostgreSQL), `cddp-storage` (MinIO for on-premise deployments), and `cddp-etl` (scheduled worker). | High |
| **NFR-DEP-003** | Environment configuration shall be driven strictly by 12-factor application methodology using `.env` files with explicit separation between development, staging, and production environments. | High |
| **NFR-DEP-004** | Database migrations shall execute automatically as an init-container or startup pre-hook before the backend API begins serving traffic. | High |

---

## 43. Future Enhancements
The following features are designated for post-MVP releases:

1. **Apache Airflow / Prefect Workflow Orchestration:** Migrating the standalone Python ETL script to an enterprise DAG workflow orchestrator for advanced DAG dependencies and distributed execution.
2. **dbt (data build tool) Integration:** Refactoring reporting models into version-controlled SQL transformation graphs with automated data documentation and tests.
3. **Power BI / Apache Superset Native Connectors:** Direct read-replica direct connection allowing department leadership to build ad-hoc drag-and-drop visualizations.
4. **Automated WhatsApp / Email Alerts:** Automated transactional messaging for pending submissions and critical review notices via SendGrid/Twilio.
5. **DigiLocker / Academic Bank of Credits (ABC) Integration:** Integration with national digital credentials infrastructure for instant academic verification.
6. **Multi-Department Campus Rollout:** Upgrading schema to support multiple campus departments within a single institutional hierarchy.

---

## 44. MVP Scope
The Minimum Viable Product (MVP) covers all features required to run a full academic year cycle for **one college department**:

1. **Authentication & RBAC:** Student, Faculty, and HOD/Admin roles with secure JWT authentication and password hashing.
2. **Academic Hierarchy:** Management of current Academic Year with Odd/Even Semesters and historical archive mode.
3. **The "Create Next Academic Year" Action:** Automatic rollover creating empty structure for the next year while preserving past years untouched.
4. **All 14 Departmental Categories:** Full data entry schemas and verification queues for research papers, patents, projects, internships, placements, hackathons, events, etc.
5. **Document Vault:** Secure upload and presigned download of proof documents (PDF/JPG/PNG <= 10 MB) via S3/MinIO.
6. **Approval Workflow:** Faculty/HOD verification queue with one-click approve, mandatory rejection reason, and student resubmission.
7. **Full Audit Trail:** Immutable log of all logins, uploads, status updates, and rollovers.
8. **Search & Filter:** Multi-field search and faceted filtering across status, categories, semesters, and years.
9. **Python ETL & Reporting Star Schema:** Core extraction and transformation pipeline loading dimensional tables and computing aggregate statistics.
10. **Interactive Analytics Dashboard:** Departmental KPI cards, category distribution, semester comparisons, and placement metrics.
11. **Accreditation Export Engine:** One-click generation of Excel, CSV, and formatted PDF reports for departmental and NAAC/NBA auditing.
12. **Containerized Deployment:** Dockerized environment for immediate local or campus server deployment.

---

## 45. Features Explicitly Excluded from MVP
To ensure delivery of a robust, realistic, and production-ready core, the following are explicitly out of scope for the MVP:

* **No Artificial Intelligence / LLM Summarizers:** No automatic certificate parsing, OCR text extraction, or AI chatbots.
* **No Multi-College / Multi-Tenant Architecture:** The system is explicitly scoped to one academic department.
* **No Blockchain Credentials:** No decentralized or distributed ledger verification mechanisms.
* **No Microservices Architecture:** The system utilizes a clean, modular monolith backend (FastAPI) to eliminate distributed networking overhead.
* **No Payment Gateway Integration:** No fee collection for events or registrations.
* **No Mobile Native Apps:** The platform is delivered exclusively as a responsive web application optimized for desktop and mobile browsers.

---

## Appendix: Acceptance Criteria Matrix for Core Workflows

### Scenario 1: Academic Year Transition & Data Isolation
```gherkin
Scenario: Admin creates the next academic year
  Given the current active academic year is "2026-2027"
    And "2026-2027" contains 520 student records and 14 active categories
  When the HOD logs in and navigates to the Academic Calendar settings
    And clicks the "Create Next Academic Year" button
    And confirms the prompt "Initialize 2027-2028?"
  Then the system creates new academic year "2027-2028"
    And marks "2026-2027" as ARCHIVED (read-only)
    And marks "2027-2028" as ACTIVE
    And initializes "Odd Semester" and "Even Semester" under "2027-2028"
    And replicates the 14 category schemas into "2027-2028"
    And the total count of submissions in "2027-2028" is exactly 0
    And all 520 submissions in "2026-2027" remain fully readable and downloadable
```

### Scenario 2: Student Upload, Rejection, and Resubmission Cycle
```gherkin
Scenario: Student submits paper, faculty rejects with reason, student fixes and resubmits
  Given student "Alice" (Roll: CS202401) is logged in
  When Alice submits a Research Paper record for "2026-2027 / Odd Semester"
    And uploads a 2MB PDF proof certificate
  Then the submission status is set to "PENDING_REVIEW"
    And the record appears in the Faculty Verification Queue

  When Faculty "Dr. Smith" reviews the submission
    And notices the conference acceptance letter is missing
    And enters rejection reason: "Missing official conference acceptance email and paper camera-ready copy"
    And confirms the rejection
  Then the submission status changes to "REJECTED"
    And Alice sees the rejection reason on her dashboard
    And Alice's record is unlocked for editing

  When Alice uploads the camera-ready copy PDF and clicks "Resubmit"
  Then the submission status returns to "PENDING_REVIEW"
    And an audit log entry records the revision
    And the record reappears in Dr. Smith's verification queue
```

### Scenario 3: Automated ETL Execution and Star-Schema Verification
```gherkin
Scenario: ETL pipeline extracts approved records and populates reporting tables
  Given 50 new student submissions have been marked "APPROVED" in the transactional database
  When the ETL synchronization pipeline executes (via cron or HOD manual trigger)
  Then the extractor fetches all 50 approved records
    And the data quality engine validates that no mandatory fields are null
    And the transformer maps records into "fact_submissions" and related dimension tables
    And the "fact_submissions" table row count increments by 50
    And the Analytics Dashboard KPI "Total Verified Submissions" immediately reflects the new total
    And the ETL run log records status "SUCCESS" with zero quarantine errors
```

---
*End of Software Requirements Specification (SRS) - College Departmental Data Platform (CDDP)*
