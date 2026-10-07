import argparse
import logging
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.analytics.init_db import init_analytics_database
from app.analytics.models.dim_academic_year import DimAcademicYear
from app.analytics.models.dim_category import DimCategory
from app.analytics.models.dim_department import DimDepartment
from app.analytics.models.dim_faculty import DimFaculty
from app.analytics.models.dim_semester import DimSemester
from app.analytics.models.dim_student import DimStudent
from app.analytics.models.etl_run import EtlRun
from etl.config import ETLConfig, get_etl_config
from etl.database import (
    get_source_session,
    get_target_engine,
    get_target_session,
    init_etl_tables,
)
from etl.extract import (
    extract_academic_years,
    extract_categories,
    extract_departments,
    extract_faculty,
    extract_semesters,
    extract_students,
    extract_submission_document_counts,
    extract_submissions,
)
from etl.load import (
    load_academic_years,
    load_categories,
    load_departments,
    load_faculty,
    load_semesters,
    load_students,
    load_submissions_facts,
)
from etl.logging_config import setup_etl_logging
from etl.quarantine import QuarantinedRecord, save_quarantined_records
from etl.transform import (
    transform_academic_years,
    transform_categories,
    transform_departments,
    transform_faculty,
    transform_semesters,
    transform_students,
    transform_submissions,
)
from etl.utils import safe_error_summary
from etl.validate import (
    validate_academic_years,
    validate_categories,
    validate_departments,
    validate_faculty,
    validate_semesters,
    validate_students,
    validate_submissions,
)

logger = logging.getLogger("etl.pipeline")


@dataclass
class PipelineResult:
    run_id: UUID
    pipeline_name: str
    status: str
    rows_extracted: int
    rows_validated: int
    rows_quarantined: int
    rows_loaded: int
    duration_seconds: float
    error_message: Optional[str] = None
    extraction_summary: Optional[Dict[str, int]] = None


def get_last_successful_run_timestamp(
    session: Session,
    pipeline_name: str = "cddp_departmental_etl",
    target_schema: str = "cddp_analytics",
) -> Optional[datetime]:
    """
    Finds the started_at timestamp of the most recent SUCCESS ETL run for incremental extraction.
    """
    sql = text(f"""
        SELECT started_at
        FROM {target_schema}.etl_runs
        WHERE pipeline_name = :p_name AND status IN ('SUCCESS', 'PARTIAL')
        ORDER BY started_at DESC
        LIMIT 1
    """)
    res = session.execute(sql, {"p_name": pipeline_name}).scalar_one_or_none()
    return res


def run_pipeline(
    incremental: bool = False,
    config: Optional[ETLConfig] = None,
    verbose: bool = False,
) -> PipelineResult:
    """
    Executes the full or incremental CDDP ETL pipeline.
    cddp_core (read-only) -> Extract -> Validate -> Quarantine -> Transform -> Load -> cddp_analytics
    """
    cfg = config or get_etl_config()
    run_id = uuid.uuid4()
    setup_etl_logging(cfg.log_level, run_id=str(run_id), verbose=verbose)

    logger.info(f"Starting ETL run {run_id} (Mode: {'INCREMENTAL' if incremental else 'FULL'})")
    start_time = time.time()

    # Step 0: Ensure target schema and ETL control tables exist
    target_engine = get_target_engine(cfg)
    init_analytics_database(target_engine, seed_dates=True)
    init_etl_tables(target_engine, cfg)

    # Step 1: Record RUNNING state in etl_runs
    with get_target_session(cfg) as target_session:
        run_record = EtlRun(
            run_id=run_id,
            pipeline_name=cfg.pipeline_name,
            started_at=datetime.now(timezone.utc),
            status="RUNNING",
        )
        target_session.add(run_record)
        target_session.commit()

    rows_extracted = 0
    rows_validated = 0
    rows_quarantined = 0
    rows_loaded = 0
    error_msg: Optional[str] = None
    extraction_summary: Dict[str, int] = {}

    try:
        # Step 2: Determine incremental timestamp if requested
        since_timestamp: Optional[datetime] = None
        if incremental:
            with get_target_session(cfg) as target_session:
                since_timestamp = get_last_successful_run_timestamp(
                    target_session, cfg.pipeline_name, cfg.target_schema
                )
            if since_timestamp:
                logger.info(f"Incremental mode active: extracting records modified since {since_timestamp}")
            else:
                logger.info("No prior successful run found; falling back to full extract.")

        # Step 3: Extract from cddp_core (strictly read-only)
        with get_source_session(cfg) as source_session:
            logger.info("Extracting operational records from cddp_core...")
            raw_departments = extract_departments(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_students = extract_students(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_faculty = extract_faculty(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_academic_years = extract_academic_years(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_semesters = extract_semesters(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_categories = extract_categories(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )
            raw_submissions = extract_submissions(
                source_session, cfg.source_schema, since_timestamp, cfg.batch_size
            )

            # Metadata-only document count extraction for submissions
            sub_ids = [r["id"] for r in raw_submissions if r.get("id")]
            doc_counts = extract_submission_document_counts(
                source_session, sub_ids, cfg.source_schema
            )

        extraction_summary = {
            "departments": len(raw_departments),
            "students": len(raw_students),
            "faculty": len(raw_faculty),
            "academic_years": len(raw_academic_years),
            "semesters": len(raw_semesters),
            "categories": len(raw_categories),
            "submissions": len(raw_submissions),
        }
        rows_extracted = sum(extraction_summary.values())
        logger.info(f"Extracted {rows_extracted} total records: {extraction_summary}")

        # Step 4: Validate records
        logger.info("Validating extracted records...")

        # Pre-load existing active warehouse lookups to support incremental runs
        with get_target_session(cfg) as target_session:
            existing_dept_rows = target_session.execute(
                select(DimDepartment.department_id, DimDepartment.department_code, DimDepartment.department_key).where(
                    DimDepartment.department_id.is_not(None), DimDepartment.is_current.is_(True)
                )
            ).all()
            existing_dept_ids = {r[0] for r in existing_dept_rows}
            existing_dept_code_map = {r[0]: r[1] for r in existing_dept_rows}
            existing_dept_key_map = {r[0]: r[2] for r in existing_dept_rows}

            existing_ay_rows = target_session.execute(
                select(DimAcademicYear.academic_year_id, DimAcademicYear.department_id, DimAcademicYear.academic_year_key).where(
                    DimAcademicYear.academic_year_id.is_not(None)
                )
            ).all()
            existing_ay_ids = {r[0] for r in existing_ay_rows}
            existing_ay_map = {r[0]: {"id": r[0], "department_id": r[1]} for r in existing_ay_rows}
            existing_ay_key_map = {r[0]: r[2] for r in existing_ay_rows}

            existing_sem_rows = target_session.execute(
                select(DimSemester.semester_id, DimSemester.academic_year_id, DimSemester.semester_key).where(
                    DimSemester.semester_id.is_not(None)
                )
            ).all()
            existing_sem_ids = {r[0] for r in existing_sem_rows}
            existing_sem_map = {r[0]: {"id": r[0], "academic_year_id": r[1]} for r in existing_sem_rows}
            existing_sem_key_map = {r[0]: r[2] for r in existing_sem_rows}

            existing_cat_rows = target_session.execute(
                select(DimCategory.category_id, DimCategory.category_key).where(
                    DimCategory.category_id.is_not(None)
                )
            ).all()
            existing_cat_ids = {r[0] for r in existing_cat_rows}
            existing_cat_key_map = {r[0]: r[1] for r in existing_cat_rows}

            existing_stu_rows = target_session.execute(
                select(DimStudent.student_id, DimStudent.department_id, DimStudent.student_key).where(
                    DimStudent.student_id.is_not(None), DimStudent.is_current.is_(True)
                )
            ).all()
            existing_stu_map = {r[0]: {"id": r[0], "department_id": r[1]} for r in existing_stu_rows}
            existing_stu_key_map = {r[0]: r[2] for r in existing_stu_rows}

            existing_fac_rows = target_session.execute(
                select(DimFaculty.faculty_id, DimFaculty.faculty_key).where(
                    DimFaculty.faculty_id.is_not(None), DimFaculty.is_current.is_(True)
                )
            ).all()
            existing_fac_key_map = {r[0]: r[1] for r in existing_fac_rows}

        val_depts, quar_depts = validate_departments(raw_departments)
        all_valid_dept_ids: Set[UUID] = {UUID(str(x)) for x in ({r["id"] for r in val_depts} | existing_dept_ids) if x}

        val_students, quar_students = validate_students(raw_students, all_valid_dept_ids)
        val_faculty, quar_faculty = validate_faculty(raw_faculty, all_valid_dept_ids)

        val_ay, quar_ay = validate_academic_years(raw_academic_years, all_valid_dept_ids)
        all_valid_ay_ids: Set[UUID] = {UUID(str(x)) for x in ({r["id"] for r in val_ay} | existing_ay_ids) if x}

        val_sem, quar_sem = validate_semesters(raw_semesters, all_valid_ay_ids)
        val_cat, quar_cat = validate_categories(raw_categories)
        all_valid_cat_ids: Set[UUID] = {UUID(str(x)) for x in ({r["id"] for r in val_cat} | existing_cat_ids) if x}

        # Submission referential validation mappings (merged with existing warehouse dimensions)
        student_val_map = {**existing_stu_map, **{r["id"]: r for r in val_students}}
        ay_val_map = {**existing_ay_map, **{r["id"]: r for r in val_ay}}
        sem_val_map = {**existing_sem_map, **{r["id"]: r for r in val_sem}}

        val_sub, quar_sub = validate_submissions(
            raw_submissions, student_val_map, ay_val_map, sem_val_map, all_valid_cat_ids
        )

        all_quarantine: List[QuarantinedRecord] = (
            quar_depts
            + quar_students
            + quar_faculty
            + quar_ay
            + quar_sem
            + quar_cat
            + quar_sub
        )

        rows_validated = (
            len(val_depts)
            + len(val_students)
            + len(val_faculty)
            + len(val_ay)
            + len(val_sem)
            + len(val_cat)
            + len(val_sub)
        )
        rows_quarantined = len(all_quarantine)
        logger.info(f"Validation complete: {rows_validated} valid, {rows_quarantined} quarantined")

        # Step 5: Persist quarantined records (if any and quarantine enabled)
        if all_quarantine and cfg.quarantine_enabled:
            with get_target_session(cfg) as target_session:
                save_quarantined_records(
                    target_session, run_id, all_quarantine, cfg.target_schema
                )
                target_session.commit()

        # Step 6: Transform validated records
        logger.info("Transforming validated records...")
        dept_code_map = {**existing_dept_code_map, **{r["id"]: str(r.get("code", "UNKNOWN")) for r in val_depts}}
        trans_depts = transform_departments(val_depts)
        trans_students = transform_students(val_students, dept_code_map)
        trans_faculty = transform_faculty(val_faculty, dept_code_map)
        trans_ay = transform_academic_years(val_ay)
        trans_sem = transform_semesters(val_sem)
        trans_cat = transform_categories(val_cat)

        # Step 7: Load dimensions & facts inside target transaction
        logger.info("Loading dimensional star schema into cddp_analytics...")
        with get_target_session(cfg) as target_session:
            # 7a. Dimensions (ordered for referential integrity)
            d_count, dept_key_map = load_departments(target_session, trans_depts)
            stu_count, stu_key_map = load_students(target_session, trans_students)
            fac_count, fac_key_map = load_faculty(target_session, trans_faculty)
            ay_count, ay_key_map = load_academic_years(target_session, trans_ay)
            all_ay_keys = {**existing_ay_key_map, **ay_key_map}
            sem_count, sem_key_map = load_semesters(target_session, trans_sem, all_ay_keys)
            cat_count, cat_key_map = load_categories(target_session, trans_cat)

            # 7b. Fact Submissions Transformation & Loading
            merged_stu_keys = {**existing_stu_key_map, **stu_key_map}
            merged_dept_keys = {**existing_dept_key_map, **dept_key_map}
            merged_sem_keys = {**existing_sem_key_map, **sem_key_map}
            merged_cat_keys = {**existing_cat_key_map, **cat_key_map}
            student_dept_map = {stu_id: info["department_id"] for stu_id, info in student_val_map.items()}

            trans_sub = transform_submissions(
                val_sub,
                student_key_map=merged_stu_keys,
                department_key_map=merged_dept_keys,
                academic_year_key_map=all_ay_keys,
                semester_key_map=merged_sem_keys,
                category_key_map=merged_cat_keys,
                student_dept_map=student_dept_map,
                doc_counts=doc_counts,
            )
            fact_sub_count = load_submissions_facts(target_session, trans_sub)

            rows_loaded = (
                d_count
                + stu_count
                + fac_count
                + ay_count
                + sem_count
                + cat_count
                + fact_sub_count
            )

            # Commit the target dimensional updates
            target_session.commit()
            logger.info(f"Load complete: {rows_loaded} dimension/fact rows processed")

        # Step 8: Update ETL run to SUCCESS or PARTIAL
        final_status = "PARTIAL" if rows_quarantined > 0 else "SUCCESS"
        with get_target_session(cfg) as target_session:
            run_rec = target_session.get(EtlRun, run_id)
            if run_rec:
                run_rec.status = final_status
                run_rec.rows_extracted = rows_extracted
                run_rec.rows_validated = rows_validated
                run_rec.rows_quarantined = rows_quarantined
                run_rec.rows_loaded = rows_loaded
                run_rec.completed_at = datetime.now(timezone.utc)
                target_session.commit()

        duration = time.time() - start_time
        logger.info(f"ETL pipeline finished in {duration:.2f}s with status {final_status}")

        return PipelineResult(
            run_id=run_id,
            pipeline_name=cfg.pipeline_name,
            status=final_status,
            rows_extracted=rows_extracted,
            rows_validated=rows_validated,
            rows_quarantined=rows_quarantined,
            rows_loaded=rows_loaded,
            duration_seconds=duration,
            error_message=None,
            extraction_summary=extraction_summary,
        )

    except Exception as exc:
        duration = time.time() - start_time
        error_msg = safe_error_summary(exc)
        logger.error(f"ETL pipeline encountered failure: {error_msg}", exc_info=True)

        try:
            with get_target_session(cfg) as target_session:
                run_rec = target_session.get(EtlRun, run_id)
                if run_rec:
                    run_rec.status = "FAILED"
                    run_rec.error_message = error_msg
                    run_rec.rows_extracted = rows_extracted
                    run_rec.rows_validated = rows_validated
                    run_rec.rows_quarantined = rows_quarantined
                    run_rec.rows_loaded = rows_loaded
                    run_rec.completed_at = datetime.now(timezone.utc)
                    target_session.commit()
        except Exception as inner_e:
            logger.error(f"Failed to record FAILED status in etl_runs: {inner_e}")

        return PipelineResult(
            run_id=run_id,
            pipeline_name=cfg.pipeline_name,
            status="FAILED",
            rows_extracted=rows_extracted,
            rows_validated=rows_validated,
            rows_quarantined=rows_quarantined,
            rows_loaded=rows_loaded,
            duration_seconds=duration,
            error_message=error_msg,
            extraction_summary=extraction_summary,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="CDDP Departmental ETL Pipeline")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--full",
        action="store_true",
        help="Run full ETL pipeline across all operational data",
    )
    group.add_argument(
        "--incremental",
        action="store_true",
        help="Run incremental ETL pipeline for records updated since last run",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed debug logging",
    )

    args = parser.parse_args()
    is_incremental = bool(args.incremental)

    res = run_pipeline(incremental=is_incremental, verbose=args.verbose)

    # Print requested concise summary to stdout
    print("\n" + "=" * 50)
    print(f"ETL Run: {res.run_id}")
    print(f"Status: {res.status}")
    print("-" * 50)
    if res.extraction_summary:
        print(f"Departments extracted: {res.extraction_summary.get('departments', 0)}")
        print(f"Students extracted:    {res.extraction_summary.get('students', 0)}")
        print(f"Faculty extracted:     {res.extraction_summary.get('faculty', 0)}")
        print(f"Submissions extracted: {res.extraction_summary.get('submissions', 0)}")
    print(f"Rows quarantined:      {res.rows_quarantined}")
    print(f"Rows loaded:           {res.rows_loaded}")
    print(f"Duration:              {res.duration_seconds:.2f}s")
    if res.error_message:
        print(f"Error:                 {res.error_message}")
    print("=" * 50 + "\n")

    sys.exit(0 if res.status in ("SUCCESS", "PARTIAL") else 1)


if __name__ == "__main__":
    main()
