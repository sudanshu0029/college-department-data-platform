# System Architecture Document (SAD)
## College Departmental Data Platform (CDDP)

**Document Version:** 1.0.0  
**Status:** Baseline Architectural Specification  
**Target Environment:** Single Academic Department (Modular Monolith)  
**Primary Tech Stack:** Next.js/React + FastAPI (Python) + PostgreSQL (OLTP & OLAP schemas) + MinIO/S3 + Pandas ETL + Docker Compose  
**File Reference:** `03_System_Architecture.md`  

---

## Table of Contents
1. [Architecture Overview](#1-architecture-overview)
2. [Architecture Goals](#2-architecture-goals)
3. [Architecture Principles](#3-architecture-principles)
4. [System Context](#4-system-context)
5. [Logical Architecture](#5-logical-architecture)
6. [Physical/Deployment Architecture](#6-physicaldeployment-architecture)
7. [Component Architecture](#7-component-architecture)
8. [Frontend Architecture](#8-frontend-architecture)
9. [Backend Architecture](#9-backend-architecture)
10. [Authentication Architecture](#10-authentication-architecture)
11. [Authorization/RBAC Architecture](#11-authorizationrbac-architecture)
12. [PostgreSQL OLTP Architecture](#12-postgresql-oltp-architecture)
13. [Object Storage Architecture](#13-object-storage-architecture)
14. [Document Upload Architecture](#14-document-upload-architecture)
15. [Secure Document Download Architecture](#15-secure-document-download-architecture)
16. [Academic-Year Architecture](#16-academic-year-architecture)
17. [Student Verification Workflow Architecture](#17-student-verification-workflow-architecture)
18. [Audit Logging Architecture](#18-audit-logging-architecture)
19. [ETL Architecture](#19-etl-architecture)
20. [Data-Quality Architecture](#20-data-quality-architecture)
21. [Analytics Database Architecture](#21-analytics-database-architecture)
22. [Dimensional/Star-Schema Architecture](#22-dimensionalstar-schema-architecture)
23. [Dashboard Architecture](#23-dashboard-architecture)
24. [Accreditation Report Architecture](#24-accreditation-report-architecture)
25. [Notification Architecture](#25-notification-architecture)
26. [Backup and Recovery Architecture](#26-backup-and-recovery-architecture)
27. [Security Architecture](#27-security-architecture)
28. [Network/Security Boundaries](#28-networksecurity-boundaries)
29. [API Communication](#29-api-communication)
30. [Data Flow Specifications](#30-data-flow-specifications)
31. [Deployment Architecture](#31-deployment-architecture)
32. [Docker Compose Architecture](#32-docker-compose-architecture)
33. [Monitoring and Logging](#33-monitoring-and-logging)
34. [Failure Scenarios](#34-failure-scenarios)
35. [Scalability Strategy](#35-scalability-strategy)
36. [Future Migration Strategy](#36-future-migration-strategy)
37. [Technology Decisions](#37-technology-decisions)
38. [Architecture Trade-Offs](#38-architecture-trade-offs)
39. [MVP Boundaries](#39-mvp-boundaries)

---

## 1. Architecture Overview
The College Departmental Data Platform (CDDP) is an integrated, dual-engine academic records management and data engineering platform engineered for a single collegiate academic department.

The platform marries a high-integrity **Operational (OLTP)** system—governing student record submissions, document evidence uploads, multi-tiered faculty verification, and academic year lifecycles—with an **Analytical (OLAP)** data pipeline that validates data quality, extracts approved departmental metrics, transforms records into a star schema, and powers executive dashboards and statutory accreditation dossiers (NAAC, NBA, NIRF).

The system is structured as a **Modular Monolith** using **FastAPI (Python)**, **PostgreSQL 15+**, **S3-compatible object storage (MinIO/AWS S3)**, and a **Next.js/React** single-page web client.

---

## 2. Architecture Goals
* **G-01: Absolute Data Integrity:** Enforce transactional atomicity and strict referential integrity for student records, preventing unverified or orphaned claims.
* **G-02: Zero Data Contamination Across Academic Years:** Isolate academic years such that rolling over to a new calendar creates operational structure without duplicating past historical records.
* **G-03: Strict Separation of OLTP and OLAP Concerns:** Guarantee that analytical aggregations and heavy accreditation report exports never degrade transactional submission throughput.
* **G-04: Non-Repudiation and Complete Auditability:** Maintain an immutable, append-only log of every state transition, approval, rejection, and administrative configuration change.
* **G-05: Secure Object Isolation:** Shield private proof documents behind authenticated, time-limited presigned URLs with zero direct public bucket exposure.
* **G-06: Production Realism for Single-Department Deployment:** Deliver high resilience, testability, and clear container orchestration without the overhead of microservices.

---

## 3. Architecture Principles
1. **Principle of Least Privilege (PoLP):** Permissions are explicitly declared, checked at API route gateways, and reinforced by PostgreSQL Row-Level Security (RLS).
2. **Modular Monolith over Microservices:** Keep domain boundaries clean inside a unified FastAPI process, eliminating network-hop latencies, distributed transaction complexities (SAGA), and multi-service deployment friction.
3. **Storage Tiering (Metadata vs. Binaries):** PostgreSQL stores structured relational metadata and hashes; S3/MinIO stores unstructured binary files.
4. **Idempotent Data Engineering:** The ETL pipeline can execute repeatedly over identical raw transactional datasets without producing duplicate dimensional rows or skewed metrics.
5. **Fail-Safe Quarantine over Data Loss:** Records failing data-quality validation rules are diverted to a quarantine ledger for audit, never silently dropped or allowed to corrupt analytical marts.
6. **Defensive Separation of Administrative Privileges:** Technical administrators (`ROLE_ADMIN`) maintain user accounts and server infrastructure but are barred from academic approvals (`APPROVE`/`REJECT`).

---

## 4. System Context

The System Context diagram illustrates the boundary of the CDDP and how human actors and external systems interact with the platform.

```mermaid
C4Context
    title System Context Diagram - College Departmental Data Platform (CDDP)

    Person(student, "Student", "Submits records, uploads proofs, tracks verification status")
    Person(faculty, "Faculty Member", "Verifies/rejects student claims, manages personal research")
    Person(hod, "Head of Department", "Academic oversight, annual rollover, accreditation reports")
    Person(admin, "Department IT Admin", "User provisioning, system configuration, ETL operations")

    System_Boundary(cddp_system, "College Departmental Data Platform") {
        System(web_app, "CDDP Web Portal (Next.js/React)", "Single-Page Application providing role-tailored dashboards")
        System(api_backend, "CDDP API Server (FastAPI)", "Modular monolith handling business logic, RBAC, workflows")
        SystemDb(oltp_db, "PostgreSQL (cddp_core)", "Transactional storage for users, submissions, and audit trails")
        SystemDb(olap_db, "PostgreSQL (cddp_analytics)", "Star-schema dimensional warehouse for analytics")
        SystemDb(obj_store, "Object Storage (MinIO / S3)", "Private encrypted storage for proof PDFs and images")
        System(etl_worker, "ETL & Data Quality Engine", "Python/Pandas batch pipeline syncing approved records")
    }

    System_Ext(smtp_server, "SMTP Server", "Dispatches transactional email alerts")

    Rel(student, web_app, "Submits records, views status", "HTTPS")
    Rel(faculty, web_app, "Reviews claims, approves/rejects", "HTTPS")
    Rel(hod, web_app, "Runs rollovers, exports reports", "HTTPS")
    Rel(admin, web_app, "Manages users, monitors ETL", "HTTPS")

    Rel(web_app, api_backend, "REST API Calls + JWT", "JSON/HTTPS")
    Rel(api_backend, oltp_db, "Reads & Writes (ACID)", "PostgreSQL Wire Protocol")
    Rel(api_backend, obj_store, "Generates Presigned URLs / Uploads", "S3 API")
    Rel(api_backend, olap_db, "Reads Analytical Metrics", "PostgreSQL Wire Protocol")
    Rel(etl_worker, oltp_db, "Extracts Approved Records", "SQL Read")
    Rel(etl_worker, olap_db, "Loads Dimensional Tables", "SQL Write")
    Rel(api_backend, smtp_server, "Sends notifications", "SMTP/TLS")
```

---

## 5. Logical Architecture

The platform is structured into seven discrete architectural layers:

```
+-----------------------------------------------------------------------------------+
| 1. Presentation Layer (Next.js / React Web Client)                                |
|    - Student Portal  | Faculty Queue  | HOD Dashboard  | Admin Control Console    |
|    - Dynamic Forms   | PDF Previewer  | KPI Charts     | Report Export Modals     |
+-----------------------------------------------------------------------------------+
                                         |  HTTPS (REST + JWT)
+-----------------------------------------------------------------------------------+
| 2. API Gateway & Middleware Layer (FastAPI)                                       |
|    - CORS / Security Headers | Correlation ID Tracer | Rate Limiter               |
|    - JWT Authenticator       | RBAC Route Guards     | Global Exception Handler   |
+-----------------------------------------------------------------------------------+
                                         |
+-----------------------------------------------------------------------------------+
| 3. Application / Service Layer (FastAPI Domain Services)                          |
|    - AuthService             | SubmissionService     | VerificationService        |
|    - AcademicYearService     | DocumentService       | AuditService               |
|    - ReportService           | NotificationService   | ETLTriggerService          |
+-----------------------------------------------------------------------------------+
                                         |
+-----------------------------------------------------------------------------------+
| 4. Data Access Layer (SQLAlchemy 2.0 ORM + Alembic)                              |
|    - Repositories (CRUD)     | Unit of Work Pattern  | Row-Level Security Enforcer|
+-----------------------------------------------------------------------------------+
                   |                                             |
+--------------------------------------+      +-------------------------------------+
| 5. Transactional Storage (OLTP)      |      | 6. Binary Object Storage            |
|    - PostgreSQL Schema: `cddp_core`  |      |    - MinIO / AWS S3 Bucket          |
|    - Users, Submissions, Proof Meta, |      |    - `cddp-proof-documents`         |
|      Workflow Logs, Audit Trails     |      |    - Partitioned deterministic keys |
+--------------------------------------+      +-------------------------------------+
                   |
                   | (Scheduled / On-Demand Extract)
+-----------------------------------------------------------------------------------+
| 7. Data Engineering & Analytics Layer (Python + Pandas + SQL)                     |
|    - Extraction Engine       | Data Quality Validator (Completeness, Range, Rules)|
|    - Quarantine Ledger       | Dimensional Transformer (Conformed Dimensions)     |
|    - Reporting Warehouse Schema: `cddp_analytics` (Star Schema Facts & Dimensions)|
+-----------------------------------------------------------------------------------+
```

---

## 6. Physical/Deployment Architecture

The deployment topology utilizes Docker Compose to run isolated containerized services on a host Linux/macOS server:

```mermaid
graph TD
    subgraph Host_Server ["On-Premise / Cloud Linux Host (e.g., Ubuntu 22.04 LTS)"]
        subgraph Ingress ["Reverse Proxy & Web Server"]
            NGINX["NGINX Container (:80 / :443)"]
        end

        subgraph Application_Tier ["Application Tier"]
            FRONTEND["Next.js Container (:3000)"]
            BACKEND["FastAPI Uvicorn Container (:8000)"]
            ETL_CRON["ETL Worker Container (Python / Cron)"]
        end

        subgraph Persistence_Tier ["Persistence & Storage Tier"]
            POSTGRES[("PostgreSQL 15+ Container (:5432)
            - Schema: cddp_core
            - Schema: cddp_analytics")]
            MINIO[("MinIO S3 Storage Container (:9000 / :9001)
            - Bucket: cddp-proof-documents")]
        end

        subgraph Volumes ["Encrypted Docker Host Volumes"]
            PG_DATA[("pg_data_vol")]
            MINIO_DATA[("minio_data_vol")]
        end
    end

    CLIENT["Client Browser (HTTPS)"] -->|Requests| NGINX
    NGINX -->|/ static routes| FRONTEND
    NGINX -->|/api/* routes| BACKEND
    BACKEND -->|SQL Queries| POSTGRES
    BACKEND -->|S3 Presigned URLs / Checks| MINIO
    ETL_CRON -->|Extract raw / Load facts| POSTGRES
    POSTGRES --- PG_DATA
    MINIO --- MINIO_DATA
```

---

## 7. Component Architecture

```mermaid
graph LR
    subgraph Client ["Client Browser"]
        UI["React / Next.js SPA"]
    end

    subgraph FastAPI_Backend ["FastAPI Modular Monolith"]
        API["API Routers"]
        SEC["Security & RBAC Guard"]
        SUB_SVC["Submission Service"]
        VER_SVC["Verification Service"]
        AY_SVC["Academic Year Service"]
        DOC_SVC["Document Service"]
        AUD_SVC["Audit Logging Service"]
        REP_SVC["Reporting Engine"]
    end

    subgraph Storage ["Storage Layer"]
        OLTP[("cddp_core (OLTP)")]
        OLAP[("cddp_analytics (OLAP)")]
        S3[("MinIO S3 Vault")]
    end

    subgraph Pipeline ["Data Engineering"]
        DQ["Data Quality Validator"]
        ETL["ETL Transformer"]
    end

    UI --> API
    API --> SEC
    SEC --> SUB_SVC
    SEC --> VER_SVC
    SEC --> AY_SVC
    SEC --> DOC_SVC
    SEC --> REP_SVC

    SUB_SVC --> OLTP
    VER_SVC --> OLTP
    AY_SVC --> OLTP
    DOC_SVC --> S3
    DOC_SVC --> OLTP
    AUD_SVC --> OLTP
    REP_SVC --> OLAP

    OLTP -.-> DQ
    DQ -.-> ETL
    ETL -.-> OLAP
```

---

## 8. Frontend Architecture
* **Framework:** Next.js (Pages or App Router) with React 18+ and TypeScript.
* **Styling & Design System:** Tailored CSS / CSS Modules with responsive tokens, high contrast, WCAG 2.1 AA accessibility compliance, and dark/light modes.
* **Client State Management:**
  * Server State: React Query (`@tanstack/react-query`) for query caching, background refetching, and optimistic UI updates on verification queues.
  * Auth State: Lightweight React Context managing current user identity, role, and active academic year selector.
* **Component Partitioning:**
  * `components/layout/`: Responsive Sidebar, Global Navigation, Academic Year / Semester Dropdown Selector, Notification Bell.
  * `components/submissions/`: Dynamic Category Submission Form, File Drag-and-Drop Uploader, Evidence Previewer.
  * `components/verification/`: Side-by-side Review Screen (Document PDF Embed + Metadata Cards + Rejection Reason Modal).
  * `components/analytics/`: Recharts-powered KPI cards, Category Donut Charts, Odd vs. Even Semester Bar Charts, 5-Year Trends.
  * `components/reports/`: One-click Export Dialogs with live PDF/Excel generation status.

---

## 9. Backend Architecture
* **Framework:** FastAPI running on Uvicorn with Python 3.11+.
* **Architectural Pattern:** Modular Monolith structured by domain capabilities:
  ```
  backend/
  ├── app/
  │   ├── api/v1/             # HTTP route handlers (routers)
  │   │   ├── auth.py
  │   │   ├── submissions.py
  │   │   ├── verification.py
  │   │   ├── academic_years.py
  │   │   ├── documents.py
  │   │   ├── analytics.py
  │   │   ├── reports.py
  │   │   └── admin.py
  │   ├── core/               # App configuration, security, DB engine
  │   │   ├── config.py
  │   │   ├── database.py
  │   │   └── security.py
  │   ├── models/             # SQLAlchemy ORM entities (cddp_core & cddp_analytics)
  │   ├── schemas/            # Pydantic request/response validation schemas
  │   ├── services/           # Pure business logic and domain services
  │   │   ├── submission_service.py
  │   │   ├── verification_service.py
  │   │   ├── rollover_service.py
  │   │   └── storage_service.py
  │   └── etl/                # Data Engineering pipeline scripts
  │       ├── extractor.py
  │       ├── quality_engine.py
  │       ├── transformer.py
  │       └── loader.py
  ```
* **Dependency Injection:** FastAPI's `Depends` system provides database sessions (`AsyncSession`), current authenticated user contexts, and permission validators into route handlers.

---

## 10. Authentication Architecture
1. **Credentials Verification:** Users submit `identifier` (Roll No, Faculty ID, Email) and `password`. The system queries `cddp_core.users` and verifies against the stored bcrypt hash (cost factor 12).
2. **Token Issuance:** Upon successful verification, the API generates a cryptographically signed JWT Access Token (HS256 or RS256) containing:
   * `sub`: User UUID
   * `role`: `ROLE_STUDENT`, `ROLE_FACULTY`, `ROLE_HOD`, or `ROLE_ADMIN`
   * `dept_id`: Department UUID
   * `exp`: Timestamp (60 minutes validity)
3. **Session Refresh:** A secure, HTTP-only, SameSite=Strict cookie carries a cryptographically random Refresh Token (7 days validity) stored in `cddp_core.user_sessions`.
4. **Token Revocation:** User logout invalidates the refresh token session in the database immediately.

---

## 11. Authorization/RBAC Architecture
Authorization operates via a dual-layer enforcement mechanism:
1. **API Gateway Layer (Declarative Route Dependencies):**
   ```python
   @router.post("/verification/{id}/decision")
   async def decide_submission(
       id: UUID,
       decision_payload: VerificationDecisionSchema,
       current_user: User = Depends(require_role(UserRole.FACULTY, UserRole.HOD)),
       db: AsyncSession = Depends(get_db)
   ):
       return await VerificationService.apply_decision(db, id, decision_payload, current_user)
   ```
2. **Data Access Layer (PostgreSQL Row-Level Security & Repository Checks):**
   * Student queries automatically append `WHERE student_id = :current_user_id`.
   * Object downloads evaluate ownership or departmental affiliation before generating S3 presigned URLs.

---

## 12. PostgreSQL OLTP Architecture
The transactional schema (`cddp_core`) is normalized to Third Normal Form (3NF) to guarantee transactional integrity:

```mermaid
erDiagram
    USERS ||--o{ SUBMISSIONS : "creates"
    USERS ||--o{ VERIFICATION_LOGS : "verifies"
    ACADEMIC_YEARS ||--|{ SEMESTERS : "contains"
    ACADEMIC_YEARS ||--o{ SUBMISSIONS : "scopes"
    SEMESTERS ||--o{ SUBMISSIONS : "partitions"
    CATEGORIES ||--o{ SUBMISSIONS : "classifies"
    SUBMISSIONS ||--|{ DOCUMENTS : "evidences"
    SUBMISSIONS ||--o{ VERIFICATION_LOGS : "tracks"
    USERS ||--o{ AUDIT_LOGS : "triggers"

    USERS {
        uuid id PK
        string roll_or_emp_id UK
        string email UK
        string password_hash
        enum role
        uuid department_id
        boolean is_active
    }

    ACADEMIC_YEARS {
        uuid id PK
        string year_name UK
        date start_date
        date end_date
        enum status
    }

    SEMESTERS {
        uuid id PK
        uuid academic_year_id FK
        enum semester_type
        enum status
    }

    CATEGORIES {
        uuid id PK
        string code UK
        string name
        jsonb metadata_schema
        boolean is_active
    }

    SUBMISSIONS {
        uuid id PK
        uuid student_id FK
        uuid academic_year_id FK
        uuid semester_id FK
        uuid category_id FK
        string title
        jsonb metadata_values
        enum status
        uuid approved_by FK
        timestamp verified_at
        text rejection_reason
    }

    DOCUMENTS {
        uuid id PK
        uuid submission_id FK
        string original_filename
        string storage_key
        string mime_type
        int file_size_bytes
        string sha256_hash
    }

    VERIFICATION_LOGS {
        uuid id PK
        uuid submission_id FK
        uuid reviewer_id FK
        enum previous_status
        enum new_status
        text comments
        timestamp created_at
    }

    AUDIT_LOGS {
        bigserial id PK
        uuid actor_id FK
        string action_type
        string entity_name
        uuid entity_id
        jsonb old_values
        jsonb new_values
        string ip_address
        timestamp created_at
    }
```

---

## 13. Object Storage Architecture
* **Provider:** MinIO (local on-premise container) or AWS S3.
* **Bucket Configuration:** Single private bucket `cddp-proof-documents`. Public access is blocked at the bucket policy level.
* **Storage Key Taxonomy:**
  $$\text{documents}/\{academic\_year\}/\{semester\}/\{category\_code\}/\{submission\_uuid\}\_\{sha256\_prefix\}\_\{sanitized\_filename\}$$
* **Security & Encryption:** Server-Side Encryption (SSE-S3 or MinIO AES-256) enabled for all written objects.

---

## 14. Document Upload Architecture
1. **Client Selection:** Student selects a file (`.pdf`, `.png`, `.jpg` $\le 10$ MB) in the frontend uploader.
2. **Client-Side Validation:** React client validates file size and extension before transmission.
3. **Multipart Ingestion:** File payload is posted to `POST /api/v1/submissions/{id}/documents`.
4. **Server-Side Validation:**
   * Magic byte header inspection validates genuine MIME type (`application/pdf`, `image/png`, `image/jpeg`).
   * File stream is hashed with SHA-256 in memory chunks.
5. **Direct S3 Hand-Off:** Backend streams the validated file into MinIO/S3 using the storage key taxonomy.
6. **Metadata Record:** A row is inserted into `cddp_core.documents` with the storage key, hash, size, and timestamp within the same database transaction as the submission creation.

---

## 15. Secure Document Download Architecture
To eliminate Insecure Direct Object References (IDOR) and shield storage credentials:

```mermaid
sequenceDiagram
    autonumber
    actor User as Authenticated User (Student/Faculty/HOD)
    participant Front as Web Client (Next.js)
    participant API as FastAPI Backend
    participant DB as PostgreSQL (cddp_core)
    participant S3 as MinIO / AWS S3

    User->>Front: Clicks "View Proof Document"
    Front->>API: GET /api/v1/documents/{doc_id}/download (Bearer JWT)
    API->>API: Authenticate JWT (user_id, role, dept_id)
    API->>DB: Query document, submission ownership & dept
    DB-->>API: Return doc record & submission entity

    alt Student Request
        API->>API: Verify submission.student_id == user.id
    else Faculty or HOD Request
        API->>API: Verify submission.dept_id == user.dept_id
    else Admin Request
        API->>API: Verify explicit break-glass reason provided
    end

    alt Authorization Failed
        API-->>Front: HTTP 403 Forbidden
    else Authorization Passed
        API->>S3: Generate Presigned GET URL (TTL = 900s / 15m)
        S3-->>API: Return Presigned URL
        API->>DB: Insert Audit Log (DOC_DOWNLOAD, user_id, doc_id)
        API-->>Front: HTTP 200 OK {"download_url": "https://..."}
        Front->>S3: GET /documents/... (Direct via Presigned URL)
        S3-->>Front: Stream Binary File (PDF / Image)
    end
```

---

## 16. Academic-Year Architecture

The Academic-Year subsystem guarantees strict lifecycle segregation:

```
Active Academic Year (e.g., 2026-2027)
├── Odd Semester  [Active / Closed]
│    └── Categories (1..14) -> [Student Submissions / Active Verification]
└── Even Semester [Active / Closed]
     └── Categories (1..14) -> [Student Submissions / Active Verification]

Action: HOD clicks "Create Next Academic Year" (2027-2028)
================================================================================
Result:
1. 2026-2027 status transitions to ARCHIVED (Read-Only).
2. 2027-2028 is instantiated with status ACTIVE.
3. Odd Semester and Even Semester entities created under 2027-2028.
4. Active Category configurations replicated into 2027-2028.
5. ZERO student records, proofs, or approvals copied.
6. Submissions under 2027-2028 start at exactly 0.
```

```mermaid
stateDiagram-v2
    [*] --> PREPARATION: Admin configures Year
    PREPARATION --> ACTIVE: HOD Activates Academic Year
    state ACTIVE {
        [*] --> ODD_ACTIVE
        ODD_ACTIVE --> ODD_CLOSED: HOD closes Odd Sem
        ODD_CLOSED --> EVEN_ACTIVE: HOD activates Even Sem
        EVEN_ACTIVE --> EVEN_CLOSED: HOD closes Even Sem
    }
    ACTIVE --> ARCHIVED: HOD clicks "Create Next Academic Year"
    ARCHIVED --> [*]: Permanent Read-Only Historical State
```

---

## 17. Student Verification Workflow Architecture

The verification lifecycle is governed by an explicit Finite State Machine (FSM):

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Student creates draft
    DRAFT --> PENDING_REVIEW: Student uploads proof & submits
    DRAFT --> [*]: Student deletes draft

    state PENDING_REVIEW {
        description: Visible in Faculty Verification Queue
    }

    PENDING_REVIEW --> APPROVED: Faculty/HOD Clicks Approve
    PENDING_REVIEW --> REJECTED: Faculty/HOD Clicks Reject (Mandatory Reason >= 10 chars)

    state APPROVED {
        description: Record locked & immutable. Feeds ETL pipeline.
    }

    state REJECTED {
        description: Unlocked for Student editing. Rejection reason displayed.
    }

    REJECTED --> PENDING_REVIEW: Student fixes data/proof & resubmits
    APPROVED --> REJECTED: HOD Administrative Override (Requires Audit Justification)
    APPROVED --> [*]
```

---

## 18. Audit Logging Architecture
* **Table:** `cddp_core.audit_logs`.
* **Database Triggers:** A PostgreSQL `BEFORE UPDATE OR DELETE` trigger executes `prevent_audit_tampering()`, raising an exception if any operation attempts to alter or purge existing log entries.
* **Payload Structure:**
  * `id`: Monotonically increasing BigSerial sequence.
  * `actor_id`: UUID of the authenticated actor.
  * `action_type`: `LOGIN`, `SUBMIT`, `APPROVE`, `REJECT`, `OVERRIDE`, `YEAR_ROLLOVER`, `DOWNLOAD_PRESIGNED`, `ETL_RUN`.
  * `entity_name`: Target table (`submissions`, `documents`, `academic_years`).
  * `entity_id`: UUID of the target entity.
  * `old_values`: JSONB snapshot of modified fields prior to transaction.
  * `new_values`: JSONB snapshot of modified fields post transaction.
  * `ip_address`: Client IP address from request headers.
  * `created_at`: Immutable UTC timestamp.

---

## 19. ETL Architecture
The ETL subsystem operates as an idempotent batch process using Python, SQLAlchemy, and Pandas:

```mermaid
flowchart TD
    subgraph E ["1. Extract Phase"]
        SRC[("cddp_core.submissions")] -->|Query status = 'APPROVED'| EXTRACTOR["Extractor Service"]
        EXTRACTOR --> DF_RAW["Raw DataFrame (Pandas)"]
    end

    subgraph T ["2. Transform & Quality Phase"]
        DF_RAW --> DQ_ENGINE{"Data Quality Engine"}
        DQ_ENGINE -->|Fails Rules| QUARANTINE[("cddp_analytics.data_quality_issues")]
        DQ_ENGINE -->|Passes Rules| CLEANSER["Cleanser & Normalizer"]
        CLEANSER --> DIM_BUILDER["Dimensional Transformer
        (Map Keys, Generate Surrogate IDs,
        Compute Impact Scores)"]
        DIM_BUILDER --> DF_FACTS["Transformed Facts & Dimensions"]
    end

    subgraph L ["3. Load Phase (Idempotent UPSERT)"]
        DF_FACTS --> LOADER["Loader Service (SQLAlchemy / Copy)"]
        LOADER --> WAREHOUSE[("cddp_analytics Schema
        - fact_submissions
        - fact_placements
        - fact_research_publications
        - dim_* conformed tables")]
        LOADER --> RUN_LOG[("cddp_analytics.etl_pipeline_runs")]
    end
```

* **Idempotency Guarantee:** Loads execute using `ON CONFLICT (submission_id) DO UPDATE` (Upsert), ensuring re-running the same batch updates records cleanly without generating duplicate fact rows.
* **Zero Transactional Mutation:** The ETL process only executes `SELECT` statements against `cddp_core`, guaranteeing that operational data is never altered by analytics pipelines.

---

## 20. Data-Quality Architecture
Before raw records enter the dimensional tables, the Data Quality Engine applies validation rules across four dimensions:

1. **Completeness:** Mandatory category fields (e.g., publication `doi` or `isbn`, placement `company_name` and `ctc_lpa`) must not be null or blank.
2. **Range & Sanity:**
   * $0.00 \le \text{GPA} \le 10.00$
   * $\text{CTC (LPA)} \ge 0.5$
   * $\text{Event End Date} \ge \text{Event Start Date}$
3. **Referential Validity:** Academic year and semester IDs must correspond to verified dimension entries.
4. **Quarantine Isolation:** Offending rows are skipped and logged to `cddp_analytics.data_quality_issues` with columns: `submission_id`, `rule_code`, `failure_message`, `raw_payload`, and `detected_at`.

---

## 21. Analytics Database Architecture
The analytics schema (`cddp_analytics`) is housed within PostgreSQL as a separate logical schema (or dedicated reporting database). This separation provides:
* **Connection Isolation:** Analytic queries use a read-only database role (`cddp_analytics_reader`).
* **Optimized Storage:** Tables utilize column-friendly data types, B-Tree indexes on foreign dimensions, and pre-computed materialized views for sub-second dashboard rendering.

---

## 22. Dimensional/Star-Schema Architecture

The reporting warehouse utilizes a Kimball Star-Schema design:

```mermaid
erDiagram
    FACT_SUBMISSIONS }o--|| DIM_STUDENT : "references"
    FACT_SUBMISSIONS }o--|| DIM_FACULTY : "verified_by"
    FACT_SUBMISSIONS }o--|| DIM_ACADEMIC_YEAR : "occurs_in"
    FACT_SUBMISSIONS }o--|| DIM_SEMESTER : "during"
    FACT_SUBMISSIONS }o--|| DIM_CATEGORY : "categorized_as"
    FACT_SUBMISSIONS }o--|| DIM_DATE : "verified_on"

    FACT_PLACEMENTS }o--|| DIM_STUDENT : "offered_to"
    FACT_PLACEMENTS }o--|| DIM_ACADEMIC_YEAR : "hired_in"

    FACT_RESEARCH }o--|| DIM_FACULTY : "authored_by"
    FACT_RESEARCH }o--|| DIM_ACADEMIC_YEAR : "published_in"

    DIM_STUDENT {
        int student_key PK
        uuid student_id UK
        string roll_number
        string batch_year
        string degree_program
    }

    DIM_FACULTY {
        int faculty_key PK
        uuid faculty_id UK
        string employee_id
        string designation
    }

    DIM_ACADEMIC_YEAR {
        int year_key PK
        uuid academic_year_id UK
        string year_label
        int start_calendar_year
        int end_calendar_year
    }

    DIM_SEMESTER {
        int semester_key PK
        string semester_code
        string semester_name
    }

    DIM_CATEGORY {
        int category_key PK
        string category_code
        string category_name
        string domain
    }

    DIM_DATE {
        int date_key PK
        date calendar_date
        int calendar_year
        int calendar_month
        string quarter
    }

    FACT_SUBMISSIONS {
        bigint fact_id PK
        uuid submission_id UK
        int student_key FK
        int faculty_key FK
        int year_key FK
        int semester_key FK
        int category_key FK
        int date_key FK
        int submission_count
        numeric review_duration_days
    }

    FACT_PLACEMENTS {
        bigint fact_id PK
        uuid submission_id UK
        int student_key FK
        int year_key FK
        numeric ctc_lpa
        numeric stipend_monthly
        string company_tier
    }

    FACT_RESEARCH {
        bigint fact_id PK
        uuid submission_id UK
        int faculty_key FK
        int year_key FK
        string indexing_tier
        numeric impact_factor
    }
```

---

## 23. Dashboard Architecture
* **Frontend Visualization Engine:** Built using Recharts / Chart.js embedded in React client components.
* **Query Routing:** The `/api/v1/analytics/*` endpoints execute aggregated SQL queries directly against `cddp_analytics` fact and dimension tables, avoiding table scans on live OLTP tables.
* **Caching Strategy:** Aggregate queries cache their JSON outputs in memory for 5 minutes (invalidated immediately when an ETL synchronization completes).

---

## 24. Accreditation Report Architecture
The platform features dedicated report generators for statutory accreditations:

1. **NAAC Dossier Generator:** Formats records to match NAAC Criteria 3.1–3.4 (Research, Innovations, Extension) and 5.1–5.3 (Student Support and Progression).
2. **NBA Self-Assessment Report (SAR) Generator:** Formats records to match NBA Criteria 4 (Students' Performance) and 5 (Faculty Contributions).
3. **Export Builders:**
   * **Excel (`.xlsx`):** Generated using `openpyxl`, with frozen headers, formatted currency/date cells, and formula injection sanitization.
   * **CSV (`.csv`):** Streamed using Python's `csv` writer with UTF-8 BOM encoding.
   * **PDF (`.pdf`):** Rendered using ReportLab / Weasyprint with official college header, pagination, and HOD signature block.

---

## 25. Notification Architecture
* **In-App Notification Center:** A database-backed notification ledger (`cddp_core.notifications`) queried via standard polling (every 30 seconds) on the client navigation bar.
* **Event Triggers:**
  * Submission Approved $\rightarrow$ Notify Student.
  * Submission Rejected $\rightarrow$ Notify Student (includes rejection reason preview).
  * New Submission Created $\rightarrow$ Notify assigned Faculty / HOD queue.
  * ETL Run Completed / Failed $\rightarrow$ Notify Admin and HOD.

---

## 26. Backup and Recovery Architecture
* **Database Backup:** Automated cron container triggers daily `pg_dump` at 02:00 AM UTC, compressing dumps and storing them in an isolated encrypted backup volume.
* **Storage Backup:** MinIO client (`mc mirror`) executes incremental mirrors of `cddp-proof-documents` to an offsite or secondary volume.
* **Disaster Recovery Target:**
  * **RPO (Recovery Point Objective):** $\le 24$ hours.
  * **RTO (Recovery Time Objective):** $\le 2$ hours.

---

## 27. Security Architecture
* **Transport Security:** Strict TLS 1.3 encryption on all public endpoints terminating at NGINX.
* **Password Hashing:** Passwords hashed with bcrypt (work factor 12) before persistence.
* **Secret Management:** Secrets (`DATABASE_URL`, `JWT_SECRET_KEY`, `MINIO_ROOT_PASSWORD`) loaded exclusively via environment variables into memory at container launch.
* **CORS & CSRF:** Strict CORS domain whitelisting. State-mutating requests require Bearer tokens, neutralizing CSRF.

---

## 28. Network/Security Boundaries

```
+---------------------------------------------------------------------------------+
| PUBLIC INTERNET / CAMPUS LAN                                                    |
|                                                                                 |
|   Client Browsers (Students, Faculty, HOD, Admin)                               |
+---------------------------------------------------------------------------------+
                                       |
                                       | HTTPS (Port 443)
                                       v
+---------------------------------------------------------------------------------+
| DMZ / INGRESS BOUNDARY (Docker Network: cddp_public)                            |
|                                                                                 |
|   [NGINX Reverse Proxy]                                                         |
|    - TLS Termination                                                            |
|    - Rate Limiting                                                              |
|    - Header Hardening (HSTS, CSP, X-Frame-Options)                              |
+---------------------------------------------------------------------------------+
          |                                                    |
          | HTTP (:3000)                                       | HTTP (:8000)
          v                                                    v
+---------------------------------------------------------------------------------+
| INTERNAL APPLICATION TIER (Docker Network: cddp_internal)                       |
|                                                                                 |
|   [Next.js Frontend]                [FastAPI Backend Engine]                    |
|                                            |                                    |
|                                            +---------------+                    |
+------------------------------------------------------------|--------------------+
                                                             |
                                      +----------------------+--------------------+
                                      | (:5432)                                   | (:9000)
                                      v                                           v
+---------------------------------------------------------------------------------+
| ISOLATED PERSISTENCE TIER (Docker Network: cddp_internal - NO PUBLIC PORTS)     |
|                                                                                 |
|   [PostgreSQL Database]                         [MinIO Object Storage]          |
|    - Schema: cddp_core                           - Private Bucket:              |
|    - Schema: cddp_analytics                        cddp-proof-documents         |
+---------------------------------------------------------------------------------+
```

---

## 29. API Communication
* **Protocol:** REST over HTTPS with JSON payloads.
* **API Versioning:** Explicit URI path prefix `/api/v1/`.
* **Standard Status Codes:**
  * `200 OK`: Successful read/update.
  * `201 Created`: Successful creation.
  * `400 Bad Request`: Payload validation error.
  * `401 Unauthorized`: Missing or expired JWT.
  * `403 Forbidden`: Authenticated user lacks permission.
  * `404 Not Found`: Resource does not exist.
  * `422 Unprocessable Entity`: Schema/data validation failure.
  * `423 Locked`: Resource belongs to an archived academic year.
  * `500 Internal Server Error`: Unhandled server exception.

---

## 30. Data Flow Specifications

The platform defines 12 core data flows across the system lifecycle:

### Flow 1: Student Login
* **Source:** Student Browser.
* **Processing:** Post credentials $\rightarrow$ FastAPI verifies identifier and bcrypt hash $\rightarrow$ Generates JWT.
* **Destination:** Web Client storage (JWT in Memory, Refresh Token in HTTP-only cookie).
* **Authorization:** Public route.
* **Validation:** Identifier and password non-empty strings.
* **Audit:** Log `LOGIN` event with IP address and user agent.

### Flow 2: Student Document Upload
* **Source:** Student Browser.
* **Processing:** Client uploads multipart form $\rightarrow$ Backend checks magic bytes $\rightarrow$ Computes SHA-256 $\rightarrow$ Streams binary to MinIO S3 $\rightarrow$ Inserts document row in `cddp_core.documents`.
* **Destination:** MinIO S3 Bucket and PostgreSQL `cddp_core.documents`.
* **Authorization:** `ROLE_STUDENT` matching submission owner.
* **Validation:** Extension $\in$ `{.pdf, .jpg, .png}`, Size $\le 10$ MB, Magic byte match.
* **Audit:** Log `DOC_UPLOAD` event with document ID and hash.

### Flow 3: Faculty Review Queue
* **Source:** Faculty Browser.
* **Processing:** Faculty opens queue $\rightarrow$ Backend queries pending submissions in faculty's department $\rightarrow$ Returns paginated list with preview URLs.
* **Destination:** Faculty Review Screen.
* **Authorization:** `ROLE_FACULTY` or `ROLE_HOD`.
* **Validation:** Query parameters (academic year, semester, category).
* **Audit:** None (standard read).

### Flow 4: Rejection and Resubmission
* **Source:** Faculty Browser $\rightarrow$ Student Browser.
* **Processing:**
  1. Faculty inputs rejection reason ($\ge 10$ chars) $\rightarrow$ Submission status updates to `REJECTED` $\rightarrow$ Student notified.
  2. Student updates fields or proof $\rightarrow$ Clicks "Resubmit" $\rightarrow$ Status reverts to `PENDING_REVIEW`.
* **Destination:** PostgreSQL `cddp_core.submissions` and `cddp_core.verification_logs`.
* **Authorization:** Faculty verifies; Student resubmits own record.
* **Validation:** Rejection reason non-empty; Submission state transition check.
* **Audit:** Log `SUBMISSION_REJECT` and `SUBMISSION_RESUBMIT`.

### Flow 5: Submission Approval
* **Source:** Faculty or HOD Browser.
* **Processing:** User clicks Approve $\rightarrow$ Lock submission $\rightarrow$ Set status `APPROVED` $\rightarrow$ Set `approved_by` and `verified_at` $\rightarrow$ Notify student.
* **Destination:** PostgreSQL `cddp_core.submissions`.
* **Authorization:** `ROLE_FACULTY` or `ROLE_HOD` (Reviewer $\ne$ Submitter).
* **Validation:** Record must currently be in `PENDING_REVIEW`.
* **Audit:** Log `SUBMISSION_APPROVE` with reviewer ID.

### Flow 6: Secure Document Download
* **Source:** Client Browser.
* **Processing:** Request download $\rightarrow$ Backend checks authorization $\rightarrow$ Generates S3 presigned URL (15-min TTL) $\rightarrow$ Returns URL $\rightarrow$ Client fetches binary.
* **Destination:** Client Browser.
* **Authorization:** Student owns document, OR Faculty/HOD in same department, OR Admin with break-glass reason.
* **Validation:** Document UUID must exist.
* **Audit:** Log `DOC_DOWNLOAD` with user ID and IP address.

### Flow 7: Create Next Academic Year (Rollover)
* **Source:** HOD Browser.
* **Processing:**
  1. Fetch current active academic year $N$.
  2. Set year $N$ to `ARCHIVED`.
  3. Instantiate year $N+1$ with status `ACTIVE`.
  4. Create Odd and Even Semesters under $N+1$.
  5. Replicate category schemas to $N+1$.
  6. **Zero submissions or proofs copied.**
* **Destination:** PostgreSQL `cddp_core.academic_years`, `semesters`.
* **Authorization:** `ROLE_HOD` strictly.
* **Validation:** Year name format `YYYY-YYYY`; Target year must not already exist.
* **Audit:** Log `YEAR_ROLLOVER` with old and new year IDs.

### Flow 8: ETL Execution
* **Source:** Scheduled Cron or Admin Trigger.
* **Processing:** Extract approved records from `cddp_core` $\rightarrow$ Run Data Quality checks $\rightarrow$ Transform to dimensions $\rightarrow$ Upsert into `cddp_analytics`.
* **Destination:** PostgreSQL `cddp_analytics` schema.
* **Authorization:** Background worker or `ROLE_ADMIN`.
* **Validation:** Mandatory dimensional foreign keys and non-null rules.
* **Audit:** Log `ETL_RUN` with row counts and execution duration.

### Flow 9: Data-Quality Validation
* **Source:** ETL Extraction stream.
* **Processing:** Validator inspects records against rules $\rightarrow$ Passing rows proceed to transformer $\rightarrow$ Failing rows insert into quarantine.
* **Destination:** `cddp_analytics.data_quality_issues`.
* **Authorization:** Internal ETL engine.
* **Validation:** Completeness, data type constraints, range limits.
* **Audit:** Quarantined rows recorded with rule violation codes.

### Flow 10: Analytics Dashboard Request
* **Source:** HOD or Faculty Browser.
* **Processing:** Client requests KPIs $\rightarrow$ Backend queries `cddp_analytics` star-schema $\rightarrow$ Formats JSON aggregations.
* **Destination:** Client Recharts dashboard.
* **Authorization:** `ROLE_HOD`, `ROLE_FACULTY`, or `ROLE_ADMIN`.
* **Validation:** Year and semester filters valid.
* **Audit:** None (standard analytical read).

### Flow 11: Accreditation Report Generation
* **Source:** HOD Browser.
* **Processing:** HOD selects framework (NAAC/NBA) $\rightarrow$ Backend queries warehouse $\rightarrow$ Generates formatted Excel/PDF $\rightarrow$ Streams file to client.
* **Destination:** HOD Browser download.
* **Authorization:** `ROLE_HOD` exclusively.
* **Validation:** Accreditation window parameters.
* **Audit:** Log `REPORT_GENERATE` with framework type.

### Flow 12: Historical-Year Access
* **Source:** Any Authenticated User.
* **Processing:** User selects past year in dropdown $\rightarrow$ Backend queries archived year data $\rightarrow$ All mutate actions disabled (`HTTP 423 Locked`).
* **Destination:** Read-only UI Views.
* **Authorization:** All roles within their normal data visibility scope.
* **Validation:** Academic year exists and is marked `ARCHIVED`.
* **Audit:** None (standard read).

---

## 31. Deployment Architecture
* **Target Host:** Dedicated Linux VM (Ubuntu 22.04 LTS) or Developer Workstation.
* **Resource Profile:** 4 vCPUs, 8 GB RAM, 100 GB SSD storage.
* **Domain & DNS:** Internal campus subdomain (e.g., `https://cddp.dept.college.edu`).

---

## 32. Docker Compose Architecture

The platform's orchestration is defined in `docker-compose.yml`:

```yaml
version: '3.8'

services:
  cddp-proxy:
    image: nginx:alpine
    container_name: cddp_proxy
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - cddp-frontend
      - cddp-backend
    networks:
      - cddp_public
      - cddp_internal

  cddp-frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: cddp_frontend
    environment:
      - NEXT_PUBLIC_API_URL=https://cddp.dept.college.edu/api/v1
    networks:
      - cddp_internal

  cddp-backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: cddp_backend
    environment:
      - DATABASE_URL=postgresql+asyncpg://cddp_app:secret@cddp-postgres:5432/cddp_db
      - S3_ENDPOINT_URL=http://cddp-minio:9000
      - S3_BUCKET_NAME=cddp-proof-documents
      - JWT_SECRET_KEY=production-secret-token-change-me
    depends_on:
      - cddp-postgres
      - cddp-minio
    networks:
      - cddp_internal

  cddp-postgres:
    image: postgres:15-alpine
    container_name: cddp_postgres
    environment:
      - POSTGRES_USER=cddp_app
      - POSTGRES_PASSWORD=secret
      - POSTGRES_DB=cddp_db
    volumes:
      - pg_data:/var/lib/postgresql/data
      - ./scripts/init_db.sql:/docker-entrypoint-initdb.d/init.sql:ro
    networks:
      - cddp_internal

  cddp-minio:
    image: minio/minio:RELEASE.2023-09-07T02-05-02Z
    container_name: cddp_minio
    command: server /data --console-address ":9001"
    environment:
      - MINIO_ROOT_USER=minio_admin
      - MINIO_ROOT_PASSWORD=minio_secret_password
    volumes:
      - minio_data:/data
    networks:
      - cddp_internal

  cddp-etl-worker:
    build:
      context: ./backend
      dockerfile: Dockerfile.etl
    container_name: cddp_etl_worker
    environment:
      - DATABASE_URL=postgresql://cddp_app:secret@cddp-postgres:5432/cddp_db
    depends_on:
      - cddp-postgres
    networks:
      - cddp_internal

networks:
  cddp_public:
  cddp_internal:

volumes:
  pg_data:
  minio_data:
```

---

## 33. Monitoring and Logging
* **Health Check Endpoint:** `GET /api/v1/health` verifies active connections to PostgreSQL and MinIO S3.
* **Structured Logging:** Python `structlog` emits JSON log lines with `timestamp`, `level`, `correlation_id`, `actor_id`, and `duration_ms`.
* **Correlation IDs:** The FastAPI middleware assigns an `X-Correlation-ID` to every HTTP request, passing it into log records for distributed tracing across services.

---

## 34. Failure Scenarios

| Failure Event | Impact | Detection | Automated Recovery / Mitigation |
|---|---|---|---|
| **MinIO S3 Service Outage** | Document uploads and downloads fail; transactional metadata remains operational. | Health check reports S3 down; upload returns `503 Service Unavailable`. | Backend queues file metadata; users receive clean retry prompts; NGINX displays degraded banner. |
| **Database Connection Exhaustion** | API requests time out with `500 Internal Server Error`. | Connection pool metric reaches ceiling. | SQLAlchemy connection pool recycling (`pool_size=20, max_overflow=10, pool_recycle=300`) releases orphaned connections. |
| **ETL Transformation Failure** | Star-schema data warehouse fails to update; live submissions unaffected. | ETL run logs `FAILED` in `etl_pipeline_runs`; quarantine alerts logged. | Transaction rolls back; warehouse remains in previous consistent snapshot; alert sent to Admin. |
| **Corrupted Student Upload** | Unreadable certificate uploaded. | Faculty review inspection. | Faculty rejects record with explicit feedback; student uploads replacement proof. |

---

## 35. Scalability Strategy
* **Horizontal Scaling:** FastAPI backend is stateless; multiple Uvicorn worker replicas can run behind NGINX without shared session state.
* **Read/Write Segregation:** High-frequency dashboard requests hit pre-aggregated views in `cddp_analytics`, freeing `cddp_core` to process transactional writes.
* **Database Indexing:** Composite B-Tree indexes on `(academic_year_id, semester_id, status)` ensure sub-50ms query responses even at 200,000+ records.

---

## 36. Future Migration Strategy
When departmental volume expands or the platform transitions to a campus-wide multi-department system:
1. **Multi-Department Schema Evolution:** Add `tenant_id` (Department UUID) to all core tables with PostgreSQL Row-Level Security partition enforcement.
2. **Dedicated OLAP Warehouse Migration:** Migrate `cddp_analytics` from PostgreSQL into ClickHouse, DuckDB, or Snowflake without altering the frontend, simply swapping SQLAlchemy connection drivers in the reporting service.
3. **ETL Orchestration Upgrade:** Transition the Python/Pandas worker into Apache Airflow or Prefect DAGs with automated Slack/Teams incident webhooks.

---

## 37. Technology Decisions

| Component | Selected Technology | Primary Rationale |
|---|---|---|
| **Frontend** | Next.js (React) + TypeScript | Excellent developer ergonomics, built-in routing, strong typing, mature ecosystem for data visualization libraries (Recharts). |
| **Backend** | Python + FastAPI | High-performance asynchronous execution, automatic OpenAPI documentation, native integration with data science libraries (Pandas), robust Pydantic data modeling. |
| **OLTP Database** | PostgreSQL 15+ | Industry standard for relational ACID compliance, native JSONB support for dynamic category metadata, mature Row-Level Security (RLS). |
| **Object Storage** | MinIO (Local) / AWS S3 | Standard S3 API, eliminates binary bloat in PostgreSQL, built-in presigned URL generation, encryption at rest. |
| **Data Engineering** | Python + Pandas + SQL | Lean, lightweight, zero extra infrastructure required for MVP; capable of transforming 50,000 records in seconds without Spark/Airflow overhead. |
| **Deployment** | Docker Compose | Reproducible, vendor-neutral, single-command bootstrapping for development, portfolio demonstrations, and on-premise departmental servers. |

---

## 38. Architecture Trade-Offs

### 38.1 PostgreSQL vs. NoSQL (MongoDB)
* **Chosen:** PostgreSQL.
* **Trade-off:** Requires upfront schema definition and Alembic migrations.
* **Justification:** Academic records demand strict referential integrity, ACID transactional guarantees, foreign key cascades, and complex SQL joins for accreditation audits. PostgreSQL's JSONB column type provides schema flexibility for category-specific fields without sacrificing relational rigor.

### 38.2 Modular Monolith vs. Microservices
* **Chosen:** Modular Monolith (Single FastAPI Application).
* **Trade-off:** All services deploy together in a single container.
* **Justification:** A single department does not experience the organizational scale or team partitioning that justifies microservices. Microservices introduce distributed transactions, network latency, complex API gateways, and operational complexity that undermine MVP velocity.

### 38.3 S3/MinIO vs. PostgreSQL Database BLOBs (`BYTEA`)
* **Chosen:** S3/MinIO Object Storage.
* **Trade-off:** Requires maintaining an auxiliary storage container and presigned URL lifecycle.
* **Justification:** Storing binary files (PDFs, certificates) in PostgreSQL balloons database dump sizes, degrades memory cache efficiency, and slows down database backups. S3 storage scales independently and delivers high-throughput streaming.

### 38.4 Separate Analytics Schema vs. Running Analytics on Live OLTP Tables
* **Chosen:** Decoupled Reporting Schema (`cddp_analytics`).
* **Trade-off:** Requires an ETL batch pipeline to synchronize data.
* **Justification:** Multi-year trend analyses and accreditation aggregations involve heavy table scans and multi-table joins. Decoupling the reporting schema ensures analytical queries never lock transactional tables or degrade student submission performance.

### 38.5 Python/Pandas Script vs. Apache Airflow / dbt
* **Chosen:** Python + Pandas batch pipeline.
* **Trade-off:** Lacks a graphical DAG monitoring UI.
* **Justification:** Airflow requires dedicated webservers, schedulers, and worker databases that consume significant RAM (2+ GB) and complicate deployment. For a single department, a clean Python script is lightweight, completely transparent, and easy to run on a simple schedule.

### 38.6 Next.js vs. Vanilla React (Vite)
* **Chosen:** Next.js.
* **Trade-off:** Slightly steeper configuration learning curve.
* **Justification:** Next.js provides production-grade asset optimization, integrated API proxy routing, clean folder-based layout architecture, and straightforward static/hybrid builds.

---

## 39. MVP Boundaries

```
+---------------------------------------------------------------------------------+
| IN SCOPE (MVP Core Baseline)                                                    |
+---------------------------------------------------------------------------------+
|  * 4 Primary Roles: Student, Faculty, HOD, Admin                                |
|  * Single Academic Department operational boundary                              |
|  * Modular Monolith FastAPI backend                                             |
|  * PostgreSQL OLTP (cddp_core) + OLAP (cddp_analytics) schemas                  |
|  * MinIO S3 object storage for proof documents with presigned URLs              |
|  * Academic Year Rollover (Structure created; old records untouched)             |
|  * 14 Standard Department Categories with dynamic schemas                       |
|  * Multi-stage Verification FSM with mandatory rejection reason                 |
|  * Immutable Append-Only Audit Logging with database trigger protection         |
|  * Batch Python/Pandas ETL with Data Quality quarantine engine                  |
|  * Executive Analytics Dashboard (KPIs, Donut, Bar, 5-Year Trends)              |
|  * Statutory Accreditation Dossiers (NAAC Criteria 3/5, NBA Criteria 4/5)       |
|  * One-click PDF, Excel, and CSV tabular exports                                |
|  * Complete Docker Compose multi-container deployment                           |
+---------------------------------------------------------------------------------+

+---------------------------------------------------------------------------------+
| EXPLICITLY OUT OF SCOPE (Post-MVP Enhancements)                                 |
+---------------------------------------------------------------------------------+
|  * Multi-college / University-wide multi-tenancy                                |
|  * Microservices architecture / Kubernetes clusters                             |
|  * AI / LLM automated certificate parsing or OCR extraction                     |
|  * Blockchain-based credential notarization                                      |
|  * Apache Airflow / Apache Spark distributed pipelines                          |
|  * Native iOS / Android mobile applications                                     |
|  * Payment gateway processing for departmental fees                             |
+---------------------------------------------------------------------------------+
```

---
*End of System Architecture Document (SAD) - College Departmental Data Platform (CDDP)*
