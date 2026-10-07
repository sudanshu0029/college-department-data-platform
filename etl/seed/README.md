# CDDP Development Seed Data & E2E ETL Verification

This module provides a controlled, relationally complete development dataset for the College Departmental Data Platform (CDDP) and enables end-to-end verification of the data pipeline:

$$\text{cddp\_core (OLTP)} \longrightarrow \text{ETL Pipeline} \longrightarrow \text{cddp\_analytics (OLAP)}$$

---

## 1. Safety Rule: Development Only

* **Strict Environment Guard**: The seeder enforces `APP_ENV=development`. If `APP_ENV` is `production` or any non-development environment, the process aborts immediately with a `RuntimeError`.
* **Zero Real PII / Passwords**: All seed passwords use development dummy credentials (`DevPassword123!`) hashed with the application's Argon2id password hasher. No real student records or documents are stored.
* **Non-Destructive Reset**: The `--reset` command identifies seed records by deterministic UUID5 identifiers and removes only seed entities. It never executes `DROP SCHEMA CASCADE` or damages unrelated test/development data.

---

## 2. Seed Dataset Specifications

| Domain Entity | Seed Count | Description |
| :--- | :--- | :--- |
| **Departments** | 2 | Computer Science and Engineering (`CSE`), Information Science and Engineering (`ISE`) |
| **Academic Years** | 4 | `2026-27` (ACTIVE) and `2025-26` (ARCHIVED) for CSE and ISE |
| **Semesters** | 8 | `ODD` (Active/Closed) and `EVEN` (Upcoming/Closed) per Academic Year |
| **Categories** | 7 | `DEV_HACKATHON`, `DEV_WORKSHOP`, `DEV_INTERNSHIP`, `DEV_PROJECT`, `DEV_RESEARCH`, `DEV_SPORTS`, `DEV_COMPETITION` |
| **Category AY Configs** | 28 | Enabled across all Academic Years via `AcademicYearCategory(is_enabled=True)` |
| **Users** | 13 | 1 Admin, 4 Faculty / HODs, 8 Students |
| **Faculty Profiles** | 4 | 2 CSE (Dr. Alan Turing [HOD], Dr. Grace Hopper), 2 ISE (Dr. Claude Shannon [HOD], Dr. Tim Berners) |
| **Student Profiles** | 8 | 4 CSE (Alice Smith, Bob Jones, Charlie Brown, Diana Prince), 4 ISE (Evan Wright, Fiona Gallagher, George Clark, Hannah Abbott) |
| **Submissions** | 20 | 4 `DRAFT`, 4 `PENDING_REVIEW`, 6 `APPROVED`, 6 `REJECTED` (with formal rejection reasons) |
| **Documents** | 10 | Attached across 8 distinct submissions (valid MIME, file size, and SHA-256 metadata) |
| **Research / Placements** | 0 | Unpopulated in OLTP; `fact_research` and `fact_placements` remain at 0 in warehouse |

---

## 3. CLI Commands

### Seed Development Data
```bash
python -m etl.seed.seed_data
```

### Reset & Re-seed Development Data
```bash
python -m etl.seed.seed_data --reset
```

### Execute End-to-End ETL Pipeline
```bash
# Full ETL Pipeline
python -m etl.pipeline --full

# Incremental ETL Pipeline (only changes since last run)
python -m etl.pipeline --incremental
```
