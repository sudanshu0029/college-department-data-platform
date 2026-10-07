# Analytics & OLAP Dimensional Data Layer

## 1. OLAP Purpose & Architecture Overview

The College Departmental Data Platform (CDDP) analytics database layer provides a high-performance, Kimball-style dimensional data warehouse optimized for institutional reporting, multi-dimensional analysis, and executive decision support.

While the operational database (`cddp_core`) is normalized (3NF) to support transactional integrity, concurrency, and real-time validation, the analytics layer (`cddp_analytics`) is structured into a star schema tailored for:

* Departmental performance analytics and trend monitoring
* Student activity volume and achievement metrics
* Faculty workload and review latency analysis
* Accreditation reporting (NBA, NAAC, NIRF)
* Longitudinal academic-year and semester comparisons
* Category-level achievement distribution
* Direct analytical connectivity for future dashboarding tools (Power BI, Metabase, Apache Superset)

```text
┌────────────────────────────────────────────────────────┐
│                   cddp_core (OLTP)                     │
│  Normalized transactional tables (students, faculty,   │
│  submissions, documents, academic years, audit logs)   │
└──────────────────────────┬─────────────────────────────┘
                           │
                           │ Future Asynchronous Batch ETL
                           ▼
┌────────────────────────────────────────────────────────┐
│                cddp_analytics (OLAP)                   │
│               Kimball Star Schema                      │
│                                                        │
│   Dimensions:                                          │
│   ├── dim_student                                      │
│   ├── dim_faculty                                      │
│   ├── dim_department                                   │
│   ├── dim_academic_year                                │
│   ├── dim_semester                                     │
│   ├── dim_category                                     │
│   └── dim_date                                         │
│                                                        │
│   Facts:                                               │
│   ├── fact_submissions (Active)                        │
│   ├── fact_research (Future-Ready Schema)              │
│   └── fact_placements (Future-Ready Schema)            │
└────────────────────────────────────────────────────────┘
```

---

## 2. Distinction Between OLTP and OLAP

| Characteristic | OLTP (`cddp_core`) | OLAP (`cddp_analytics`) |
| :--- | :--- | :--- |
| **Primary Goal** | High-concurrency ACID transactions | Fast read-heavy analytical aggregations |
| **Data Structure** | Highly normalized (3NF) | Denormalized Star Schema (Kimball) |
| **Primary Keys** | UUIDs (`gen_random_uuid()`) | Integer & BigInteger Surrogate Keys |
| **History Tracking**| Mutates current state (except audit logs) | Slowly Changing Dimensions (SCD Type 2 ready) |
| **Query Pattern** | Primary-key lookups, single-row inserts/updates | Aggregations, GROUP BY, date range rollups |
| **Isolation** | Operational workloads unaffected by analytical load | Analytical queries do not lock operational rows |

---

## 3. Star-Schema Design

The warehouse is organized around central fact tables referencing shared conformable dimensions:

```mermaid
erDiagram
    dim_student ||--o{ fact_submissions : "student_key"
    dim_faculty ||--o{ fact_submissions : "faculty_key"
    dim_department ||--o{ fact_submissions : "department_key"
    dim_academic_year ||--o{ fact_submissions : "academic_year_key"
    dim_semester ||--o{ fact_submissions : "semester_key"
    dim_category ||--o{ fact_submissions : "category_key"
    dim_date ||--o{ fact_submissions : "submitted_date_key"
    dim_date ||--o{ fact_submissions : "approved_date_key"
    dim_date ||--o{ fact_submissions : "rejected_date_key"

    dim_student ||--o{ fact_research : "student_key"
    dim_faculty ||--o{ fact_research : "faculty_key"
    dim_department ||--o{ fact_research : "department_key"
    dim_academic_year ||--o{ fact_research : "academic_year_key"
    dim_semester ||--o{ fact_research : "semester_key"
    dim_date ||--o{ fact_research : "date_key"

    dim_student ||--o{ fact_placements : "student_key"
    dim_department ||--o{ fact_placements : "department_key"
    dim_academic_year ||--o{ fact_placements : "academic_year_key"
    dim_date ||--o{ fact_placements : "placement_date_key"
```

---

## 4. Grain of Each Fact Table

### A. `fact_submissions`
* **Grain:** **One row represents one student submission event.**
* **Description:** Captures the full submission lifecycle from initial draft through review and final approval/rejection.
* **Measures:**
  * `submission_count`: Additive base counter (= 1 per row)
  * `approved_count`: Additive flag (= 1 if status is APPROVED, else 0)
  * `rejected_count`: Additive flag (= 1 if status is REJECTED, else 0)
  * `pending_count`: Additive flag (= 1 if status is PENDING_REVIEW, else 0)
  * `document_count`: Number of verification documents attached to the submission
* **Official vs. Operational Counts:** Official institutional and accreditation metrics filter on `approved_count = 1`. Operational pipeline volume reports utilize `submission_count` and `pending_count`. Downstream analysts can define custom aggregations without losing pipeline visibility.

### B. `fact_research`
* **Grain:** **One row represents one research activity, publication, patent, or conference record associated with a student or faculty member.**
* **Measures:** `publication_count`, `conference_count`, `journal_count`, `patent_count`, `citation_count`.
* **ETL Status:** **Future-Ready Schema. ETL source is currently UNAVAILABLE.** The OLTP schema does not yet include a transactional research table.

### C. `fact_placements`
* **Grain:** **One row represents one student placement offer or outcome event.**
* **Measures:** `placement_count` (= 1), `package_amount` (CTC compensation).
* **ETL Status:** **Future-Ready Schema. ETL source is currently UNAVAILABLE.** The OLTP schema does not yet include a transactional placement module.

---

## 5. Dimension Design & Hierarchy

1. **`dim_student`**: Contains student roll number, legal names, admission year, anticipated graduation year, and department assignment.
2. **`dim_faculty`**: Contains faculty employee ID, designation, and department assignment.
3. **`dim_department`**: Contains uppercase department code and formal department title.
4. **`dim_academic_year`**: Contains annual cycle boundaries (start date, end date, status, is_current).
5. **`dim_semester`**: Contains semester code (ODD, EVEN), dates, and foreign key reference to `dim_academic_year`, allowing hierarchical rollups:
   $$\text{Semester} \longrightarrow \text{Academic Year} \longrightarrow \text{Department}$$
6. **`dim_category`**: Contains activity/achievement classifications (CERTIFICATE, RESEARCH_PAPER, etc.).
7. **`dim_date`**: Calendar date dimension populated with day, week, month, quarter, year, fiscal year (April–March), and weekend flags.

---

## 6. Surrogate Keys vs. Source Identifiers

In strict conformance with Kimball dimensional modeling:
* **Primary Keys:** Every dimension and fact table uses a surrogate key (`BIGINT` generated by default as identity, or `INTEGER` for `dim_date`).
* **Source UUIDs:** OLTP primary keys (`UUID`) are retained as alternate attributes (e.g., `student_id`, `department_id`, `submission_id`).
* **Independence:** Surrogate keys decouple the warehouse from operational UUID reassignments, deletions, and enable point-in-time historical versioning (SCD Type 2).

---

## 7. Unknown / Not Available Member Convention (Key 0)

To avoid orphan foreign keys or NULL values when operational source data is missing, incomplete, or late-arriving, each dimension includes a standard Unknown Member with surrogate key `0`:

| Table | Unknown Key | Default Attributes |
| :--- | :--- | :--- |
| `dim_student` | `student_key = 0` | `roll_number = 'UNKNOWN'`, `full_name = 'Unknown Student'` |
| `dim_faculty` | `faculty_key = 0` | `employee_id = 'UNKNOWN'`, `full_name = 'Unknown Faculty'` |
| `dim_department` | `department_key = 0` | `department_code = 'UNKNOWN'`, `department_name = 'Unknown / Not Available Department'` |
| `dim_academic_year` | `academic_year_key = 0`| `academic_year_name = 'Unknown Academic Year'` |
| `dim_semester` | `semester_key = 0` | `semester_code = 'UNKNOWN'`, `academic_year_key = 0` |
| `dim_category` | `category_key = 0` | `category_code = 'UNKNOWN'`, `category_name = 'Unknown Category'` |
| `dim_date` | `date_key = 0` | `full_date = NULL`, `day_name = 'Unknown'`, `month_name = 'Unknown'` |

---

## 8. Slowly Changing Dimensions (SCD Type 2 Support)

Entity dimensions (`dim_student`, `dim_faculty`, `dim_department`) contain dedicated tracking attributes:
* `effective_start_date`: Timestamp when a dimensional version became active
* `effective_end_date`: Timestamp when a dimensional version was superseded (NULL for current)
* `is_current`: Boolean flag indicating the currently active record version

This structure supports future SCD2 ETL pipelines: when a student changes their department or a faculty member receives a promotion, a new dimensional row is inserted with a new surrogate key, preserving historical fact references to the previous state.

---

## 9. Date Dimension Range & Seeding

`dim_date` is seeded via `populate_dim_date()` with precalculated attributes:
* **Format:** Integer date key `YYYYMMDD` (e.g., `20271001` for `2027-10-01`)
* **Default Range:** `2020-01-01` through `2035-12-31` (configurable via parameters)
* **Fiscal Year Convention:** Indian academic/financial cycle starting April 1st (`FY2027-28`, `FQ1`–`FQ4`)
* **Day Type:** Boolean `is_weekend` for Saturday/Sunday filtering

---

## 10. Database Initialization

The analytics layer is initialized via:
```python
from app.analytics.init_db import init_analytics_database
init_analytics_database(engine)
```
Or via the development API endpoint:
```http
POST /dev/init-db
```
The initialization script:
1. Executes `CREATE SCHEMA IF NOT EXISTS cddp_analytics;`
2. Creates all dimensional and fact tables via SQLAlchemy metadata
3. Seeds unknown dimension member rows (`key = 0`)
4. Populates the `dim_date` calendar range

The operation is non-destructive and strictly isolated from the transactional `cddp_core` schema.
