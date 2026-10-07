# College Departmental Data Platform (CDDP) — ETL Pipeline

This package implements the Kimball-style dimensional Extract, Transform, Load (ETL) pipeline migrating operational transaction records from PostgreSQL schema `cddp_core` to the analytical warehouse schema `cddp_analytics`.

```text
cddp_core (OLTP)
       │
       ▼ [Read-Only Extract]
  Extract Layer
       │
       ▼ [Rules & Foreign Key Integrity]
  Validation Layer  ──(Invalid Records)──► cddp_analytics.etl_quarantine
       │ (Valid Records)
       ▼ [Normalization & Key Resolution]
 Transform Layer
       │
       ▼ [Atomic Transaction: Dimensions & Facts]
   Load Layer
       │
       ▼
cddp_analytics (OLAP)
```

---

## 1. Pipeline Principles

1. **Strictly Read-Only on Operational Source**: The source database session operates under PostgreSQL `SET TRANSACTION READ ONLY`. Operational tables in `cddp_core` are never updated, mutated, or deleted.
2. **Idempotence & Restartability**: Running the pipeline multiple times across identical source records produces zero duplicate facts or dimension rows and preserves surrogate keys.
3. **Graceful Partial Failure Handling**: Malformed operational records that fail schema or referential validation are safely redirected to `cddp_analytics.etl_quarantine`. The pipeline proceeds to process all remaining valid records without crashing.
4. **Zero Credential / PII Leakage**: Raw quarantine payloads and error messages are strictly scrubbed of passwords, tokens, API keys, and binary document data.
5. **Operational Metadata Tracking**: Every run registers an execution entry in `cddp_analytics.etl_runs` capturing runtime status (`RUNNING`, `SUCCESS`, `PARTIAL`, `FAILED`), row counts, timings, and safe error summaries.

---

## 2. Directory Structure

```text
etl/
├── __init__.py           # Package exports (run_pipeline, ETLConfig)
├── config.py             # Environment configuration reader
├── database.py           # Dedicated source and target connection managers
├── logging_config.py     # Sanitizing log formatter and logger
├── extract.py            # Read-only explicit-column extractors
├── validate.py           # Integrity, date order, and FK validation rules
├── quarantine.py         # Quarantine persistence mechanism
├── transform.py          # Deterministic data and key transformers
├── load.py               # Dimension and Fact loaders with SCD Type 2
├── pipeline.py           # Master pipeline orchestrator and CLI
├── utils.py              # Data scrubbing, formatting, and safe error utilities
├── README.md             # Developer documentation
└── tests/
    ├── __init__.py
    ├── test_extract.py   # Extract layer tests
    ├── test_validate.py  # Validation & quarantine routing tests
    ├── test_transform.py # Transformation & measure tests
    ├── test_load.py      # Upsert & SCD2 tests
    └── test_pipeline.py  # End-to-end integration & CLI tests
```

---

## 3. Extract Layer (`etl/extract.py`)

* Reads exclusively from `cddp_core`.
* Queries use **explicit column projection** (no `SELECT *`).
* Supports batch limits and timestamp-based filtering (`WHERE updated_at >= :since OR created_at >= :since`).
* Calculates submission document counts directly from `cddp_core.submission_documents` metadata without reading files from object storage (MinIO/S3).

---

## 4. Validation & Quarantine (`etl/validate.py` & `etl/quarantine.py`)

Validation checks include:
* **Students**: Roll number existence, valid name, admission year range, graduation year >= admission year, department foreign key existence.
* **Faculty**: Employee ID, designation, department foreign key existence.
* **Academic Years**: `start_date < end_date`, department foreign key existence, non-empty name.
* **Semesters**: `code IN ('ODD', 'EVEN')`, `start_date < end_date`, valid academic year foreign key.
* **Submissions**: Status in recognized lifecycle (`DRAFT`, `PENDING_REVIEW`, `APPROVED`, `REJECTED`), semester belongs to chosen academic year, student belongs to academic year's department, approved timestamp populated for `APPROVED`, rejected timestamp and reason populated for `REJECTED`.

Failed records are recorded in `cddp_analytics.etl_quarantine`:
* `quarantine_id`: UUID
* `run_id`: UUID (FK to `etl_runs`)
* `source_table`: Table name
* `source_record_id`: String / UUID
* `error_type`: Error code (e.g. `INVALID_DATE_RANGE`, `SEMESTER_MISMATCH`)
* `error_message`: Human-readable error description
* `raw_data`: Scrubbed JSONB dictionary
* `quarantined_at`: Timestamp

---

## 5. Slowly Changing Dimensions (SCD Type 2) (`etl/load.py`)

Implemented for:
* `cddp_analytics.dim_student`
* `cddp_analytics.dim_faculty`
* `cddp_analytics.dim_department`

### Tracked Attributes:
* **`dim_student`**: `roll_number`, `first_name`, `last_name`, `full_name`, `department_code`, `admission_year`, `graduation_year`, `is_active`.
* **`dim_faculty`**: `employee_id`, `first_name`, `last_name`, `full_name`, `designation`, `department_code`, `is_active`.
* **`dim_department`**: `department_name`, `department_code`, `is_active`.

### Lifecycle:
1. When tracked attributes change:
   * The current row is expired: `is_current = False`, `effective_end_date = timestamp`, `updated_at = now()`.
   * A new row is inserted: `is_current = True`, `effective_start_date = timestamp`, `effective_end_date = NULL`, receiving a newly allocated surrogate key.
   * Historical rows and older surrogate keys remain preserved for historical fact joins.
2. When untracked attributes change or no change occurs:
   * In-place update preserving the existing surrogate key.

---

## 6. Fact Submissions Loading

* **Grain**: One row represents one student submission.
* **Source Identifier**: `submission_id` uniquely identifies the warehouse fact.
* **Surrogate Dimension Keys**: Resolves `student_key`, `department_key`, `academic_year_key`, `semester_key`, `category_key`, `faculty_key`. Falls back to `0` (Unknown Member) if unresolvable.
* **Measures**:
  * `submission_count`: Always `1`
  * `approved_count`: `1` if status == `APPROVED`, else `0`
  * `rejected_count`: `1` if status == `REJECTED`, else `0`
  * `pending_count`: `1` if status == `PENDING_REVIEW`, else `0`
  * `document_count`: Count of attached documents derived from `submission_documents` metadata.
* **Role-Playing Dates**: Resolves `submitted_date_key`, `approved_date_key`, and `rejected_date_key` into `YYYYMMDD` integer keys.

---

## 7. Command-Line Interface (CLI)

Run full pipeline:
```bash
python -m etl.pipeline --full
```

Run incremental pipeline (only records modified since last successful run):
```bash
python -m etl.pipeline --incremental
```

Enable verbose diagnostic logging:
```bash
python -m etl.pipeline --full --verbose
```
