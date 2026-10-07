# Database Design Document (DDD)
## College Departmental Data Platform (CDDP)

**Document Version:** 1.0.0  
**Status:** Implementation-Ready Database Specification  
**Database Engine:** PostgreSQL 15+  
**Target Environment:** Single Collegiate Academic Department (Modular Monolith)  
**Schemas:** `cddp_core` (OLTP) & `cddp_analytics` (OLAP Star Schema)  
**File Reference:** `04_Database_Design.md`  

---

## Table of Contents
1. [Database Objectives](#1-database-objectives)
2. [Database Architecture](#2-database-architecture)
3. [Schema Strategy](#3-schema-strategy)
4. [Naming Conventions](#4-naming-conventions)
5. [UUID & Primary Key Strategy](#5-uuid--primary-key-strategy)
6. [Foreign-Key Strategy](#6-foreign-key-strategy)
7. [Normalization Strategy](#7-normalization-strategy)
8. [Indexing Strategy](#8-indexing-strategy)
9. [Constraint Strategy](#9-constraint-strategy)
10. [Transaction & Concurrency Strategy](#10-transaction--concurrency-strategy)
11. [Soft-Delete & Archive Strategy](#11-soft-delete--archive-strategy)
12. [Audit Strategy & Append-Only Engine](#12-audit-strategy--append-only-engine)
13. [Row-Level Security (RLS) Strategy](#13-row-level-security-rls-strategy)
14. [Core OLTP Entity Model](#14-core-oltp-entity-model)
15. [Detailed OLTP Table Definitions](#15-detailed-oltp-table-definitions)
    * 15.1 `cddp_core.roles`
    * 15.2 `cddp_core.permissions`
    * 15.3 `cddp_core.role_permissions`
    * 15.4 `cddp_core.departments`
    * 15.5 `cddp_core.users`
    * 15.6 `cddp_core.user_sessions`
    * 15.7 `cddp_core.students`
    * 15.8 `cddp_core.faculty`
    * 15.9 `cddp_core.academic_years`
    * 15.10 `cddp_core.semesters`
    * 15.11 `cddp_core.categories`
    * 15.12 `cddp_core.category_configurations`
    * 15.13 `cddp_core.submissions`
    * 15.14 `cddp_core.documents`
    * 15.15 `cddp_core.submission_documents`
    * 15.16 `cddp_core.reviews`
    * 15.17 `cddp_core.notifications`
    * 15.18 `cddp_core.audit_logs`
    * 15.19 `cddp_core.system_settings`
16. [OLTP Relationships & Cardinalities](#16-oltp-relationships--cardinalities)
17. [Entity-Relationship (ER) Diagram (OLTP)](#17-entity-relationship-er-diagram-oltp)
18. [Unique Constraints Catalog](#18-unique-constraints-catalog)
19. [Check Constraints Catalog](#19-check-constraints-catalog)
20. [Foreign-Key Constraints Catalog](#20-foreign-key-constraints-catalog)
21. [Index Recommendations (OLTP)](#21-index-recommendations-oltp)
22. [Security-Sensitive Columns Catalog](#22-security-sensitive-columns-catalog)
23. [Object-Storage Metadata Design](#23-object-storage-metadata-design)
24. [Academic-Year Data Model](#24-academic-year-data-model)
25. [Semester Data Model](#25-semester-data-model)
26. [Category Data Model](#26-category-data-model)
27. [Submission State Model & Immutability](#27-submission-state-model--immutability)
28. [Review & Verification Model](#28-review--verification-model)
29. [Audit-Log Model & Tamper Prevention](#29-audit-log-model--tamper-prevention)
30. [Notification Model](#30-notification-model)
31. [ETL Metadata Model](#31-etl-metadata-model)
32. [Data-Quality Quarantine Model](#32-data-quality-quarantine-model)
33. [Analytics Star Schema Architecture](#33-analytics-star-schema-architecture)
34. [Detailed Dimension Tables (`cddp_analytics`)](#34-detailed-dimension-tables-cddp_analytics)
    * 34.1 `dim_student`
    * 34.2 `dim_faculty`
    * 34.3 `dim_department`
    * 34.4 `dim_academic_year`
    * 34.5 `dim_semester`
    * 34.6 `dim_category`
    * 34.7 `dim_date`
35. [Detailed Fact Tables (`cddp_analytics`)](#35-detailed-fact-tables-cddp_analytics)
    * 35.1 `fact_submissions`
    * 35.2 `fact_research`
    * 35.3 `fact_placements`
    * 35.4 `fact_student_achievements`
36. [Slowly Changing Dimension (SCD) Strategy](#36-slowly-changing-dimension-scd-strategy)
37. [ETL Source-to-Target Mappings](#37-etl-source-to-target-mappings)
38. [Reporting Model & Aggregations](#38-reporting-model--aggregations)
39. [Accreditation Reporting Model (NAAC / NBA / NIRF)](#39-accreditation-reporting-model-naac--nba--nirf)
40. [Database Backup & Recovery Strategy](#40-database-backup--recovery-strategy)
41. [Migration Strategy & Alembic Pipeline](#41-migration-strategy--alembic-pipeline)
    * 41.1 [Table Dependency & DDL Execution Order](#411-table-dependency--ddl-execution-order)
    * 41.2 [Migration File Numbering & Pipeline Structure](#412-migration-file-numbering--pipeline-structure)
    * 41.3 [Migration Discipline](#413-migration-discipline)
42. [Seed-Data Strategy](#42-seed-data-strategy)
43. [Performance Considerations & Connection Pooling](#43-performance-considerations--connection-pooling)
44. [Database Security Considerations](#44-database-security-considerations)
45. [Database Acceptance Criteria](#45-database-acceptance-criteria)

---

## 1. Database Objectives

The College Departmental Data Platform (CDDP) database is engineered to satisfy the following mission-critical operational, analytical, and governance objectives:

1. **Transactional Integrity (ACID):** Deliver rigorous referential and transactional consistency for all student submissions, evidence attachments, and faculty review workflows under PostgreSQL 15+.
2. **Strict Dual-Schema Separation:** Separate online transactional processing (`cddp_core`) from dimensional analytical warehousing (`cddp_analytics`) inside a shared PostgreSQL instance for the MVP, eliminating contention between concurrent user updates and heavy accreditation aggregations.
3. **Identity & Domain Decoupling:** Separate authentication credentials (`users`, `user_sessions`) from academic domain profile data (`students`, `faculty`), preventing credential leakage, redundant identity columns, and role confusion.
4. **Academic Lifecycle Isolation:** Enforce at the PostgreSQL engine level that an academic department can have **at most one `ACTIVE` academic year** at any moment in time, and ensure that historic archived years remain cryptographically immutable and read-only.
5. **Clean Rollover Mechanics:** Enable annual rollovers that instantiate upcoming academic years, twin semesters (Odd/Even), and active category configurations without duplicating student transactional submissions or historical records.
6. **Object Storage Decoupling:** Store only structured, cryptographically verified metadata (SHA-256 hashes, deterministic storage keys, MIME types, file sizes, upload states) inside PostgreSQL while keeping raw binary payloads in MinIO/AWS S3.
7. **Tamper-Proof Audit Logging:** Provide an append-only audit trail (`cddp_core.audit_logs`) where PostgreSQL engine triggers physically block all `UPDATE`, `DELETE`, and `TRUNCATE` statements, guaranteeing non-repudiation.
8. **Defense-in-Depth via Row-Level Security (RLS):** Reinforce application-layer authorization with native PostgreSQL Row-Level Security policies to physically isolate student records and compartmentalize faculty verification queues.
9. **High-Fidelity Star Schema & Data Quality:** Supply a Kimball-compliant star schema (`cddp_analytics`) loaded via idempotent batch ETL, routing anomalies to a data-quality quarantine table without halting pipeline operations.
10. **Statutory Accreditation Alignment:** Structurally index and dimensionally model all approved departmental metrics to enable real-time compliance reporting for NAAC Criteria 3, 5, and 6, NBA Criterion 4 and 5, and NIRF departmental parameters.

---

## 2. Database Architecture

The CDDP database architecture is organized around a dual-engine paradigm residing within a single PostgreSQL 15+ cluster:

```
+----------------------------------------------------------------------------------------------------+
|                                  PostgreSQL 15+ DBMS Instance                                      |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|  +-------------------------------------------------+  +-----------------------------------------+  |
|  |             SCHEMA: cddp_core (OLTP)            |  |       SCHEMA: cddp_analytics (OLAP)     |  |
|  +-------------------------------------------------+  +-----------------------------------------+  |
|  | - Normalized 3NF Relational Model               |  | - Kimball-Style Star Schema             |  |
|  | - ACID Transactions, Immediate Consistency     |  | - Conformed Dimensions (SCD Type 1 & 2) |  |
|  | - Native Row-Level Security (RLS)               |  | - High-Volume Denormalized Fact Tables  |  |
|  | - Append-Only Audit Logging Triggers            |  | - Idempotent Batch ETL Destination      |  |
|  | - Master Data & Verification Workflows          |  | - Data Quality Quarantine Ledger        |  |
|  | - Foreign-Key Constraints & Check Logic         |  | - Pre-computed Materialized Reporting   |  |
|  +-------------------------------------------------+  +-----------------------------------------+  |
|                           |                                                ^                       |
|                           | (Periodic Batch ETL: Extract & Validate)      | (Idempotent Load)     |
|                           +-----------------------+------------------------+                       |
|                                                   |                                                |
|                                     [ Python/FastAPI ETL Engine ]                                  |
|                                     - Extract Approved Records                                     |
|                                     - Validate Rules & Quarantine                                  |
|                                     - Transform into Surrogate Keys                                |
|                                     - UPSERT into Fact & Dimensions                                |
+----------------------------------------------------------------------------------------------------+
```

### 2.1 Connection and Role Topology
* **`cddp_app_user`:** Dedicated application connection pool role for the FastAPI backend. Granted full DML (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) on `cddp_core` tables (except `audit_logs` where `UPDATE` and `DELETE` are revoked), and read-only access on `cddp_analytics`.
* **`cddp_etl_worker`:** ETL batch process role. Granted read-only (`SELECT`) on `cddp_core`, and read-write (`SELECT`, `INSERT`, `UPDATE`) on `cddp_analytics`.
* **`cddp_analytics_reader`:** Dedicated read-only role for reporting engines, dashboards, and accreditation export queries. Prohibited from mutating any table.
* **`cddp_migrator`:** DDL administration role utilized strictly during Alembic migration runs. Holds schema modification rights.

---

## 3. Schema Strategy

The database enforces two physical schemas within the primary database:

| Schema Name | Target Pattern | Optimization Focus | Transaction Volume | Read/Write Characteristic |
|---|---|---|---|---|
| `cddp_core` | OLTP (3NF Normalized) | Write latency, transaction isolation, referential integrity, record locking, RLS | High-frequency, small row transactions | Frequent `INSERT`, controlled `UPDATE` on non-terminal states, zero `DELETE` on verified data |
| `cddp_analytics` | OLAP (Star Schema) | Query throughput, large scans, multi-dimensional slicing, aggregate rollups | Batch-driven periodic bulk loads | Bulk `INSERT` and `UPSERT` via ETL worker; read-intensive dashboard and export queries |

Cross-schema operations are strictly constrained:
* No foreign-key constraints cross the boundary from `cddp_analytics` to `cddp_core`. All fact tables in `cddp_analytics` reference surrogate integer keys of local conformed dimension tables in `cddp_analytics`.
* Transactional backend services write exclusively to `cddp_core`. Analytics APIs read strictly from `cddp_analytics`.

---

## 4. Naming Conventions

To guarantee consistency, readability, and compatibility across PostgreSQL, SQLAlchemy ORM, and database migration tooling, the following naming conventions are enforced:

| Object Type | Convention | Format | Example |
|---|---|---|---|
| **Schemas** | Snake case, lowercase | `cddp_<domain>` | `cddp_core`, `cddp_analytics` |
| **Tables (OLTP)** | Snake case, plural, lowercase | `<noun_plural>` | `submissions`, `documents`, `audit_logs` |
| **Dimension Tables (OLAP)** | Snake case, singular, prefix `dim_` | `dim_<dimension>` | `dim_student`, `dim_academic_year`, `dim_date` |
| **Fact Tables (OLAP)** | Snake case, plural, prefix `fact_` | `fact_<business_event>` | `fact_submissions`, `fact_placements` |
| **Primary Keys (OLTP)** | Snake case, uniform `id` | `id` (UUIDv4) | `submissions.id`, `users.id` |
| **Primary Keys (OLAP Dims)**| Snake case, surrogate integer | `<dimension>_key` | `student_key`, `category_key`, `date_key` |
| **Primary Keys (OLAP Facts)**| Snake case, surrogate bigint | `fact_id` | `fact_submissions.fact_id` |
| **Foreign Keys (OLTP)** | Singular target table + `_id` | `<target_table_singular>_id` | `student_id`, `category_id`, `academic_year_id` |
| **Foreign Keys (OLAP)** | Target dimension + `_key` | `<dimension>_key` | `student_key`, `year_key`, `category_key` |
| **Columns** | Snake case, lowercase, descriptive | `<noun_or_verb>` | `rejection_reason`, `is_active`, `created_at` |
| **Booleans** | Prefix `is_`, `has_`, `can_` | `is_<adjective>` | `is_active`, `is_verified`, `has_proof` |
| **Timestamps** | UTC timestamp with timezone, suffix `_at`| `<verb>_at` | `created_at`, `verified_at`, `submitted_at` |
| **Dates** | Date type, suffix `_date` | `<event>_date` | `start_date`, `end_date`, `publication_date` |
| **Primary Key Constraints** | Prefix `pk_` + table name | `pk_<table_name>` | `pk_submissions`, `pk_dim_student` |
| **Foreign Key Constraints** | Prefix `fk_` + source + `_` + target | `fk_<source>_<target>` | `fk_submissions_academic_years` |
| **Unique Constraints** | Prefix `uq_` + table + `_` + columns | `uq_<table>_<columns>` | `uq_academic_years_dept_status_active` |
| **Check Constraints** | Prefix `ck_` + table + `_` + rule | `ck_<table>_<condition>` | `ck_reviews_rejection_reason_min_length` |
| **Indexes (B-tree)** | Prefix `ix_` + table + `_` + columns | `ix_<table>_<columns>` | `ix_submissions_student_category` |
| **Unique Indexes** | Prefix `ux_` + table + `_` + columns | `ux_<table>_<columns>` | `ux_students_roll_number` |
| **Enums** | Snake case, suffix `_enum` | `<concept>_enum` | `submission_status_enum`, `academic_year_status_enum` |

---

## 5. UUID & Primary Key Strategy

### 5.1 OLTP Primary Keys (`cddp_core`)
* **Type:** `UUID` (Universally Unique Identifier Version 4), generated natively via `gen_random_uuid()` (PostgreSQL built-in `pgcrypto` / standard v13+ core).
* **Rationale:**
  1. Prevents sequential enumeration attacks and Insecure Direct Object References (IDOR) across web clients, download endpoints, and public-facing APIs.
  2. Eliminates cross-department key collisions when centralizing multi-campus data in future phases.
  3. Decouples client-side ID assignment from database sequence locks, allowing offline document staging and draft preparation.
* **Exceptions:** `cddp_core.audit_logs` uses a monotonically increasing `BIGSERIAL` (64-bit integer) primary key alongside a UUID event token to provide physical sequence ordering and time-indexed append performance.

### 5.2 OLAP Primary Keys (`cddp_analytics`)
* **Dimension Tables:** Integer surrogate keys (`INT GENERATED ALWAYS AS IDENTITY`).
  * `date_key` uses an integer smart key in `YYYYMMDD` format (e.g., `20261015` for October 15, 2026) to allow partition pruning and zero-lookup date filtering.
  * Other dimensions (`dim_student`, `dim_faculty`, etc.) use integer identity keys starting at 1. Unknown or missing values map to reserved surrogate key `0` (e.g., "Unknown / Not Applicable").
* **Fact Tables:** 64-bit BigInt surrogate keys (`BIGINT GENERATED ALWAYS AS IDENTITY`), paired with an immutable natural business key (`submission_id UUID`) enforcing idempotent upserts.

---

## 6. Foreign-Key Strategy

Referential integrity is strictly enforced across all relational associations in `cddp_core`:

1. **`ON DELETE RESTRICT` (Default for Core Masters & Governance):**
   * Applied to `academic_years`, `semesters`, `categories`, `departments`, `roles`, and `users`.
   * *Rule:* A category, semester, or academic year cannot be physically deleted if active or historical submissions reference it.
2. **`ON DELETE CASCADE` (Tightly Bound Dependent Entities):**
   * Applied strictly to transient or tightly coupled composite entities:
     * `user_sessions` cascades on `users.id` deletion.
     * `role_permissions` cascades on `roles.id` or `permissions.id` deletion.
     * `submission_documents` cascades on `submissions.id` deletion **only if** the submission is in `DRAFT` status.
3. **`ON DELETE SET NULL` (Optional References):**
   * Applied to audit and notification foreign keys when user accounts are deactivated or purged under data privacy retention policies (e.g., `notifications.sender_id`).
4. **Zero Cross-Schema Foreign Keys:**
   * No foreign keys are created from `cddp_analytics` tables pointing to `cddp_core` tables. Analytics maintains conformed dimensions with natural UUID columns matching OLTP IDs, populated through the ETL pipeline.

---

## 7. Normalization Strategy

### 7.1 OLTP Normalization (`cddp_core`)
The transactional schema is normalized to **Third Normal Form (3NF)**:
* **1NF:** All attributes are atomic. Multi-value attributes (e.g., uploaded documents, verification history) are isolated into dedicated tables (`documents`, `reviews`). JSONB columns are restricted strictly to polymorphic, category-specific metadata schemes that vary by domain.
* **2NF:** Every non-key column is fully functionally dependent on the complete primary key.
* **3NF:** No non-key attribute is transitively dependent on the primary key. For example:
  * Identity credentials belong in `users`.
  * Academic attributes (e.g., `roll_number`, `batch_year`) reside exclusively in `students`.
  * Faculty attributes (e.g., `employee_id`, `designation`) reside exclusively in `faculty`.
  * Department names and codes are isolated in `departments`.

### 7.2 OLAP Dimensional Modeling (`cddp_analytics`)
The analytics schema intentionally denormalizes data into a **Kimball Star Schema**:
* Eliminates multi-table relational joins during analytical query execution.
* Fact tables hold additive and semi-additive numeric metrics (e.g., `submission_count`, `ctc_lpa`, `review_duration_days`, `impact_factor`).
* Dimension tables contain rich, denormalized textual attributes (e.g., student degree program, department name, semester name, category domain) optimized for slice-and-dice queries in dashboards and accreditation dossiers.

---

## 8. Indexing Strategy

To guarantee sub-100ms response times for operational workflows and sub-500ms dashboard queries, indexes are planned systematically:

1. **Primary & Unique Key Indexing:**
   * All primary keys and unique constraints automatically receive native B-Tree indexes.
2. **Foreign-Key Indexing:**
   * Every foreign-key column in `cddp_core` is explicitly indexed to prevent full table scans during joins and parent row locking.
3. **Composite Covering Indexes:**
   * High-frequency operational search and verification queues use composite B-Tree indexes matching filter cardinality:
     * `(department_id, academic_year_id, semester_id, status)` on `cddp_core.submissions`.
     * `(student_id, academic_year_id, status)` on `cddp_core.submissions`.
4. **Partial (Filtered) Indexes:**
   * Used for state-specific queries and business rule enforcement:
     * Enforce single active academic year: `CREATE UNIQUE INDEX uq_academic_years_active_dept ON cddp_core.academic_years(department_id) WHERE status = 'ACTIVE';`
     * Accelerate faculty queue lookups: `CREATE INDEX ix_submissions_pending_queue ON cddp_core.submissions(category_id, created_at) WHERE status = 'PENDING_REVIEW';`
     * Unread notifications: `CREATE INDEX ix_notifications_unread ON cddp_core.notifications(user_id, created_at) WHERE is_read = FALSE;`
5. **Generalized Inverted Index (GIN) on JSONB:**
   * GIN indexes with `jsonb_path_ops` are configured on dynamic category metadata columns (`submissions.metadata_values`) to support sub-millisecond filtering on custom fields (e.g., `metadata_values @> '{"doi": "10.1145/..."}'`).

---

## 9. Constraint Strategy

Integrity rules are declared natively at the database level rather than relying solely on application-layer code:

* **Domain & Type Constraints:** PostgreSQL native enumerations (`ENUM`) enforce lifecycle states (`submission_status_enum`, `academic_year_status_enum`, `semester_type_enum`, `review_decision_enum`, `role_name_enum`).
* **Check Constraints (`CHECK`):**
  * Date chronology: `end_date >= start_date`.
  * Metric sanity: `ctc_lpa >= 0.50`, `gpa >= 0.00 AND gpa <= 10.00`.
  * Review rejection rule: `(decision != 'REJECTED') OR (reason IS NOT NULL AND length(trim(reason)) >= 10)`.
  * Non-negative file sizes: `file_size_bytes > 0 AND file_size_bytes <= 10485760` (10 MB limit).
* **Unique Constraints (`UNIQUE`):**
  * Roll number uniqueness: `students.roll_number`.
  * Employee ID uniqueness: `faculty.employee_id`.
  * Document storage key uniqueness: `documents.storage_key`.
  * Document content deduplication per submission: `(submission_id, sha256_hash)`.
  * Semester uniqueness per academic year: `(academic_year_id, semester_type)`.

---

## 10. Transaction & Concurrency Strategy

1. **Default Transaction Isolation Level:** `READ COMMITTED`.
   * Standard for PostgreSQL OLTP operations. Eliminates dirty reads while minimizing row lock contention during concurrent student submissions.
2. **Repeatable Read for Critical State Transitions:**
   * Verification decisions (`APPROVE`, `REJECT`) and academic year rollover workflows execute under `REPEATABLE READ` or explicit row-level locking (`SELECT FOR UPDATE`) on target rows.
3. **Optimistic Concurrency Control:**
   * `cddp_core.submissions` includes a `version INT NOT NULL DEFAULT 1` column. State transitions verify that `version = :expected_version` before committing updates, incrementing `version = version + 1`. This prevents simultaneous review race conditions if two faculty coordinators inspect the same submission concurrently.
4. **Short Transaction Windows:**
   * File uploads to MinIO/S3 are executed **prior** to the database transaction. The database transaction opens only to validate and insert the document metadata record and update submission states, keeping transaction hold times under 15ms.

---

## 11. Soft-Delete & Archive Strategy

To preserve historical auditability and satisfy accreditation compliance (NAAC 5-year data retention mandate):

1. **Zero Hard Deletes on Master & Operational Records:**
   * Hard SQL `DELETE` operations are completely forbidden on `academic_years`, `semesters`, `categories`, `students`, `faculty`, `submissions`, `documents`, and `reviews`.
   * Physical delete is permitted only for `DRAFT` submissions and unlinked temporary files before submission finalization.
2. **Soft-Delete Mechanics:**
   * Entities carry an `is_active BOOLEAN NOT NULL DEFAULT TRUE` and `deleted_at TIMESTAMPTZ NULL` column where soft deletion is applicable (e.g., student accounts, faculty profiles, category availability).
3. **Academic Year Archival Strategy:**
   * Academic years transition through the lifecycle: `DRAFT` $\rightarrow$ `ACTIVE` $\rightarrow$ `ARCHIVED`.
   * Once marked `ARCHIVED`, database triggers prevent any `INSERT`, `UPDATE`, or `DELETE` on submissions or documents linked to that academic year.
   * Rollover creates a brand-new `ACTIVE` academic year with Odd and Even semesters and replicates category configurations, but **never copies or moves past student records**.

---

## 12. Audit Strategy & Append-Only Engine

All auditable actions within the platform are permanently recorded in `cddp_core.audit_logs`:

1. **Target Actions:**
   * `LOGIN`, `LOGOUT`, `SUBMISSION_CREATE`, `SUBMISSION_UPDATE`, `SUBMISSION_SUBMIT`, `VERIFICATION_APPROVE`, `VERIFICATION_REJECT`, `VERIFICATION_OVERRIDE`, `YEAR_CREATE`, `YEAR_ACTIVATE`, `YEAR_ROLLOVER`, `DOCUMENT_DOWNLOAD`, `ETL_EXECUTE`, `CONFIG_UPDATE`.
2. **Payload Structure:**
   * Sequential `id` (`BIGSERIAL`), `actor_id` (`UUID`), `action_type` (`VARCHAR(64)`), `entity_name` (`VARCHAR(64)`), `entity_id` (`UUID`), `old_values` (`JSONB`), `new_values` (`JSONB`), `ip_address` (`INET`), `created_at` (`TIMESTAMPTZ`).
3. **Database-Level Immutability Enforcement:**
   * An immutable database trigger function `prevent_audit_log_modification()` is attached to `cddp_core.audit_logs`.
   * Any attempt by any database user (including the application connection pool) to execute `UPDATE` or `DELETE` raises a hard SQL exception:
     `ERRCODE 42501: CDDP audit logs are strictly append-only and cannot be updated or deleted.`
   * In addition, `GRANT` statements explicitly grant only `SELECT` and `INSERT` on `cddp_core.audit_logs` to `cddp_app_user`.

---

## 13. Row-Level Security (RLS) Strategy

The platform reinforces API authorization guards with native PostgreSQL Row-Level Security (RLS) on key transactional tables:

1. **Session Variables Passed by Backend:**
   At the start of every database transaction, the FastAPI backend sets local transaction-scoped variables via `SET LOCAL`:
   ```sql
   SET LOCAL app.current_user_id = '<user-uuid>';
   SET LOCAL app.current_user_role = 'ROLE_STUDENT'; -- or ROLE_FACULTY, ROLE_HOD, ROLE_ADMIN
   SET LOCAL app.current_department_id = '<dept-uuid>';
   ```
2. **Target RLS Policies:**
   * `cddp_core.submissions`:
     * **Students:** Can `SELECT`, `INSERT`, and `UPDATE` (while `DRAFT` or `REJECTED`) strictly where `student_id = current_setting('app.current_user_id')::uuid`.
     * **Faculty & HOD:** Can `SELECT` submissions where `department_id = current_setting('app.current_department_id')::uuid`.
     * **Faculty:** Can update review fields strictly for pending departmental submissions.
     * **Admin:** Prohibited from creating or approving submissions; permitted `SELECT` metadata strictly for technical support.
   * `cddp_core.documents`:
     * Inherits submission access checks via join predicate.
   * `cddp_core.audit_logs`:
     * Read access restricted to `ROLE_HOD` and `ROLE_ADMIN` matching departmental boundaries.

---

## 14. Core OLTP Entity Model

The transactional domain model encompasses 19 normalized entities partitioned across five functional modules:

```
+--------------------------------------------------------------------------------------------------+
|                                  CDDP Core OLTP Entity Map                                       |
+--------------------------------------------------------------------------------------------------+
| 1. Authentication & Security                                                                     |
|    - roles                     : System security roles (STUDENT, FACULTY, HOD, ADMIN)            |
|    - permissions               : Fine-grained operational permissions catalog                    |
|    - role_permissions          : RBAC mapping junction                                           |
|    - users                     : Authentication credentials, security flags, primary role        |
|    - user_sessions             : Active refresh tokens and session tracking                      |
|                                                                                                  |
| 2. Department & Academic Profiles                                                                |
|    - departments               : Academic department master entity (e.g., Computer Engineering)   |
|    - students                  : Student profile (roll number, batch, degree program, GPA)       |
|    - faculty                   : Faculty profile (employee ID, designation, specialization)      |
|                                                                                                  |
| 3. Academic Calendar & Taxonomy                                                                  |
|    - academic_years            : Lifecycle entity (DRAFT, ACTIVE, ARCHIVED) scoped by department |
|    - semesters                 : Odd / Even semester partitioning under an academic year         |
|    - categories                : Master list of 14 configurable achievement categories           |
|    - category_configurations   : Per-year/semester category availability toggles                 |
|                                                                                                  |
| 4. Operational Records & Workflow                                                                |
|    - submissions               : Core transactional claims (title, status, dynamic JSON metadata)|
|    - documents                 : Object storage proof metadata (hashes, keys, MIME types)        |
|    - submission_documents      : Junction tracking evidence attachments & document versioning    |
|    - reviews                   : Verification decision log (reviewer, decision, reason, comments)|
|                                                                                                  |
| 5. Platform Governance & Communications                                                          |
|    - notifications             : In-app user notifications and delivery status                   |
|    - audit_logs                : Append-only immutable system and compliance ledger              |
|    - system_settings           : Departmental operational configuration and feature flags        |
+--------------------------------------------------------------------------------------------------+
```

---

## 15. Detailed OLTP Table Definitions

### 15.1 `cddp_core.roles`
* **Purpose:** Stores the four immutable system roles governing platform access control.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Role unique surrogate identifier |
| `name` | `VARCHAR(32)` | No | - | - | - | Yes | `name IN ('ROLE_STUDENT', 'ROLE_FACULTY', 'ROLE_HOD', 'ROLE_ADMIN')` | Standardized role identifier |
| `display_name` | `VARCHAR(64)` | No | - | - | - | - | - | Human-readable role title |
| `description` | `TEXT` | Yes | `NULL` | - | - | - | - | Detailed description of role authority |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Audit creation timestamp |

---

### 15.2 `cddp_core.permissions`
* **Purpose:** Catalog of granular system permissions (`PERM-*`) evaluated by backend route guards.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Permission unique surrogate identifier |
| `code` | `VARCHAR(64)` | No | - | - | - | Yes | `length(trim(code)) >= 5` | Unique code (e.g., `PERM-STU-SUBMIT`) |
| `resource` | `VARCHAR(64)` | No | - | - | - | - | - | Target domain resource entity |
| `action` | `VARCHAR(32)` | No | - | - | - | - | `action IN ('CREATE', 'READ', 'UPDATE', 'DELETE', 'APPROVE', 'REJECT', 'DOWNLOAD', 'EXPORT', 'MANAGE')` | Authorized operational action |
| `scope` | `VARCHAR(32)` | No | - | - | - | - | `scope IN ('OWN', 'ASSIGNED', 'DEPT', 'SYSTEM')` | Data evaluation boundary |
| `description` | `TEXT` | Yes | `NULL` | - | - | - | - | Description of permitted operations |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Audit creation timestamp |

---

### 15.3 `cddp_core.role_permissions`
* **Purpose:** Junction associating permissions to system roles.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Surrogate identifier |
| `role_id` | `UUID` | No | - | - | `roles(id) ON DELETE CASCADE` | Composite | - | Associated role reference |
| `permission_id` | `UUID` | No | - | - | `permissions(id) ON DELETE CASCADE`| Composite | - | Associated permission reference |
| `granted_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Timestamp when permission was assigned |

* **Unique Constraint:** `uq_role_permissions (role_id, permission_id)`

---

### 15.4 `cddp_core.departments`
* **Purpose:** Departmental organizational master entity scoping all academic records.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Department unique identifier |
| `code` | `VARCHAR(16)` | No | - | - | - | Yes | `code = upper(trim(code))` | Uppercase code (e.g., `COMP_ENG`) |
| `name` | `VARCHAR(128)` | No | - | - | - | Yes | - | Full department name |
| `short_name` | `VARCHAR(32)` | No | - | - | - | - | - | Abbreviated name (e.g., `CE`) |
| `is_active` | `BOOLEAN` | No | `TRUE` | - | - | - | - | Operational activation flag |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Last modification timestamp |

---

### 15.5 `cddp_core.users`
* **Purpose:** Centralized authentication entity holding login credentials, role binding, and department scoping.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | User unique surrogate identifier |
| `department_id` | `UUID` | No | - | - | `departments(id) ON DELETE RESTRICT`| - | - | Academic department affiliation |
| `role_id` | `UUID` | No | - | - | `roles(id) ON DELETE RESTRICT` | - | - | Primary security role binding |
| `identifier` | `VARCHAR(64)` | No | - | - | - | Yes | `length(trim(identifier)) >= 3` | Unique login handle (Roll No / Emp ID) |
| `email` | `VARCHAR(255)` | No | - | - | - | Yes | `email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'` | Unique verified email address |
| `password_hash`| `VARCHAR(255)` | No | - | - | - | - | `length(password_hash) >= 60` | Argon2id / bcrypt salted password hash |
| `first_name` | `VARCHAR(64)` | No | - | - | - | - | - | Legal first name |
| `last_name` | `VARCHAR(64)` | No | - | - | - | - | - | Legal surname |
| `phone_number` | `VARCHAR(20)` | Yes | `NULL` | - | - | - | - | Contact mobile number |
| `is_active` | `BOOLEAN` | No | `TRUE` | - | - | - | - | Account active status flag |
| `is_verified` | `BOOLEAN` | No | `FALSE` | - | - | - | - | Email verification confirmation flag |
| `failed_login_attempts` | `INT` | No | `0` | - | - | - | `failed_login_attempts >= 0` | Counter for brute-force rate limiting |
| `locked_until` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Temporary lockout expiry timestamp |
| `last_login_at`| `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp of most recent authentication |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Account creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record update timestamp |

---

### 15.6 `cddp_core.user_sessions`
* **Purpose:** Refresh token storage and active user session tracking.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Session unique surrogate identifier |
| `user_id` | `UUID` | No | - | - | `users(id) ON DELETE CASCADE` | - | - | User associated with session |
| `refresh_token_hash`| `VARCHAR(64)`| No | - | - | - | Yes | - | SHA-256 hash of issued refresh token |
| `user_agent` | `TEXT` | Yes | `NULL` | - | - | - | - | Client browser / device user agent |
| `ip_address` | `INET` | Yes | `NULL` | - | - | - | - | Client IP address at session issue |
| `is_revoked` | `BOOLEAN` | No | `FALSE` | - | - | - | - | Explicit logout revocation flag |
| `expires_at` | `TIMESTAMPTZ` | No | - | - | - | - | - | Absolute expiration timestamp (7 days) |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Session creation timestamp |

---

### 15.7 `cddp_core.students`
* **Purpose:** Domain profile holding student-specific academic attributes. Directly extends `cddp_core.users`.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | - | Yes | `users(id) ON DELETE RESTRICT` | Yes | - | Student profile identifier matching User PK |
| `roll_number` | `VARCHAR(32)` | No | - | - | - | Yes | `roll_number = upper(trim(roll_number))` | Official collegiate Roll Number |
| `batch_year` | `VARCHAR(9)` | No | - | - | - | - | `batch_year ~* '^[0-9]{4}-[0-9]{4}$'` | Admission batch span (e.g., `2024-2028`) |
| `degree_program`| `VARCHAR(64)` | No | - | - | - | - | - | Enrolled program (e.g., `B.Tech Computer Eng`) |
| `current_semester`| `SMALLINT`| No | `1` | - | - | - | `current_semester BETWEEN 1 AND 8` | Current active semester index |
| `admission_year`| `INT` | No | - | - | - | - | `admission_year BETWEEN 2000 AND 2099` | Academic enrollment year |
| `mentor_faculty_id`| `UUID` | Yes | `NULL` | - | `faculty(id) ON DELETE SET NULL` | - | - | Assigned faculty mentor / advisor |
| `cgpa` | `NUMERIC(4,2)`| Yes | `NULL` | - | - | - | `cgpa >= 0.00 AND cgpa <= 10.00` | Latest cumulative grade point average |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Profile creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Profile update timestamp |

---

### 15.8 `cddp_core.faculty`
* **Purpose:** Domain profile holding faculty-specific academic attributes. Directly extends `cddp_core.users`.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | - | Yes | `users(id) ON DELETE RESTRICT` | Yes | - | Faculty profile identifier matching User PK |
| `employee_id` | `VARCHAR(32)` | No | - | - | - | Yes | `employee_id = upper(trim(employee_id))` | Official departmental Employee ID |
| `designation` | `VARCHAR(64)` | No | - | - | - | - | `designation IN ('Professor', 'Associate Professor', 'Assistant Professor', 'Adjunct Faculty', 'HOD')` | Academic staff designation |
| `specialization`| `VARCHAR(128)`| Yes | `NULL` | - | - | - | - | Domain expertise (e.g., `Artificial Intelligence`) |
| `qualification` | `VARCHAR(64)` | No | - | - | - | - | - | Highest degree (e.g., `Ph.D.`, `M.Tech`) |
| `date_of_joining`| `DATE` | No | - | - | - | - | - | Employment commencement date |
| `cabin_location`| `VARCHAR(64)` | Yes | `NULL` | - | - | - | - | Departmental office/cabin room identifier |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Profile creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Profile update timestamp |

---

### 15.9 `cddp_core.academic_years`
* **Purpose:** Represents the annual academic operational cycle. Governed by a strict lifecycle state machine.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Academic Year unique identifier |
| `department_id` | `UUID` | No | - | - | `departments(id) ON DELETE RESTRICT`| - | - | Department owning this academic year |
| `year_name` | `VARCHAR(9)` | No | - | - | - | - | `year_name ~* '^[0-9]{4}-[0-9]{2,4}$'` | Academic calendar label (e.g., `2026-2027`) |
| `start_date` | `DATE` | No | - | - | - | - | - | Official academic session start date |
| `end_date` | `DATE` | No | - | - | - | - | `end_date > start_date` | Official academic session end date |
| `status` | `VARCHAR(16)` | No | `'DRAFT'` | - | - | - | `status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')` | Current lifecycle state |
| `activated_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when transitioned to `ACTIVE` |
| `archived_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when transitioned to `ARCHIVED` |
| `created_by` | `UUID` | No | - | - | `users(id) ON DELETE RESTRICT` | - | - | Actor who initiated the year |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record update timestamp |

* **Unique Constraints:**
  * `uq_academic_years_dept_year_name (department_id, year_name)`
  * Partial unique index enforcing single active year per department:
    `CREATE UNIQUE INDEX uq_academic_years_single_active ON cddp_core.academic_years(department_id) WHERE status = 'ACTIVE';`

---

### 15.10 `cddp_core.semesters`
* **Purpose:** Represents Odd and Even semester periods partitioned under an Academic Year.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Semester unique surrogate identifier |
| `academic_year_id`| `UUID` | No | - | - | `academic_years(id) ON DELETE RESTRICT`| Composite | - | Enclosing academic year |
| `semester_type` | `VARCHAR(8)` | No | - | - | - | Composite | `semester_type IN ('ODD', 'EVEN')` | Semester classification |
| `start_date` | `DATE` | No | - | - | - | - | - | Semester instruction start date |
| `end_date` | `DATE` | No | - | - | - | - | `end_date > start_date` | Semester instruction end date |
| `status` | `VARCHAR(16)` | No | `'UPCOMING'` | - | - | - | `status IN ('UPCOMING', 'ACTIVE', 'CLOSED')` | Semester operational status |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record update timestamp |

* **Unique Constraint:** `uq_semesters_year_type (academic_year_id, semester_type)`

---

### 15.11 `cddp_core.categories`
* **Purpose:** Master catalog of configurable student achievement and academic claim categories.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Category unique identifier |
| `code` | `VARCHAR(32)` | No | - | - | - | Yes | `code = upper(trim(code))` | Unique machine code (e.g., `RESEARCH_PAPERS`)|
| `name` | `VARCHAR(128)` | No | - | - | - | Yes | - | Human-readable category title |
| `description` | `TEXT` | Yes | `NULL` | - | - | - | - | Submission guidance text |
| `domain` | `VARCHAR(32)` | No | - | - | - | - | `domain IN ('ACADEMIC', 'RESEARCH', 'CAREER', 'EXTRACURRICULAR', 'INSTITUTIONAL')` | High-level categorization domain |
| `metadata_schema`| `JSONB` | No | `'{}'::jsonb`| - | - | - | `jsonb_typeof(metadata_schema) = 'object'` | JSON Schema specifying required custom fields |
| `is_system_default`|`BOOLEAN` | No | `TRUE` | - | - | - | - | Flag indicating standard platform category |
| `is_active` | `BOOLEAN` | No | `TRUE` | - | - | - | - | Global active flag |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Update timestamp |

---

### 15.12 `cddp_core.category_configurations`
* **Purpose:** Governs whether a category is enabled for submissions during a particular academic year or semester.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Configuration unique surrogate identifier |
| `academic_year_id`| `UUID` | No | - | - | `academic_years(id) ON DELETE RESTRICT`| Composite | - | Target academic year |
| `semester_id` | `UUID` | Yes | `NULL` | - | `semesters(id) ON DELETE RESTRICT`| Composite | - | Specific semester scoping (or null for all) |
| `category_id` | `UUID` | No | - | - | `categories(id) ON DELETE RESTRICT` | Composite | - | Target category |
| `is_enabled` | `BOOLEAN` | No | `TRUE` | - | - | - | - | Submissions allowed toggle |
| `submission_deadline`| `TIMESTAMPTZ`| Yes| `NULL` | - | - | - | - | Optional cutoff timestamp for category |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record creation timestamp |

* **Unique Constraint:** `uq_category_config (academic_year_id, category_id, coalesce(semester_id, '00000000-0000-0000-0000-000000000000'::uuid))`

---

### 15.13 `cddp_core.submissions`
* **Purpose:** Central transactional record representing student achievement claims submitted for verification.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Submission unique surrogate identifier |
| `student_id` | `UUID` | No | - | - | `students(id) ON DELETE RESTRICT` | - | - | Submitting student reference |
| `department_id` | `UUID` | No | - | - | `departments(id) ON DELETE RESTRICT`| - | - | Scoping department reference |
| `academic_year_id`| `UUID` | No | - | - | `academic_years(id) ON DELETE RESTRICT`| - | - | Academic year when claim occurred |
| `semester_id` | `UUID` | No | - | - | `semesters(id) ON DELETE RESTRICT`| - | - | Semester period when claim occurred |
| `category_id` | `UUID` | No | - | - | `categories(id) ON DELETE RESTRICT` | - | - | Category classification |
| `title` | `VARCHAR(255)` | No | - | - | - | - | `length(trim(title)) >= 5` | Formal title of achievement or project |
| `description` | `TEXT` | Yes | `NULL` | - | - | - | - | Detailed narrative of the activity |
| `metadata_values`| `JSONB` | No | `'{}'::jsonb`| - | - | - | `jsonb_typeof(metadata_values) = 'object'` | Dynamic typed category metadata payload |
| `status` | `VARCHAR(16)` | No | `'DRAFT'` | - | - | - | `status IN ('DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED')` | Finite state machine workflow status |
| `rejection_reason`| `TEXT` | Yes | `NULL` | - | - | - | `(status != 'REJECTED') OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) >= 10)` | Mandatory feedback if rejected |
| `submitted_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when moved to `PENDING_REVIEW` |
| `approved_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when moved to `APPROVED` |
| `rejected_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when moved to `REJECTED` |
| `approved_by` | `UUID` | Yes | `NULL` | - | `users(id) ON DELETE RESTRICT` | - | - | Reviewer who verified/approved claim |
| `rejected_by` | `UUID` | Yes | `NULL` | - | `users(id) ON DELETE RESTRICT` | - | - | Reviewer who rejected claim |
| `version` | `INT` | No | `1` | - | - | - | `version >= 1` | Optimistic concurrency control version |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Draft initiation timestamp |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Record update timestamp |

---

### 15.14 `cddp_core.documents`
* **Purpose:** Stores cryptographic and object-storage metadata for evidence documents. Binaries reside in MinIO/S3.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Document metadata unique identifier |
| `original_filename`|`VARCHAR(255)`| No | - | - | - | - | `length(trim(original_filename)) > 0` | Original uploaded client filename |
| `storage_key` | `VARCHAR(512)` | No | - | - | - | Yes | `storage_key ~* '^documents/.+'` | Deterministic S3/MinIO bucket object key |
| `mime_type` | `VARCHAR(100)` | No | - | - | - | - | `mime_type IN ('application/pdf', 'image/png', 'image/jpeg')` | Magic-byte verified MIME type |
| `file_size_bytes`| `BIGINT` | No | - | - | - | - | `file_size_bytes > 0 AND file_size_bytes <= 10485760` | File size in bytes ($\le$ 10 MB) |
| `sha256_hash` | `CHAR(64)` | No | - | - | - | - | `sha256_hash ~* '^[0-9a-f]{64}$'` | Cryptographic SHA-256 payload digest |
| `uploaded_by` | `UUID` | No | - | - | `users(id) ON DELETE RESTRICT` | - | - | User who performed the upload |
| `scan_status` | `VARCHAR(16)` | No | `'CLEAN'` | - | - | - | `scan_status IN ('PENDING', 'CLEAN', 'INFECTED')` | Antivirus malware scan status |
| `storage_status`| `VARCHAR(16)` | No | `'ONLINE'`| - | - | - | `storage_status IN ('ONLINE', 'ARCHIVED', 'PURGED')` | Object storage availability state |
| `version_number`| `INT` | No | `1` | - | - | - | `version_number >= 1` | Document version sequence number |
| `uploaded_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Upload completion timestamp |

---

### 15.15 `cddp_core.submission_documents`
* **Purpose:** Junction binding uploaded evidence documents to submissions, enforcing proof requirements.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Junction surrogate identifier |
| `submission_id` | `UUID` | No | - | - | `submissions(id) ON DELETE RESTRICT` | Composite | - | Associated submission reference |
| `document_id` | `UUID` | No | - | - | `documents(id) ON DELETE RESTRICT` | Composite | - | Associated document metadata reference |
| `document_role` | `VARCHAR(32)` | No | `'PRIMARY_PROOF'` | - | - | - | `document_role IN ('PRIMARY_PROOF', 'SUPPLEMENTARY', 'CERTIFICATE', 'SCORECARD')` | Semantic role of document |
| `is_active` | `BOOLEAN` | No | `TRUE` | - | - | - | - | Attachment active status |
| `attached_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Association timestamp |

* **Unique Constraint:** `uq_submission_documents (submission_id, document_id)`

---

### 15.16 `cddp_core.reviews`
* **Purpose:** Comprehensive review ledger capturing faculty decisions, reasons, and evaluation comments.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Review log unique identifier |
| `submission_id` | `UUID` | No | - | - | `submissions(id) ON DELETE RESTRICT`| - | - | Target submission evaluated |
| `reviewer_id` | `UUID` | No | - | - | `users(id) ON DELETE RESTRICT` | - | - | Faculty or HOD who conducted review |
| `decision` | `VARCHAR(16)` | No | - | - | - | - | `decision IN ('APPROVED', 'REJECTED', 'REQUEST_INFO')` | Review outcome |
| `reason` | `TEXT` | Yes | `NULL` | - | - | - | `(decision != 'REJECTED') OR (reason IS NOT NULL AND length(trim(reason)) >= 10)` | Feedback narrative ($\ge$ 10 chars if rejected) |
| `comments` | `TEXT` | Yes | `NULL` | - | - | - | - | Optional reviewer internal notes |
| `reviewed_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Timestamp when review decision was taken |

---

### 15.17 `cddp_core.notifications`
* **Purpose:** Manages in-app alerts and delivery state for students and faculty regarding workflow transitions.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | Yes | - | Yes | - | Notification unique identifier |
| `user_id` | `UUID` | No | - | - | `users(id) ON DELETE CASCADE` | - | - | Recipient user |
| `sender_id` | `UUID` | Yes | `NULL` | - | `users(id) ON DELETE SET NULL`| - | - | Originating actor (or null if system) |
| `title` | `VARCHAR(128)` | No | - | - | - | - | - | Alert summary header |
| `message` | `TEXT` | No | - | - | - | - | - | Detailed alert body |
| `notification_type`|`VARCHAR(32)` | No | - | - | - | - | `notification_type IN ('SUBMISSION_SUBMITTED', 'SUBMISSION_APPROVED', 'SUBMISSION_REJECTED', 'YEAR_ROLLOVER', 'SYSTEM_ALERT')` | Alert classification |
| `link_url` | `VARCHAR(255)` | Yes | `NULL` | - | - | - | - | Client navigation route URL |
| `is_read` | `BOOLEAN` | No | `FALSE` | - | - | - | - | Read status flag |
| `read_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when marked as read |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Creation timestamp |

---

### 15.18 `cddp_core.audit_logs`
* **Purpose:** Append-only, tamper-proof system audit ledger protected by database engine triggers.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `BIGSERIAL` | No | - | Yes | - | Yes | - | Monotonically increasing sequence ID |
| `event_uuid` | `UUID` | No | `gen_random_uuid()` | - | - | Yes | - | Unique event correlation UUID |
| `actor_id` | `UUID` | Yes | `NULL` | - | `users(id) ON DELETE SET NULL`| - | - | Authenticated actor triggering action |
| `action_type` | `VARCHAR(64)` | No | - | - | - | - | - | Action token (e.g., `SUBMISSION_APPROVED`) |
| `entity_name` | `VARCHAR(64)` | No | - | - | - | - | - | Database table / domain entity modified |
| `entity_id` | `UUID` | Yes | `NULL` | - | - | - | - | Primary key UUID of modified entity |
| `previous_state`| `JSONB` | Yes | `NULL` | - | - | - | - | State snapshot prior to mutation |
| `new_state` | `JSONB` | Yes | `NULL` | - | - | - | - | State snapshot following mutation |
| `metadata` | `JSONB` | No | `'{}'::jsonb`| - | - | - | - | Client IP, user agent, request trace context |
| `ip_address` | `INET` | Yes | `NULL` | - | - | - | - | Client IP address |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Immutable creation timestamp |

---

### 15.19 `cddp_core.system_settings`
* **Purpose:** Dynamic key-value operational configuration flags for the departmental platform.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `key` | `VARCHAR(64)` | No | - | Yes | - | Yes | `key = upper(trim(key))` | Configuration setting key name |
| `department_id` | `UUID` | Yes | `NULL` | - | `departments(id) ON DELETE CASCADE`| - | - | Department override (null for global) |
| `value` | `JSONB` | No | - | - | - | - | - | JSON serialized configuration value |
| `description` | `TEXT` | Yes | `NULL` | - | - | - | - | Setting purpose explanation |
| `is_read_only` | `BOOLEAN` | No | `FALSE` | - | - | - | - | Prevents API-level modification if true |
| `updated_by` | `UUID` | Yes | `NULL` | - | `users(id) ON DELETE SET NULL`| - | - | Administrator who modified setting |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Last modification timestamp |

---

## 16. OLTP Relationships & Cardinalities

The relational cardinality across the transactional schema adheres to explicit domain boundaries:

| Parent Table | Child Table | Relationship Type | Cardinality | Business Rule Enforced |
|---|---|---|---|---|
| `departments` | `users` | One-to-Many | $1 : N$ | Every user belongs to exactly one department |
| `departments` | `academic_years` | One-to-Many | $1 : N$ | A department governs multiple academic years over time |
| `roles` | `users` | One-to-Many | $1 : N$ | Every user possesses exactly one primary system role |
| `roles` | `role_permissions` | One-to-Many | $1 : N$ | A role grants multiple fine-grained permissions |
| `permissions` | `role_permissions` | One-to-Many | $1 : N$ | A permission is assigned to multiple roles |
| `users` | `students` | One-to-One (Optional)| $1 : 0..1$| Exactly one student profile per `ROLE_STUDENT` user |
| `users` | `faculty` | One-to-One (Optional)| $1 : 0..1$| Exactly one faculty profile per `ROLE_FACULTY` / `HOD` user |
| `users` | `user_sessions` | One-to-Many | $1 : N$ | A user can have multiple concurrent active sessions |
| `faculty` | `students` | One-to-Many | $0..1 : N$| A faculty member mentors zero or more students |
| `academic_years` | `semesters` | One-to-Many | $1 : 2$ | Exactly two semesters (`ODD` and `EVEN`) per academic year |
| `academic_years` | `category_configurations`| One-to-Many | $1 : N$ | Academic year configures multiple categories |
| `categories` | `category_configurations`| One-to-Many | $1 : N$ | Category is configured across multiple academic years |
| `students` | `submissions` | One-to-Many | $1 : N$ | A student creates zero or more achievement submissions |
| `categories` | `submissions` | One-to-Many | $1 : N$ | A submission classifies under exactly one category |
| `academic_years` | `submissions` | One-to-Many | $1 : N$ | A submission is scoped to exactly one academic year |
| `semesters` | `submissions` | One-to-Many | $1 : N$ | A submission is partitioned into exactly one semester |
| `submissions` | `submission_documents` | One-to-Many | $1 : 1..N$ | A submission mandates at least one proof document |
| `documents` | `submission_documents` | One-to-Many | $1 : N$ | A document can be associated as proof for a submission |
| `submissions` | `reviews` | One-to-Many | $1 : N$ | A submission maintains a history of verification reviews |
| `users` | `reviews` | One-to-Many | $1 : N$ | A faculty member or HOD conducts multiple reviews |
| `users` | `notifications` | One-to-Many | $1 : N$ | A user receives multiple in-app notifications |
| `users` | `audit_logs` | One-to-Many | $0..1 : N$| An actor triggers multiple append-only audit entries |

---

## 17. Entity-Relationship (ER) Diagram (OLTP)

The following Mermaid diagram depicts the complete relational topology of the `cddp_core` schema:

```mermaid
erDiagram
    DEPARTMENTS ||--o{ USERS : "employs/enrolls"
    DEPARTMENTS ||--o{ ACADEMIC_YEARS : "schedules"
    ROLES ||--o{ USERS : "authorizes"
    ROLES ||--|{ ROLE_PERMISSIONS : "binds"
    PERMISSIONS ||--|{ ROLE_PERMISSIONS : "assigned_to"

    USERS ||--o| STUDENTS : "profile_ext"
    USERS ||--o| FACULTY : "profile_ext"
    USERS ||--o{ USER_SESSIONS : "authenticates"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ AUDIT_LOGS : "triggers"

    FACULTY ||--o{ STUDENTS : "mentors"

    ACADEMIC_YEARS ||--|{ SEMESTERS : "divides_into"
    ACADEMIC_YEARS ||--o{ CATEGORY_CONFIGURATIONS : "configures"
    CATEGORIES ||--o{ CATEGORY_CONFIGURATIONS : "applies_to"

    STUDENTS ||--o{ SUBMISSIONS : "authors"
    ACADEMIC_YEARS ||--o{ SUBMISSIONS : "scopes"
    SEMESTERS ||--o{ SUBMISSIONS : "partitions"
    CATEGORIES ||--o{ SUBMISSIONS : "classifies"

    SUBMISSIONS ||--|{ SUBMISSION_DOCUMENTS : "evidenced_by"
    DOCUMENTS ||--o{ SUBMISSION_DOCUMENTS : "attached_to"

    SUBMISSIONS ||--o{ REVIEWS : "evaluated_in"
    FACULTY ||--o{ REVIEWS : "conducts"

    USERS {
        uuid id PK
        uuid department_id FK
        uuid role_id FK
        varchar identifier UK
        varchar email UK
        varchar password_hash
        boolean is_active
    }

    STUDENTS {
        uuid id PK,FK
        varchar roll_number UK
        varchar batch_year
        varchar degree_program
        smallint current_semester
    }

    FACULTY {
        uuid id PK,FK
        varchar employee_id UK
        varchar designation
        varchar specialization
    }

    ACADEMIC_YEARS {
        uuid id PK
        uuid department_id FK
        varchar year_name
        date start_date
        date end_date
        varchar status
    }

    SEMESTERS {
        uuid id PK
        uuid academic_year_id FK
        varchar semester_type
        varchar status
    }

    CATEGORIES {
        uuid id PK
        varchar code UK
        varchar name UK
        varchar domain
        jsonb metadata_schema
    }

    SUBMISSIONS {
        uuid id PK
        uuid student_id FK
        uuid academic_year_id FK
        uuid semester_id FK
        uuid category_id FK
        varchar title
        varchar status
        text rejection_reason
        int version
    }

    DOCUMENTS {
        uuid id PK
        varchar storage_key UK
        varchar mime_type
        bigint file_size_bytes
        char sha256_hash
    }

    REVIEWS {
        uuid id PK
        uuid submission_id FK
        uuid reviewer_id FK
        varchar decision
        text reason
    }

    AUDIT_LOGS {
        bigserial id PK
        uuid actor_id FK
        varchar action_type
        varchar entity_name
        uuid entity_id
        jsonb old_values
        jsonb new_values
    }
```

---

## 18. Unique Constraints Catalog

| Constraint Name | Target Table | Target Columns | Rationale / Business Guarantee |
|---|---|---|---|
| `pk_roles` | `roles` | `(id)` | Surrogate primary key |
| `uq_roles_name` | `roles` | `(name)` | Prevents duplicate role definitions |
| `pk_permissions` | `permissions` | `(id)` | Surrogate primary key |
| `uq_permissions_code` | `permissions` | `(code)` | Prevents duplicate permission tokens |
| `uq_role_permissions` | `role_permissions` | `(role_id, permission_id)` | Prevents redundant role-permission assignments |
| `uq_departments_code` | `departments` | `(code)` | Guarantees uniqueness of departmental acronyms |
| `uq_departments_name` | `departments` | `(name)` | Guarantees uniqueness of official department title |
| `uq_users_identifier` | `users` | `(identifier)` | Uniqueness for login handle (Roll No / Emp ID) |
| `uq_users_email` | `users` | `(email)` | Uniqueness of primary authentication email |
| `uq_students_roll_number` | `students` | `(roll_number)` | Prevents duplicate academic roll numbers |
| `uq_faculty_employee_id` | `faculty` | `(employee_id)` | Prevents duplicate collegiate employee numbers |
| `uq_academic_years_dept_name`| `academic_years` | `(department_id, year_name)` | Prevents duplicate calendar labels per department |
| `uq_academic_years_active_dept`| `academic_years` | `(department_id)` WHERE `status = 'ACTIVE'` | **Guarantees at most ONE ACTIVE academic year per department** |
| `uq_semesters_year_type` | `semesters` | `(academic_year_id, semester_type)` | Prevents duplicate Odd or Even semesters in same year |
| `uq_categories_code` | `categories` | `(code)` | Prevents duplicate category machine identifiers |
| `uq_documents_storage_key`| `documents` | `(storage_key)` | Guarantees uniqueness of MinIO/S3 object keys |
| `uq_submission_documents` | `submission_documents` | `(submission_id, document_id)` | Prevents linking same document twice to a submission |
| `uq_audit_logs_event_uuid`| `audit_logs` | `(event_uuid)` | Guarantees idempotency of audit trail event tokens |

---

## 19. Check Constraints Catalog

| Constraint Name | Target Table | Expression | Guarantee |
|---|---|---|---|
| `ck_roles_valid_name` | `roles` | `name IN ('ROLE_STUDENT', 'ROLE_FACULTY', 'ROLE_HOD', 'ROLE_ADMIN')` | Enforces authorized roles |
| `ck_users_email_regex` | `users` | `email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'` | Format validation for email |
| `ck_students_current_sem` | `students` | `current_semester BETWEEN 1 AND 8` | Collegiate semester range |
| `ck_students_cgpa_range` | `students` | `cgpa >= 0.00 AND cgpa <= 10.00` | Standard 10-point GPA scale |
| `ck_academic_years_dates`| `academic_years` | `end_date > start_date` | Chronological date sequence |
| `ck_academic_years_status`| `academic_years` | `status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')` | Finite state machine validity |
| `ck_semesters_dates` | `semesters` | `end_date > start_date` | Chronological date sequence |
| `ck_semesters_type` | `semesters` | `semester_type IN ('ODD', 'EVEN')` | Binary semester partitioning |
| `ck_submissions_title_len`| `submissions` | `length(trim(title)) >= 5` | Prevents empty or trivial titles |
| `ck_submissions_status` | `submissions` | `status IN ('DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED')` | State machine transition control |
| `ck_submissions_rejection`| `submissions` | `(status != 'REJECTED') OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) >= 10)` | **Mandates $\ge$ 10 char rejection reason** |
| `ck_documents_filesize` | `documents` | `file_size_bytes > 0 AND file_size_bytes <= 10485760` | Enforces 10 MB maximum upload limit |
| `ck_documents_sha256` | `documents` | `sha256_hash ~* '^[0-9a-f]{64}$'` | Validates 64-char hex SHA-256 hash |
| `ck_documents_mimetypes` | `documents` | `mime_type IN ('application/pdf', 'image/png', 'image/jpeg')` | Restricts allowed file types |
| `ck_reviews_rejection_len`| `reviews` | `(decision != 'REJECTED') OR (reason IS NOT NULL AND length(trim(reason)) >= 10)` | **Mandates $\ge$ 10 char feedback on review** |

---

## 20. Foreign-Key Constraints Catalog

| Constraint Name | Source Table | Source Columns | Target Table | Target Columns | Action on Delete |
|---|---|---|---|---|---|
| `fk_users_departments` | `users` | `(department_id)` | `departments` | `(id)` | `RESTRICT` |
| `fk_users_roles` | `users` | `(role_id)` | `roles` | `(id)` | `RESTRICT` |
| `fk_user_sessions_users` | `user_sessions` | `(user_id)` | `users` | `(id)` | `CASCADE` |
| `fk_students_users` | `students` | `(id)` | `users` | `(id)` | `RESTRICT` |
| `fk_students_mentor` | `students` | `(mentor_faculty_id)`| `faculty` | `(id)` | `SET NULL` |
| `fk_faculty_users` | `faculty` | `(id)` | `users` | `(id)` | `RESTRICT` |
| `fk_academic_years_dept` | `academic_years` | `(department_id)` | `departments` | `(id)` | `RESTRICT` |
| `fk_semesters_academic_years`| `semesters` | `(academic_year_id)`| `academic_years` | `(id)` | `RESTRICT` |
| `fk_category_config_year`| `category_configurations`| `(academic_year_id)`| `academic_years` | `(id)` | `RESTRICT` |
| `fk_category_config_sem` | `category_configurations`| `(semester_id)` | `semesters` | `(id)` | `RESTRICT` |
| `fk_category_config_cat` | `category_configurations`| `(category_id)` | `categories` | `(id)` | `RESTRICT` |
| `fk_submissions_students`| `submissions` | `(student_id)` | `students` | `(id)` | `RESTRICT` |
| `fk_submissions_dept` | `submissions` | `(department_id)` | `departments` | `(id)` | `RESTRICT` |
| `fk_submissions_year` | `submissions` | `(academic_year_id)`| `academic_years` | `(id)` | `RESTRICT` |
| `fk_submissions_sem` | `submissions` | `(semester_id)` | `semesters` | `(id)` | `RESTRICT` |
| `fk_submissions_cat` | `submissions` | `(category_id)` | `categories` | `(id)` | `RESTRICT` |
| `fk_submissions_approver`| `submissions` | `(approved_by)` | `users` | `(id)` | `RESTRICT` |
| `fk_submission_docs_sub` | `submission_documents` | `(submission_id)` | `submissions` | `(id)` | `RESTRICT` |
| `fk_submission_docs_doc` | `submission_documents` | `(document_id)` | `documents` | `(id)` | `RESTRICT` |
| `fk_reviews_submissions` | `reviews` | `(submission_id)` | `submissions` | `(id)` | `RESTRICT` |
| `fk_reviews_reviewers` | `reviews` | `(reviewer_id)` | `users` | `(id)` | `RESTRICT` |
| `fk_notifications_users` | `notifications` | `(user_id)` | `users` | `(id)` | `CASCADE` |
| `fk_audit_logs_actors` | `audit_logs` | `(actor_id)` | `users` | `(id)` | `SET NULL` |

---

## 21. Index Recommendations (OLTP)

```sql
-- 1. Submissions Operational Indexes
-- Fast lookup for student dashboard (my submissions)
CREATE INDEX ix_submissions_student_created 
ON cddp_core.submissions (student_id, created_at DESC);

-- Faculty verification queue index: pending submissions per department/category
CREATE INDEX ix_submissions_verification_queue 
ON cddp_core.submissions (department_id, academic_year_id, semester_id, category_id) 
WHERE status = 'PENDING_REVIEW';

-- ETL extraction index: fast extraction of newly approved records
CREATE INDEX ix_submissions_approved_sync 
ON cddp_core.submissions (approved_at, department_id) 
WHERE status = 'APPROVED';

-- GIN index on dynamic category JSONB metadata values
CREATE INDEX gin_submissions_metadata_values 
ON cddp_core.submissions USING GIN (metadata_values jsonb_path_ops);

-- 2. Evidence Documents Indexes
-- Quick attachment resolution during submission loads
CREATE INDEX ix_submission_documents_sub_id 
ON cddp_core.submission_documents (submission_id);

-- Document SHA-256 index for rapid duplicate upload detection
CREATE INDEX ix_documents_sha256 
ON cddp_core.documents (sha256_hash);

-- 3. Review and Verification History Indexes
CREATE INDEX ix_reviews_submission_id 
ON cddp_core.reviews (submission_id, reviewed_at DESC);

-- 4. Notification Lookups
-- Unread notification counter badge for top navigation bar
CREATE INDEX ix_notifications_user_unread 
ON cddp_core.notifications (user_id, created_at DESC) 
WHERE is_read = FALSE;

-- 5. Audit Trail Time-Series Indexes
CREATE INDEX ix_audit_logs_actor_created 
ON cddp_core.audit_logs (actor_id, created_at DESC);

CREATE INDEX ix_audit_logs_entity_lookup 
ON cddp_core.audit_logs (entity_name, entity_id, created_at DESC);
```

---

## 22. Security-Sensitive Columns Catalog

The CDDP database enforces specific cryptographic, masking, and logging safeguards on high-risk columns:

| Table | Column | Risk Classification | Protection / Handling Mechanism |
|---|---|---|---|
| `users` | `password_hash` | **Critical (Credential)** | Salted Argon2id / bcrypt (cost 12). Excluded from API serialization models. Never logged in audit snapshots. |
| `user_sessions` | `refresh_token_hash`| **Critical (Credential)** | SHA-256 one-way digest. Raw token is never stored in PostgreSQL. Revoked immediately on logout. |
| `users` | `phone_number` | **High (PII)** | Accessible only to account owner and authorized department administrators. |
| `students` | `cgpa` | **Medium (Academic PII)** | Accessible to student and assigned mentors/HOD. Excluded from general student directory APIs. |
| `documents` | `storage_key` | **High (Object Reference)**| Never exposed directly to client UI. Presigned temporary URLs (TTL 900s) generated on demand. |
| `audit_logs` | `ip_address` | **Medium (Network PII)** | Anonymized / subnet-masked where statutory privacy mandates require. |

---

## 23. Object-Storage Metadata Design

Binary proof files (certificates, publication offprints, offer letters) are physically stored in private MinIO/AWS S3 object storage rather than PostgreSQL blobs. The database persists structured metadata to manage document lifecycles:

```
Bucket: cddp-proof-documents (Private, SSE-S3 encrypted)
Storage Key Hierarchy:
documents/{academic_year}/{semester}/{category_code}/{submission_uuid}_{sha256_prefix8}_{sanitized_filename}
Example:
documents/2026-2027/ODD/RESEARCH_PAPERS/e7a2b91f-0b44-48f8-b3d5-21d7b1a0e101_8f94c21b_ieee_paper.pdf
```

### 23.1 Ingestion & Integrity Workflow
1. **Pre-Upload Verification:** Client uploads binary to FastAPI backend endpoint.
2. **Streaming Inspection:** Backend inspects file headers using magic-byte inspection (`application/pdf`, `image/png`, `image/jpeg`).
3. **Payload Digesting:** In-memory streaming computes SHA-256 digest and validates file size ($\le 10$ MB).
4. **Direct Stream to S3:** Backend streams file directly to MinIO/S3 using the deterministic storage key.
5. **Metadata Persistence:** `cddp_core.documents` record is created inside an atomic transaction with `cddp_core.submission_documents`.
6. **Malware Scanning Hook:** Asynchronous background worker scans uploaded file and updates `scan_status` from `PENDING` to `CLEAN`. Files failing scan are quarantined in storage and marked `INFECTED`.

---

## 24. Academic-Year Data Model

The Academic-Year subsystem guarantees strict lifecycle segregation:

```
[DRAFT] --------(HOD Activates)--------> [ACTIVE] --------(HOD Rollover)--------> [ARCHIVED]
(Setup Year,                              (Open Submissions,                      (Permanent Read-Only,
 Configure Semesters &                     Active Verification,                    Immutable Historical
 Categories)                               Single Active Year per Dept)            Record Ledger)
```

### 24.1 Enforcing Single Active Academic Year at Database Level
To prevent operational overlap, a partial unique index enforces that a department can never possess more than one active academic session:

```sql
CREATE UNIQUE INDEX uq_department_active_academic_year 
ON cddp_core.academic_years (department_id) 
WHERE status = 'ACTIVE';
```

### 24.2 Immutability of Archived Academic Years
A PostgreSQL trigger function prevents operational mutation of records scoped to archived years:

```sql
CREATE OR REPLACE FUNCTION cddp_core.prevent_archived_year_modification()
RETURNS TRIGGER AS $$
DECLARE
    v_year_status VARCHAR(16);
BEGIN
    SELECT status INTO v_year_status
    FROM cddp_core.academic_years
    WHERE id = NEW.academic_year_id;

    IF v_year_status = 'ARCHIVED' THEN
        RAISE EXCEPTION 'Operation prohibited: Academic Year % is ARCHIVED and permanently read-only.', NEW.academic_year_id
            USING ERRCODE = '23514'; -- check_violation
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_submissions_check_year_active
BEFORE INSERT OR UPDATE ON cddp_core.submissions
FOR EACH ROW EXECUTE FUNCTION cddp_core.prevent_archived_year_modification();
```

### 24.3 Academic Year Rollover Execution
When the HOD triggers "Create Next Academic Year" (e.g., transitioning from `2026-2027` to `2027-2028`):
1. The transaction updates `2026-2027` status to `ARCHIVED` and sets `archived_at = CURRENT_TIMESTAMP`.
2. Instantiates `2027-2028` with status `ACTIVE`.
3. Creates Odd Semester (`ODD`, status `ACTIVE`) and Even Semester (`EVEN`, status `UPCOMING`) under `2027-2028`.
4. Clones active category configurations from `2026-2027` into `2027-2028` in `cddp_core.category_configurations`.
5. **Zero Records Copied:** Submissions, documents, reviews, and student claims belonging to `2026-2027` are untouched. Submissions under `2027-2028` start at exactly 0.

---

## 25. Semester Data Model

Every academic year contains exactly two child semester entities:

```
Academic Year: 2027-2028
├── Odd Semester  (July - December) -> [ACTIVE / CLOSED]
└── Even Semester (January - June)   -> [UPCOMING / ACTIVE / CLOSED]
```

* **Constraints:**
  * `UNIQUE (academic_year_id, semester_type)` ensures each year has at most one `ODD` and one `EVEN` record.
  * Status transitions follow: `UPCOMING` $\rightarrow$ `ACTIVE` $\rightarrow$ `CLOSED`.
  * Submissions can only be created when the target semester's status is `ACTIVE`.

---

## 26. Category Data Model

The platform ships with 14 out-of-the-box categories, each configured with a dynamic JSON Schema stored in `categories.metadata_schema`:

1. `RESEARCH_PAPERS`: Research Papers (Journals / Conferences)
2. `PATENTS`: Patents (Filed / Published / Granted)
3. `CAPSTONE_PROJECTS`: Capstone & Research Projects
4. `INTERNSHIPS`: Student Internships
5. `PLACEMENTS`: Placement Offers & Campus Drives
6. `DEPARTMENT_EVENTS`: Departmental Events (Organized / Hosted)
7. `WORKSHOPS_SEMINARS`: Workshops & Seminars Attended/Conducted
8. `SPORTS_ATHLETICS`: Sports & Athletic Achievements
9. `HACKATHONS_COMPETITIONS`: Hackathons & Coding Competitions
10. `STUDENT_ACHIEVEMENTS`: Student Academic & Extracurricular Achievements
11. `FACULTY_DEVELOPMENT`: Faculty Development Programs & Honors
12. `CONFERENCES_KEYNOTES`: Conferences Attended / Keynote Talks
13. `CERTIFICATIONS`: Professional Certifications (NPTEL, AWS, Coursera)
14. `DEPARTMENT_MOUS`: Departmental MoUs & Collaborations

### 26.1 Category Configuration Schema Example
Example JSON schema for `RESEARCH_PAPERS` stored in `categories.metadata_schema`:

```json
{
  "type": "object",
  "required": ["journal_name", "indexing_type", "publication_date"],
  "properties": {
    "journal_name": { "type": "string", "minLength": 3 },
    "issn_isbn": { "type": "string" },
    "doi": { "type": "string" },
    "indexing_type": { 
      "type": "string", 
      "enum": ["SCI", "SCIE", "Scopus", "UGC_CARE", "Peer_Reviewed", "Other"] 
    },
    "impact_factor": { "type": "number", "minimum": 0 },
    "publication_date": { "type": "string", "format": "date" },
    "authors": { "type": "array", "items": { "type": "string" } }
  }
}
```

---

## 27. Submission State Model & Immutability

The verification lifecycle is governed by an explicit Finite State Machine (FSM):

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Student initiates draft
    DRAFT --> PENDING_REVIEW: Student attaches proof & clicks Submit
    DRAFT --> [*]: Student discards draft

    state PENDING_REVIEW {
        description: Queued in Faculty Verification Queue
    }

    PENDING_REVIEW --> APPROVED: Faculty/HOD approves claim
    PENDING_REVIEW --> REJECTED: Faculty/HOD rejects claim (Reason >= 10 chars)

    state APPROVED {
        description: Record LOCKED & Immutable. Feeds Analytics ETL.
    }

    state REJECTED {
        description: Unlocked for student revision & resubmission
    }

    REJECTED --> PENDING_REVIEW: Student amends metadata/proof & resubmits
    APPROVED --> REJECTED: HOD Administrative Override (Requires Audit Log)
```

### 27.1 Database Enforcement of Approved Immutability
To protect verified accreditation records from unauthorized alteration, a database trigger enforces that `APPROVED` submissions cannot have their academic payload modified:

```sql
CREATE OR REPLACE FUNCTION cddp_core.protect_approved_submissions()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.status = 'APPROVED' AND NEW.status = 'APPROVED' THEN
        -- Prevent modification of title, category, academic year, semester, or metadata
        IF (NEW.title != OLD.title OR 
            NEW.metadata_values != OLD.metadata_values OR 
            NEW.category_id != OLD.category_id OR
            NEW.student_id != OLD.student_id) THEN
            RAISE EXCEPTION 'Approved submission % is locked and immutable. Unauthorized modification rejected.', OLD.id
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_protect_approved_submissions
BEFORE UPDATE ON cddp_core.submissions
FOR EACH ROW EXECUTE FUNCTION cddp_core.protect_approved_submissions();
```

---

## 28. Review & Verification Model

1. **Reviewer Authorization:** Only users with `ROLE_FACULTY` or `ROLE_HOD` can create entries in `cddp_core.reviews`.
2. **Mandatory Feedback:** PostgreSQL check constraints enforce that any `REJECTED` decision contains an explanatory narrative of at least 10 non-whitespace characters.
3. **State Synchronization:** In a single atomic transaction:
   * A new row is inserted into `cddp_core.reviews`.
   * The target `submissions` row is updated (`status`, `approved_at`/`rejected_at`, `approved_by`/`rejected_by`, `rejection_reason`).
   * A notification row is inserted into `cddp_core.notifications` alerting the student.
   * An append-only audit log row is written to `cddp_core.audit_logs`.

---

## 29. Audit-Log Model & Tamper Prevention

The `cddp_core.audit_logs` table represents an immutable legal record of departmental activity.

### 29.1 PostgreSQL Trigger Blocking UPDATE and DELETE
```sql
CREATE OR REPLACE FUNCTION cddp_core.prevent_audit_tampering()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Access Denied: cddp_core.audit_logs is an immutable append-only ledger. UPDATE and DELETE operations are prohibited.'
        USING ERRCODE = '42501'; -- insufficient_privilege
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_audit_logs_immutable
BEFORE UPDATE OR DELETE ON cddp_core.audit_logs
FOR EACH ROW EXECUTE FUNCTION cddp_core.prevent_audit_tampering();
```

In addition, the database DDL executes:
```sql
REVOKE UPDATE, DELETE, TRUNCATE ON cddp_core.audit_logs FROM cddp_app_user, cddp_etl_worker, public;
```

---

## 30. Notification Model

The in-app notification engine communicates verification milestones to users:
* **Event Dispatch:** Triggers on `SUBMISSION_SUBMITTED` (alerts faculty queue), `SUBMISSION_APPROVED` (alerts student), `SUBMISSION_REJECTED` (alerts student with rejection reason), and `YEAR_ROLLOVER` (alerts all departmental faculty).
* **Delivery Lifecycle:** Rows are inserted with `is_read = FALSE`. The user interface polls or subscribes to unread counts via indexed lookup on `(user_id, created_at DESC) WHERE is_read = FALSE`.

---

## 31. ETL Metadata Model

To ensure transparency and operational monitoring of the batch sync from `cddp_core` to `cddp_analytics`, the pipeline logs each batch run to `cddp_analytics.etl_pipeline_runs`:

### 31.1 `cddp_analytics.etl_pipeline_runs`
* **Purpose:** Tracks execution status, batch IDs, processed row counts, and error logs for data engineering jobs.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `BIGSERIAL` | No | - | Yes | - | Yes | - | Surrogate pipeline run ID |
| `batch_id` | `UUID` | No | `gen_random_uuid()` | - | - | Yes | - | Unique execution batch identifier |
| `pipeline_name` | `VARCHAR(64)` | No | `'DAILY_OLAP_SYNC'` | - | - | - | - | Identifier of ETL process |
| `trigger_type` | `VARCHAR(16)` | No | `'SCHEDULED'` | - | - | - | `trigger_type IN ('SCHEDULED', 'MANUAL', 'ON_DEMAND')` | Invocation trigger mechanism |
| `status` | `VARCHAR(16)` | No | `'RUNNING'` | - | - | - | `status IN ('RUNNING', 'SUCCESS', 'FAILED', 'PARTIAL')` | Pipeline execution state |
| `records_extracted` | `INT` | No | `0` | - | - | - | `records_extracted >= 0` | Total approved records pulled from OLTP |
| `records_loaded` | `INT` | No | `0` | - | - | - | `records_loaded >= 0` | Total records upserted into fact tables |
| `records_quarantined`| `INT` | No | `0` | - | - | - | `records_quarantined >= 0` | Total anomalies routed to quarantine |
| `started_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Execution start timestamp |
| `completed_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Execution completion timestamp |
| `error_log` | `TEXT` | Yes | `NULL` | - | - | - | - | Stack trace or exception narrative |

---

## 32. Data-Quality Quarantine Model

Records extracted from `cddp_core` that fail validation checks are quarantined in `cddp_analytics.data_quality_issues`. Quarantined records are isolated from the star-schema reporting tables to prevent metric contamination.

### 32.1 `cddp_analytics.data_quality_issues`
* **Purpose:** Quarantine ledger isolating malformed, out-of-range, or unreferenced transactional records.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `id` | `BIGSERIAL` | No | - | Yes | - | Yes | - | Surrogate quarantine issue identifier |
| `batch_id` | `UUID` | No | - | - | - | - | - | Correlation ID from `etl_pipeline_runs` |
| `source_table` | `VARCHAR(64)` | No | `'submissions'` | - | - | - | - | Originating OLTP source table |
| `source_record_id` | `UUID` | No | - | - | - | - | - | Primary key UUID of offending OLTP row |
| `rule_code` | `VARCHAR(32)` | No | - | - | - | - | - | Standard DQ rule token (e.g., `DQ-VAL-001`)|
| `rule_name` | `VARCHAR(128)` | No | - | - | - | - | - | Human-readable validation description |
| `severity` | `VARCHAR(16)` | No | `'ERROR'` | - | - | - | `severity IN ('WARNING', 'ERROR', 'CRITICAL')` | Severity classification |
| `failure_reason` | `TEXT` | No | - | - | - | - | - | Explicit reason for quarantine rejection |
| `raw_payload` | `JSONB` | No | - | - | - | - | - | Complete JSON serialized record snapshot |
| `resolution_status`| `VARCHAR(16)` | No | `'OPEN'` | - | - | - | `resolution_status IN ('OPEN', 'INVESTIGATING', 'RESOLVED', 'IGNORED')` | Remediation workflow status |
| `detected_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP`| - | - | - | - | Timestamp when anomaly was flagged |
| `resolved_at` | `TIMESTAMPTZ` | Yes | `NULL` | - | - | - | - | Timestamp when issue was remediated |

### 32.2 Data Quality Rule Catalog
1. `DQ-NULL-STUDENT`: Missing or unresolved student foreign key.
2. `DQ-NULL-CATEGORY`: Missing or disabled category classification.
3. `DQ-DATE-RANGE`: Event or publication date occurs in the future or precedes enrollment.
4. `DQ-NUM-CTC`: Placement CTC is null, zero, or exceeds sanity ceiling ($> 150$ LPA).
5. `DQ-NUM-GPA`: Student GPA outside $[0.00, 10.00]$ range.
6. `DQ-DUP-SUBMIT`: Duplicate submission detected for same student, category, and date.
7. `DQ-UNVERIFIED`: Attempted ETL extraction of non-approved submission (`status != 'APPROVED'`).

---

## 33. Analytics Star Schema Architecture

The reporting warehouse schema (`cddp_analytics`) implements a Kimball-style dimensional model:

```mermaid
erDiagram
    FACT_SUBMISSIONS }o--|| DIM_STUDENT : "references"
    FACT_SUBMISSIONS }o--|| DIM_FACULTY : "verified_by"
    FACT_SUBMISSIONS }o--|| DIM_DEPARTMENT : "belongs_to"
    FACT_SUBMISSIONS }o--|| DIM_ACADEMIC_YEAR : "occurs_in"
    FACT_SUBMISSIONS }o--|| DIM_SEMESTER : "during"
    FACT_SUBMISSIONS }o--|| DIM_CATEGORY : "categorized_as"
    FACT_SUBMISSIONS }o--|| DIM_DATE : "verified_on"

    FACT_RESEARCH }o--|| DIM_FACULTY : "authored_by"
    FACT_RESEARCH }o--|| DIM_DEPARTMENT : "department"
    FACT_RESEARCH }o--|| DIM_ACADEMIC_YEAR : "published_in"
    FACT_RESEARCH }o--|| DIM_DATE : "publication_date"

    FACT_PLACEMENTS }o--|| DIM_STUDENT : "offered_to"
    FACT_PLACEMENTS }o--|| DIM_DEPARTMENT : "department"
    FACT_PLACEMENTS }o--|| DIM_ACADEMIC_YEAR : "placed_in"
    FACT_PLACEMENTS }o--|| DIM_DATE : "offer_date"

    FACT_STUDENT_ACHIEVEMENTS }o--|| DIM_STUDENT : "awarded_to"
    FACT_STUDENT_ACHIEVEMENTS }o--|| DIM_CATEGORY : "competition_type"
    FACT_STUDENT_ACHIEVEMENTS }o--|| DIM_ACADEMIC_YEAR : "won_in"
    FACT_STUDENT_ACHIEVEMENTS }o--|| DIM_DATE : "event_date"
```

---

## 34. Detailed Dimension Tables (`cddp_analytics`)

### 34.1 `cddp_analytics.dim_student`
* **Purpose:** Conformed student dimension supporting historical tracking (SCD Type 2).

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `student_key` | `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `student_id` | `UUID` | No | - | - | - | - | - | Natural OLTP student UUID |
| `roll_number` | `VARCHAR(32)` | No | - | - | - | - | - | Official student roll number |
| `full_name` | `VARCHAR(128)` | No | - | - | - | - | - | Student legal name |
| `batch_year` | `VARCHAR(9)` | No | - | - | - | - | - | Academic cohort (e.g., `2024-2028`) |
| `degree_program`| `VARCHAR(64)` | No | - | - | - | - | - | Enrolled program |
| `admission_year`| `INT` | No | - | - | - | - | - | Year of collegiate enrollment |
| `is_current` | `BOOLEAN` | No | `TRUE` | - | - | - | - | SCD Type 2 active record indicator |
| `effective_date`| `DATE` | No | - | - | - | - | - | SCD Type 2 row validity start |
| `expiry_date` | `DATE` | Yes | `NULL` | - | - | - | - | SCD Type 2 row validity end |

---

### 34.2 `cddp_analytics.dim_faculty`
* **Purpose:** Conformed faculty dimension (SCD Type 2 for designation changes).

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `faculty_key` | `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `faculty_id` | `UUID` | No | - | - | - | - | - | Natural OLTP faculty UUID |
| `employee_id` | `VARCHAR(32)` | No | - | - | - | - | - | Departmental employee number |
| `full_name` | `VARCHAR(128)` | No | - | - | - | - | - | Faculty legal name |
| `designation` | `VARCHAR(64)` | No | - | - | - | - | - | Staff rank (e.g., `Associate Professor`)|
| `specialization`| `VARCHAR(128)`| Yes | `NULL` | - | - | - | - | Core technical expertise |
| `qualification` | `VARCHAR(64)` | No | - | - | - | - | - | Highest terminal degree |
| `is_current` | `BOOLEAN` | No | `TRUE` | - | - | - | - | SCD Type 2 active record indicator |
| `effective_date`| `DATE` | No | - | - | - | - | - | SCD Type 2 validity start |
| `expiry_date` | `DATE` | Yes | `NULL` | - | - | - | - | SCD Type 2 validity end |

---

### 34.3 `cddp_analytics.dim_department`
* **Purpose:** Conformed departmental organizational dimension (SCD Type 1).

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `department_key`| `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `department_id` | `UUID` | No | - | - | - | Yes | - | Natural OLTP department UUID |
| `department_code`|`VARCHAR(16)` | No | - | - | - | - | - | Acronym (e.g., `COMP_ENG`) |
| `department_name`|`VARCHAR(128)`| No | - | - | - | - | - | Department title |

---

### 34.4 `cddp_analytics.dim_academic_year`
* **Purpose:** Conformed academic calendar year dimension.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `year_key` | `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `academic_year_id`|`UUID`| No | - | - | - | Yes | - | Natural OLTP academic year UUID |
| `year_name` | `VARCHAR(9)` | No | - | - | - | - | - | Label (e.g., `2026-2027`) |
| `start_calendar_year`| `INT`| No| - | - | - | - | - | Starting calendar year (e.g., `2026`) |
| `end_calendar_year` | `INT` | No| - | - | - | - | - | Ending calendar year (e.g., `2027`) |
| `status` | `VARCHAR(16)` | No | - | - | - | - | - | Status snapshot at ETL time |

---

### 34.5 `cddp_analytics.dim_semester`
* **Purpose:** Conformed semester classification dimension.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `semester_key` | `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `semester_id` | `UUID` | No | - | - | - | Yes | - | Natural OLTP semester UUID |
| `semester_type` | `VARCHAR(8)` | No | - | - | - | - | `semester_type IN ('ODD', 'EVEN')` | Type token |
| `semester_name` | `VARCHAR(32)` | No | - | - | - | - | - | Display label (e.g., `Odd Semester`) |

---

### 34.6 `cddp_analytics.dim_category`
* **Purpose:** Conformed achievement category dimension.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `category_key` | `INT` | No | `IDENTITY` | Yes | - | Yes | - | Surrogate integer primary key |
| `category_id` | `UUID` | No | - | - | - | Yes | - | Natural OLTP category UUID |
| `category_code` | `VARCHAR(32)` | No | - | - | - | - | - | Machine code (e.g., `INTERNSHIPS`) |
| `category_name` | `VARCHAR(128)` | No | - | - | - | - | - | Category title |
| `domain` | `VARCHAR(32)` | No | - | - | - | - | - | Domain group (e.g., `CAREER`) |

---

### 34.7 `cddp_analytics.dim_date`
* **Purpose:** Time dimension supporting daily, monthly, quarterly, and annual aggregation.

| Column | Data Type | Nullable | Default | PK | FK | Unique | Check | Description |
|---|---|---|---|---|---|---|---|---|
| `date_key` | `INT` | No | - | Yes | - | Yes | - | Smart integer key in `YYYYMMDD` format |
| `calendar_date` | `DATE` | No | - | - | - | Yes | - | Real date value |
| `calendar_year` | `INT` | No | - | - | - | - | - | Calendar year (e.g., `2026`) |
| `calendar_month`| `INT` | No | - | - | - | - | `calendar_month BETWEEN 1 AND 12` | Month index (1 - 12) |
| `month_name` | `VARCHAR(16)` | No | - | - | - | - | - | Month name (e.g., `October`) |
| `calendar_quarter`| `VARCHAR(2)`| No | - | - | - | - | `calendar_quarter IN ('Q1', 'Q2', 'Q3', 'Q4')`| Quarter designation |
| `day_of_week` | `VARCHAR(16)` | No | - | - | - | - | - | Day name (e.g., `Wednesday`) |
| `is_weekend` | `BOOLEAN` | No | - | - | - | - | - | Weekend indicator |

---

## 35. Detailed Fact Tables (`cddp_analytics`)

### 35.1 `cddp_analytics.fact_submissions`
* **Grain:** *One approved student submission for one category, semester, and academic year.*

| Column | Data Type | Nullable | Default | PK | FK | Unique | Description |
|---|---|---|---|---|---|---|---|
| `fact_id` | `BIGINT` | No | `IDENTITY` | Yes | - | Yes | Surrogate fact identifier |
| `submission_id` | `UUID` | No | - | - | - | Yes | Natural OLTP submission UUID (idempotency key) |
| `student_key` | `INT` | No | - | - | `dim_student(student_key)` | - | Foreign key to student dimension |
| `faculty_key` | `INT` | No | - | - | `dim_faculty(faculty_key)` | - | Foreign key to verifying faculty |
| `department_key` | `INT` | No | - | - | `dim_department(department_key)` | - | Foreign key to department |
| `year_key` | `INT` | No | - | - | `dim_academic_year(year_key)` | - | Foreign key to academic year |
| `semester_key` | `INT` | No | - | - | `dim_semester(semester_key)` | - | Foreign key to semester |
| `category_key` | `INT` | No | - | - | `dim_category(category_key)` | - | Foreign key to category |
| `verified_date_key`| `INT` | No | - | - | `dim_date(date_key)` | - | Foreign key to verification date |
| `submission_count`| `INT` | No | `1` | - | - | - | Additive fact count metric (always 1) |
| `review_duration_days`|`NUMERIC(6,2)`| No | `0` | - | - | - | Days between submission and verification |
| `proof_documents_count`|`INT` | No | `1` | - | - | - | Number of attached proof files |
| `loaded_at` | `TIMESTAMPTZ`| No | `CURRENT_TIMESTAMP`| - | - | - | Timestamp when row was inserted/updated |

---

### 35.2 `cddp_analytics.fact_research`
* **Grain:** *One approved research paper, patent publication, or journal article.*

| Column | Data Type | Nullable | Default | PK | FK | Unique | Description |
|---|---|---|---|---|---|---|---|
| `fact_id` | `BIGINT` | No | `IDENTITY` | Yes | - | Yes | Surrogate fact identifier |
| `submission_id` | `UUID` | No | - | - | - | Yes | Natural OLTP submission UUID |
| `author_student_key`|`INT` | Yes| `NULL` | - | `dim_student(student_key)` | - | Student author if applicable |
| `author_faculty_key`|`INT` | Yes| `NULL` | - | `dim_faculty(faculty_key)` | - | Faculty guide/author |
| `department_key` | `INT` | No | - | - | `dim_department(department_key)`| - | Department dimension reference |
| `year_key` | `INT` | No | - | - | `dim_academic_year(year_key)`| - | Academic year dimension reference |
| `publication_date_key`|`INT`| No | - | - | `dim_date(date_key)` | - | Publication date dimension reference |
| `research_type` | `VARCHAR(32)`| No | - | - | - | - | `JOURNAL`, `CONFERENCE`, `PATENT` |
| `indexing_tier` | `VARCHAR(32)`| No | - | - | - | - | `SCI`, `SCIE`, `SCOPUS`, `UGC_CARE`, `OTHER` |
| `impact_factor` | `NUMERIC(6,3)`| No | `0.000` | - | - | - | Journal impact factor score |
| `citation_count`| `INT` | No | `0` | - | - | - | Citations count if provided |
| `is_international`|`BOOLEAN` | No | `FALSE`| - | - | - | International publication flag |
| `loaded_at` | `TIMESTAMPTZ`| No | `CURRENT_TIMESTAMP`| - | - | - | ETL load timestamp |

---

### 35.3 `cddp_analytics.fact_placements`
* **Grain:** *One approved placement offer or student corporate internship.*

| Column | Data Type | Nullable | Default | PK | FK | Unique | Description |
|---|---|---|---|---|---|---|---|
| `fact_id` | `BIGINT` | No | `IDENTITY` | Yes | - | Yes | Surrogate fact identifier |
| `submission_id` | `UUID` | No | - | - | - | Yes | Natural OLTP submission UUID |
| `student_key` | `INT` | No | - | - | `dim_student(student_key)` | - | Hired student dimension |
| `department_key` | `INT` | No | - | - | `dim_department(department_key)`| - | Student department |
| `year_key` | `INT` | No | - | - | `dim_academic_year(year_key)`| - | Academic placement cycle |
| `offer_date_key` | `INT` | No | - | - | `dim_date(date_key)` | - | Date offer letter was issued |
| `offer_type` | `VARCHAR(16)`| No | - | - | - | - | `FULL_TIME`, `INTERNSHIP`, `PPO` |
| `company_tier` | `VARCHAR(16)`| No | `'STANDARD'`| - | - | - | `DREAM`, `SUPER_DREAM`, `STANDARD` |
| `ctc_lpa` | `NUMERIC(6,2)`| Yes| `NULL` | - | - | - | Annual CTC in Lakhs Per Annum |
| `stipend_monthly`| `NUMERIC(8,2)`| Yes| `NULL` | - | - | - | Monthly internship stipend in INR |
| `loaded_at` | `TIMESTAMPTZ`| No | `CURRENT_TIMESTAMP`| - | - | - | ETL load timestamp |

---

### 35.4 `cddp_analytics.fact_student_achievements`
* **Grain:** *One approved competitive achievement, hackathon award, sports medal, or certification.*

| Column | Data Type | Nullable | Default | PK | FK | Unique | Description |
|---|---|---|---|---|---|---|---|
| `fact_id` | `BIGINT` | No | `IDENTITY` | Yes | - | Yes | Surrogate fact identifier |
| `submission_id` | `UUID` | No | - | - | - | Yes | Natural OLTP submission UUID |
| `student_key` | `INT` | No | - | - | `dim_student(student_key)` | - | Recipient student dimension |
| `department_key` | `INT` | No | - | - | `dim_department(department_key)`| - | Department dimension |
| `year_key` | `INT` | No | - | - | `dim_academic_year(year_key)`| - | Academic year |
| `category_key` | `INT` | No | - | - | `dim_category(category_key)` | - | Category dimension |
| `event_date_key` | `INT` | No | - | - | `dim_date(date_key)` | - | Date event occurred |
| `achievement_level`|`VARCHAR(16)`| No | `'COLLEGE'`| - | - | - | `COLLEGE`, `STATE`, `NATIONAL`, `INTERNATIONAL` |
| `award_position` | `VARCHAR(16)`| No | `'PARTICIPATION'`| - | - | - | `FIRST`, `SECOND`, `THIRD`, `FINALIST`, `PARTICIPATION`|
| `points_earned` | `INT` | No | `10` | - | - | - | Accreditation metric points assigned |
| `loaded_at` | `TIMESTAMPTZ`| No | `CURRENT_TIMESTAMP`| - | - | - | ETL load timestamp |

---

## 36. Slowly Changing Dimension (SCD) Strategy

Dimension tables manage historical attribute evolution using distinct SCD strategies:

1. **SCD Type 1 (Overwrite In-Place):**
   * Applied to corrected clerical attributes and organizational codes:
     * `dim_department`: Department titles, codes.
     * `dim_category`: Category names, display labels, descriptions.
     * `dim_academic_year`: Date boundaries, status changes.
   * *Mechanism:* Existing dimensional row is updated directly via `UPDATE ... SET attribute = :new_value`.
2. **SCD Type 2 (Historical Versioning with Effective Ranges):**
   * Applied to student and faculty profiles where historical state must be preserved for retroactive accreditation reporting:
     * `dim_student`: Changes in degree program, batch reclassification, mentor reassignment.
     * `dim_faculty`: Academic promotions (e.g., Assistant Professor $\rightarrow$ Associate Professor $\rightarrow$ Professor), departmental roles (e.g., Faculty Coordinator $\rightarrow$ HOD).
   * *Mechanism:*
     1. Locate existing current row where `is_current = TRUE`.
     2. Update existing row: `SET is_current = FALSE, expiry_date = :effective_date - 1`.
     3. Insert new row with new attributes: `is_current = TRUE, effective_date = :effective_date, expiry_date = NULL`.
     4. Existing historical fact table rows retain foreign keys pointing to the historical `student_key` or `faculty_key`, guaranteeing exact point-in-time accreditation metrics.

---

## 37. ETL Source-to-Target Mappings

The ETL process runs on a scheduled cron worker (or manual HOD trigger) via Python, SQLAlchemy, and Pandas:

```
[cddp_core.submissions] (status = 'APPROVED')
         |
         v
[Extraction Filter] ---> Extract rows where approved_at > last_successful_batch_timestamp
         |
         v
[Data Quality Engine]
   ├── Valid?  No  ---> Insert anomaly into cddp_analytics.data_quality_issues
   └── Valid?  Yes ---> Route to Dimensional Transformer
         |
         v
[Surrogate Key Lookup]
   - Map student_id        -> dim_student.student_key (WHERE is_current = TRUE)
   - Map reviewer_id       -> dim_faculty.faculty_key (WHERE is_current = TRUE)
   - Map category_id       -> dim_category.category_key
   - Map academic_year_id  -> dim_academic_year.year_key
   - Map semester_id       -> dim_semester.semester_key
   - Map approved_at       -> dim_date.date_key (format YYYYMMDD)
         |
         v
[Idempotent Fact Loading (UPSERT)]
   - INSERT INTO cddp_analytics.fact_submissions (...)
     ON CONFLICT (submission_id) DO UPDATE SET ...
```

### 37.1 Source-to-Target Mapping Specification

| Target Fact Table | Target Column | Source OLTP Table | Source OLTP Column / Transformation Expression |
|---|---|---|---|
| `fact_submissions` | `submission_id` | `submissions` | `submissions.id` |
| `fact_submissions` | `student_key` | `submissions` / `dim_student` | Lookup `student_key` from `dim_student` where `student_id = submissions.student_id AND is_current = TRUE` |
| `fact_submissions` | `faculty_key` | `submissions` / `dim_faculty` | Lookup `faculty_key` from `dim_faculty` where `faculty_id = submissions.approved_by AND is_current = TRUE` |
| `fact_submissions` | `year_key` | `submissions` / `dim_academic_year` | Lookup `year_key` from `dim_academic_year` where `academic_year_id = submissions.academic_year_id` |
| `fact_submissions` | `semester_key`| `submissions` / `dim_semester` | Lookup `semester_key` from `dim_semester` where `semester_id = submissions.semester_id` |
| `fact_submissions` | `category_key`| `submissions` / `dim_category` | Lookup `category_key` from `dim_category` where `category_id = submissions.category_id` |
| `fact_submissions` | `verified_date_key`| `submissions` | `to_char(submissions.approved_at, 'YYYYMMDD')::INT` |
| `fact_submissions` | `review_duration_days`| `submissions` | `round(EXTRACT(EPOCH FROM (submissions.approved_at - submissions.submitted_at)) / 86400.0, 2)` |
| `fact_submissions` | `proof_documents_count`| `submission_documents` | `count(document_id) WHERE submission_id = submissions.id AND is_active = TRUE` |
| `fact_research` | `indexing_tier`| `submissions` | `upper(trim(submissions.metadata_values->>'indexing_type'))` |
| `fact_research` | `impact_factor`| `submissions` | `coalesce((submissions.metadata_values->>'impact_factor')::numeric, 0.000)` |
| `fact_placements` | `ctc_lpa` | `submissions` | `(submissions.metadata_values->>'ctc_lpa')::numeric` |
| `fact_placements` | `company_tier`| `submissions` | `CASE WHEN (submissions.metadata_values->>'ctc_lpa')::numeric >= 15.0 THEN 'SUPER_DREAM' WHEN (submissions.metadata_values->>'ctc_lpa')::numeric >= 8.0 THEN 'DREAM' ELSE 'STANDARD' END` |

---

## 38. Reporting Model & Aggregations

To guarantee sub-second rendering of executive dashboards without calculating aggregates over raw rows during user requests, the analytics schema provides pre-computed materialized views:

### 38.1 `cddp_analytics.mv_departmental_annual_summary`
Aggregates departmental totals partitioned by academic year and category:

```sql
CREATE MATERIALIZED VIEW cddp_analytics.mv_departmental_annual_summary AS
SELECT 
    y.year_name,
    d.department_code,
    c.category_name,
    c.domain,
    count(f.fact_id) AS total_approved_submissions,
    count(DISTINCT f.student_key) AS unique_participating_students,
    avg(f.review_duration_days) AS avg_verification_turnaround_days
FROM cddp_analytics.fact_submissions f
JOIN cddp_analytics.dim_academic_year y ON f.year_key = y.year_key
JOIN cddp_analytics.dim_department d ON f.department_key = d.department_key
JOIN cddp_analytics.dim_category c ON f.category_key = c.category_key
GROUP BY y.year_name, d.department_code, c.category_name, c.domain;

CREATE UNIQUE INDEX ux_mv_annual_summary ON cddp_analytics.mv_departmental_annual_summary (year_name, department_code, category_name);
```

---

## 39. Accreditation Reporting Model (NAAC / NBA / NIRF)

The dimensional data warehouse directly powers institutional compliance dossiers:

### 39.1 NAAC (National Assessment and Accreditation Council)
* **Criterion 3.1 & 3.4 (Research Publications & Awards):**
  * Sourced from `fact_research` joined with `dim_academic_year` and `dim_faculty`.
  * Computes total SCI/Scopus journal papers per faculty per assessment year.
* **Criterion 5.1 & 5.2 (Student Support & Placements):**
  * Sourced from `fact_placements` joined with `dim_student` and `dim_academic_year`.
  * Generates the statutory placement ratio:
    $$\text{Placement \%} = \frac{\text{Count of unique placed students}}{\text{Total graduating batch cohort}} \times 100$$
* **Criterion 5.3 (Student Sports & Cultural Achievements):**
  * Sourced from `fact_student_achievements` filtered by `achievement_level IN ('STATE', 'NATIONAL', 'INTERNATIONAL')`.

### 39.2 NBA (National Board of Accreditation)
* **Criterion 4 (Students’ Performance):**
  * Real-time metrics on internships, competitive coding awards, professional certifications (NPTEL).
* **Criterion 5 (Faculty Information & Contributions):**
  * Aggregated research publications, funded projects, patents granted, and FDP certifications.

### 39.3 NIRF (National Institutional Ranking Framework)
* **Graduation Outcome (GO):**
  * Median placement salary derived via `percentile_cont(0.5) WITHIN GROUP (ORDER BY ctc_lpa)` from `fact_placements`.
* **Research and Professional Practice (RPC):**
  * Total verified publications in Web of Science and Scopus indexed databases.

---

## 40. Database Backup & Recovery Strategy

1. **Physical Backup Strategy (Point-in-Time Recovery - PITR):**
   * Continuous Write-Ahead Log (WAL) archiving shipped to offsite S3-compatible cold storage bucket `cddp-db-backups/wal/`.
   * Base physical snapshot taken weekly using `pg_basebackup`.
   * Enables point-in-time recovery to any second within the rolling 30-day retention window.
2. **Logical Backup Strategy (Daily Dumps):**
   * Automated cron executing `pg_dump` every night at 02:00 UTC:
     ```bash
     pg_dump -Fc --schema=cddp_core --schema=cddp_analytics -f "/backups/cddp_$(date +%Y%m%d_%H%M%S).dump" cddp_production
     ```
   * Dumps are encrypted with AES-256 and retained locally for 7 days, with weekly snapshots archived for 5 years to meet statutory institutional compliance.
3. **Disaster Recovery (RTO / RPO Targets):**
   * **Recovery Point Objective (RPO):** $< 5\text{ minutes}$ (guaranteed by continuous WAL archiving).
   * **Recovery Time Objective (RTO):** $< 30\text{ minutes}$ (time to restore physical container and replay WAL logs).

---

## 41. Migration Strategy & Alembic Pipeline

Database versioning is managed strictly via **Alembic** (Python/SQLAlchemy migration framework):

### 41.1 Table Dependency & DDL Execution Order
To respect strict foreign-key dependencies, table creation and drop operations must execute in the following sequential order:

```
[Level 0: Base / Independent Masters]
  ├── cddp_core.departments
  ├── cddp_core.roles
  ├── cddp_core.permissions
  └── cddp_core.categories

[Level 1: Primary Authentication & Role Associations]
  ├── cddp_core.role_permissions  (FK -> roles, permissions)
  └── cddp_core.users             (FK -> departments, roles)

[Level 2: User Profiles, Sessions & Academic Structures]
  ├── cddp_core.user_sessions     (FK -> users)
  ├── cddp_core.faculty           (FK -> users)
  ├── cddp_core.academic_years    (FK -> departments, users)
  └── cddp_core.system_settings   (FK -> departments, users)

[Level 3: Dependent Profiles & Sub-Calendars]
  ├── cddp_core.students          (FK -> users, faculty)
  ├── cddp_core.semesters         (FK -> academic_years)
  └── cddp_core.category_configurations (FK -> academic_years, semesters, categories)

[Level 4: Core Transactional Submissions & Proof Binaries]
  ├── cddp_core.submissions       (FK -> students, departments, academic_years, semesters, categories, users)
  └── cddp_core.documents         (FK -> users)

[Level 5: Junctions, Workflows & Audit Logs]
  ├── cddp_core.submission_documents (FK -> submissions, documents)
  ├── cddp_core.reviews           (FK -> submissions, users)
  ├── cddp_core.notifications     (FK -> users)
  └── cddp_core.audit_logs        (FK -> users)

[Level 6: Analytics Dimensions (cddp_analytics)]
  ├── cddp_analytics.dim_date
  ├── cddp_analytics.dim_department
  ├── cddp_analytics.dim_academic_year
  ├── cddp_analytics.dim_semester
  ├── cddp_analytics.dim_category
  ├── cddp_analytics.dim_student
  └── cddp_analytics.dim_faculty

[Level 7: Analytics Facts & ETL Ledgers (cddp_analytics)]
  ├── cddp_analytics.etl_pipeline_runs
  ├── cddp_analytics.data_quality_issues
  ├── cddp_analytics.fact_submissions
  ├── cddp_analytics.fact_research
  ├── cddp_analytics.fact_placements
  └── cddp_analytics.fact_student_achievements
```

*(Note: Teardown / Drop sequence is the exact reverse of the creation order.)*

### 41.2 Migration File Numbering & Pipeline Structure
Migrations follow a strict zero-padded sequential naming format:
```
alembic/versions/
├── 0001_create_cddp_core_schemas_and_roles.py
├── 0002_create_departments_and_users.py
├── 0003_create_academic_calendar_tables.py
├── 0004_create_categories_and_submissions.py
├── 0005_create_documents_and_reviews.py
├── 0006_create_audit_logs_and_notifications.py
├── 0007_create_audit_immutability_triggers.py
├── 0008_create_cddp_analytics_schema_and_dims.py
├── 0009_create_cddp_analytics_facts.py
└── 0010_setup_row_level_security_policies.py
```

### 41.3 Migration Discipline
* **Reversibility:** Every migration must provide both `upgrade()` and `downgrade()` methods.
* **Zero Destructive Changes on Production:** Never drop columns or tables in an existing production schema without a multi-phase migration (Expand and Contract pattern).
* **CI/CD Dry-Run:** Automated test pipelines execute `alembic upgrade head` followed by `alembic downgrade base` and re-upgrade on ephemeral PostgreSQL test containers prior to merging pull requests.

---

## 42. Seed-Data Strategy

Initial environment provisioning executes deterministic seed scripts:

1. **System Roles & Permissions:**
   * Seeds the 4 system roles (`ROLE_STUDENT`, `ROLE_FACULTY`, `ROLE_HOD`, `ROLE_ADMIN`).
   * Seeds the 15 permissions (`PERM-*`) and populates `role_permissions` per the Role-Permission Matrix.
2. **Default Department & System Admin:**
   * Creates initial departmental container (e.g., `COMP_ENG` - Computer Engineering).
   * Provisions root system administrator (`admin@department.edu`) with forced initial password reset.
3. **14 Standard Categories:**
   * Populates `cddp_core.categories` with standard codes (`RESEARCH_PAPERS`, `PATENTS`, `PLACEMENTS`, etc.) and their complete JSON validation schemas.
4. **Base Academic Calendar:**
   * Seeds current active academic year (e.g., `2026-2027`), Odd Semester (`ACTIVE`), and Even Semester (`UPCOMING`).
   * Links the 14 standard categories to the academic year in `category_configurations`.
5. **Analytics Date Dimension (`dim_date`):**
   * Pre-populates calendar dates spanning a 10-year horizon (2020 through 2030) into `cddp_analytics.dim_date`.

---

## 43. Performance Considerations & Connection Pooling

1. **Connection Pooling via PgBouncer:**
   * To prevent connection exhaustion from concurrent FastAPI workers, **PgBouncer** sits in front of PostgreSQL operating in **Transaction Pooling Mode**.
   * Max database connections capped at 100; application connection pool sized at 20 per Uvicorn worker process.
2. **Partitioning Strategy (Future-Proofing for 100k+ Records):**
   * `cddp_core.audit_logs`: Range-partitioned by `created_at` on an annual basis (`audit_logs_2026`, `audit_logs_2027`).
   * `cddp_analytics.fact_submissions`: Range-partitioned by `year_key`.
3. **JSONB Query Optimization:**
   * Avoid querying JSONB values directly without index coverage. All category metadata filtering leverages the GIN index with the `@>` JSON containment operator.
4. **Autovacuum Tuning:**
   * High-update tables (`submissions`, `user_sessions`) configured with an aggressive autovacuum threshold:
     ```sql
     ALTER TABLE cddp_core.submissions SET (autovacuum_vacuum_scale_factor = 0.05);
     ```

---

## 44. Database Security Considerations

1. **Network Boundary Isolation:**
   * PostgreSQL binds strictly to Docker internal network (`cddp-internal-net`). Port `5432` is not exposed to the public internet or external host network.
2. **Transport Layer Encryption (TLS):**
   * All client and application connections enforce TLS 1.3 (`ssl = on`, `ssl_cert_file`, `ssl_key_file`).
3. **Principle of Least Privilege Database Users:**
   * `cddp_app_user` possesses zero DDL permissions (cannot `CREATE TABLE`, `DROP TABLE`, `ALTER TABLE`).
   * `cddp_analytics_reader` possesses strictly `SELECT` permissions on `cddp_analytics`.
4. **Defense-in-Depth Injection Protections:**
   * All application database access executes through parameterized queries via SQLAlchemy ORM / asyncpg. Zero string-concatenated SQL queries are permitted.

---

## 45. Database Acceptance Criteria

To ensure implementation readiness and operational compliance, the database implementation must pass the following verifiable acceptance criteria:

| Verification ID | Category | Test Condition & Verification Procedure | Expected Outcome | Pass/Fail |
|---|---|---|---|---|
| **AC-DB-001** | Dual Schema | Connect to database and verify schemas `cddp_core` and `cddp_analytics` exist. | Both schemas exist in the same database instance. | Pass |
| **AC-DB-002** | Identity Separation | Inspect `users`, `students`, and `faculty` table structures. | Auth data isolated in `users`; profiles contain domain fields only with PK FK to `users.id`. | Pass |
| **AC-DB-003** | Active Year Limit | Attempt to insert or update a second academic year with `status = 'ACTIVE'` for the same department. | Database rejects transaction with unique index violation (`uq_department_active_academic_year`). | Pass |
| **AC-DB-004** | Archived Immutability | Attempt to insert or update a submission pointing to an academic year with `status = 'ARCHIVED'`. | Database trigger aborts transaction with error `23514`. | Pass |
| **AC-DB-005** | Semester Constraint | Attempt to insert two `ODD` semesters under the same `academic_year_id`. | Database rejects with unique constraint error (`uq_semesters_year_type`). | Pass |
| **AC-DB-006** | Rejection Reason | Attempt to insert a review or submission with `status = 'REJECTED'` and `reason = 'Bad'`. | Database rejects transaction because reason length is $< 10$ characters (`ck_reviews_rejection_len`). | Pass |
| **AC-DB-007** | Audit Immutability | Execute `UPDATE cddp_core.audit_logs SET action_type = 'MODIFIED'` or `DELETE FROM cddp_core.audit_logs`. | Database engine triggers exception `42501` and blocks operation. | Pass |
| **AC-DB-008** | Approved Immutability | Attempt to modify `title` or `metadata_values` on a submission with `status = 'APPROVED'`. | Database trigger aborts transaction with lock exception. | Pass |
| **AC-DB-009** | Object Storage Meta | Inspect `documents` table columns and constraints. | Binary content is absent; storage key, SHA-256 hash, and MIME checks are present. | Pass |
| **AC-DB-010** | RLS Enforcement | Query `cddp_core.submissions` as Student B when `app.current_user_id` is set to Student A. | Student B receives zero rows from Student A's records. | Pass |
| **AC-DB-011** | Idempotent ETL | Execute batch ETL sync twice consecutively on identical raw data. | Zero duplicate fact records created; second run executes cleanly via `ON CONFLICT DO UPDATE`. | Pass |
| **AC-DB-012** | Data Quarantine | Inject a submission missing required student ID into ETL pipeline. | Pipeline routes record to `cddp_analytics.data_quality_issues` without throwing unhandled exception. | Pass |
| **AC-DB-013** | Star Schema Grains | Verify that `fact_submissions`, `fact_research`, and `fact_placements` have explicit primary keys and foreign keys to dimensions. | All fact tables connect to conformed dimensions without circular joins. | Pass |
| **AC-DB-014** | Rollover Isolation | Execute annual rollover from Year 1 to Year 2. | Year 2 created with Odd/Even sem and category config; Year 1 submissions remain immutable; Year 2 submissions count is 0. | Pass |

---

*End of Database Design Document (`04_Database_Design.md`)*
