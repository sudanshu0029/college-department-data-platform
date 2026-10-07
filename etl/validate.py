import logging
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID

from etl.quarantine import QuarantinedRecord

logger = logging.getLogger("etl.validate")

VALID_SUBMISSION_STATUSES = {"DRAFT", "PENDING_REVIEW", "APPROVED", "REJECTED"}


def validate_departments(
    departments: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in departments:
        dept_id = row.get("id")
        code = row.get("code")
        name = row.get("name")

        if not dept_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="departments",
                    source_record_id=str(dept_id) if dept_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Department ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not code or not str(code).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="departments",
                    source_record_id=str(dept_id),
                    error_type="INVALID_CODE",
                    error_message="Department code is blank or null",
                    raw_data=row,
                )
            )
            continue

        if not name or not str(name).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="departments",
                    source_record_id=str(dept_id),
                    error_type="INVALID_NAME",
                    error_message="Department name is blank or null",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Departments validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_students(
    students: List[Dict[str, Any]],
    valid_dept_ids: Set[UUID],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in students:
        stu_id = row.get("id")
        dept_id = row.get("department_id")
        roll = row.get("roll_number")
        first = row.get("first_name")
        last = row.get("last_name")
        adm_year = row.get("admission_year")
        grad_year = row.get("graduation_year")

        if not stu_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id) if stu_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Student ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not dept_id or dept_id not in valid_dept_ids:
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Referenced department_id {dept_id} does not exist in valid departments",
                    raw_data=row,
                )
            )
            continue

        if not roll or not str(roll).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id),
                    error_type="INVALID_ROLL_NUMBER",
                    error_message="Student roll_number is blank or null",
                    raw_data=row,
                )
            )
            continue

        if not first or not str(first).strip() or not last or not str(last).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id),
                    error_type="INVALID_NAME",
                    error_message="Student first_name or last_name is unexpectedly blank",
                    raw_data=row,
                )
            )
            continue

        if adm_year is None or not isinstance(adm_year, int) or adm_year < 1950 or adm_year > 2100:
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id),
                    error_type="INVALID_ADMISSION_YEAR",
                    error_message=f"Student admission_year {adm_year} is out of reasonable range",
                    raw_data=row,
                )
            )
            continue

        if grad_year is not None and (not isinstance(grad_year, int) or grad_year < adm_year):
            quarantined.append(
                QuarantinedRecord(
                    source_table="students",
                    source_record_id=str(stu_id),
                    error_type="INVALID_GRADUATION_YEAR",
                    error_message=f"Student graduation_year {grad_year} cannot precede admission_year {adm_year}",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Students validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_faculty(
    faculty: List[Dict[str, Any]],
    valid_dept_ids: Set[UUID],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in faculty:
        fac_id = row.get("id")
        dept_id = row.get("department_id")
        emp_id = row.get("employee_id")
        first = row.get("first_name")
        last = row.get("last_name")

        if not fac_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="faculty",
                    source_record_id=str(fac_id) if fac_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Faculty ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not dept_id or dept_id not in valid_dept_ids:
            quarantined.append(
                QuarantinedRecord(
                    source_table="faculty",
                    source_record_id=str(fac_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Referenced department_id {dept_id} does not exist in valid departments",
                    raw_data=row,
                )
            )
            continue

        if not emp_id or not str(emp_id).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="faculty",
                    source_record_id=str(fac_id),
                    error_type="INVALID_EMPLOYEE_ID",
                    error_message="Faculty employee_id is blank or null",
                    raw_data=row,
                )
            )
            continue

        if not first or not str(first).strip() or not last or not str(last).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="faculty",
                    source_record_id=str(fac_id),
                    error_type="INVALID_NAME",
                    error_message="Faculty first_name or last_name is unexpectedly blank",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Faculty validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_academic_years(
    academic_years: List[Dict[str, Any]],
    valid_dept_ids: Set[UUID],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in academic_years:
        ay_id = row.get("id")
        dept_id = row.get("department_id")
        name = row.get("name")
        start_date = row.get("start_date")
        end_date = row.get("end_date")

        if not ay_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="academic_years",
                    source_record_id=str(ay_id) if ay_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Academic Year ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not dept_id or dept_id not in valid_dept_ids:
            quarantined.append(
                QuarantinedRecord(
                    source_table="academic_years",
                    source_record_id=str(ay_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Referenced department_id {dept_id} does not exist in valid departments",
                    raw_data=row,
                )
            )
            continue

        if not name or not str(name).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="academic_years",
                    source_record_id=str(ay_id),
                    error_type="INVALID_NAME",
                    error_message="Academic Year name is blank or null",
                    raw_data=row,
                )
            )
            continue

        if not start_date or not end_date or start_date >= end_date:
            quarantined.append(
                QuarantinedRecord(
                    source_table="academic_years",
                    source_record_id=str(ay_id),
                    error_type="INVALID_DATE_RANGE",
                    error_message=f"start_date ({start_date}) must be strictly earlier than end_date ({end_date})",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Academic years validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_semesters(
    semesters: List[Dict[str, Any]],
    valid_ay_ids: Set[UUID],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in semesters:
        sem_id = row.get("id")
        ay_id = row.get("academic_year_id")
        name = row.get("name")
        code = row.get("code")
        start_date = row.get("start_date")
        end_date = row.get("end_date")

        if not sem_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="semesters",
                    source_record_id=str(sem_id) if sem_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Semester ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not ay_id or ay_id not in valid_ay_ids:
            quarantined.append(
                QuarantinedRecord(
                    source_table="semesters",
                    source_record_id=str(sem_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Referenced academic_year_id {ay_id} does not exist in valid academic years",
                    raw_data=row,
                )
            )
            continue

        if not code or str(code).upper() not in ("ODD", "EVEN"):
            quarantined.append(
                QuarantinedRecord(
                    source_table="semesters",
                    source_record_id=str(sem_id),
                    error_type="INVALID_CODE",
                    error_message=f"Semester code '{code}' must be ODD or EVEN",
                    raw_data=row,
                )
            )
            continue

        if not start_date or not end_date or start_date >= end_date:
            quarantined.append(
                QuarantinedRecord(
                    source_table="semesters",
                    source_record_id=str(sem_id),
                    error_type="INVALID_DATE_RANGE",
                    error_message=f"start_date ({start_date}) must be strictly earlier than end_date ({end_date})",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Semesters validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_categories(
    categories: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in categories:
        cat_id = row.get("id")
        code = row.get("code")
        name = row.get("name")

        if not cat_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="categories",
                    source_record_id=str(cat_id) if cat_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Category ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        if not code or not str(code).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="categories",
                    source_record_id=str(cat_id),
                    error_type="INVALID_CODE",
                    error_message="Category code is blank or null",
                    raw_data=row,
                )
            )
            continue

        if not name or not str(name).strip():
            quarantined.append(
                QuarantinedRecord(
                    source_table="categories",
                    source_record_id=str(cat_id),
                    error_type="INVALID_NAME",
                    error_message="Category name is blank or null",
                    raw_data=row,
                )
            )
            continue

        valid.append(row)

    logger.debug(f"Categories validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined


def validate_submissions(
    submissions: List[Dict[str, Any]],
    valid_student_map: Dict[UUID, Dict[str, Any]],
    valid_ay_map: Dict[UUID, Dict[str, Any]],
    valid_sem_map: Dict[UUID, Dict[str, Any]],
    valid_cat_ids: Set[UUID],
) -> Tuple[List[Dict[str, Any]], List[QuarantinedRecord]]:
    valid: List[Dict[str, Any]] = []
    quarantined: List[QuarantinedRecord] = []

    for row in submissions:
        sub_id = row.get("id")
        stu_id = row.get("student_id")
        ay_id = row.get("academic_year_id")
        sem_id = row.get("semester_id")
        cat_id = row.get("category_id")
        status = row.get("status")
        approved_at = row.get("approved_at")
        rejected_at = row.get("rejected_at")
        rejection_reason = row.get("rejection_reason")

        if not sub_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id) if sub_id else None,
                    error_type="MISSING_PRIMARY_KEY",
                    error_message="Submission ID is missing or null",
                    raw_data=row,
                )
            )
            continue

        # Referential checks
        if not stu_id or stu_id not in valid_student_map:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Student ID {stu_id} not found in valid students",
                    raw_data=row,
                )
            )
            continue

        if not ay_id or ay_id not in valid_ay_map:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Academic Year ID {ay_id} not found in valid academic years",
                    raw_data=row,
                )
            )
            continue

        if not sem_id or sem_id not in valid_sem_map:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Semester ID {sem_id} not found in valid semesters",
                    raw_data=row,
                )
            )
            continue

        if not cat_id or cat_id not in valid_cat_ids:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="FOREIGN_KEY_VIOLATION",
                    error_message=f"Category ID {cat_id} not found in valid categories",
                    raw_data=row,
                )
            )
            continue

        # Semester belongs to Academic Year check
        sem_row = valid_sem_map[sem_id]
        if sem_row.get("academic_year_id") != ay_id:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="SEMESTER_MISMATCH",
                    error_message=(
                        f"Semester {sem_id} belongs to Academic Year "
                        f"{sem_row.get('academic_year_id')}, not selected {ay_id}"
                    ),
                    raw_data=row,
                )
            )
            continue

        # Student department belongs to Academic Year department check
        student_row = valid_student_map[stu_id]
        ay_row = valid_ay_map[ay_id]
        if student_row.get("department_id") != ay_row.get("department_id"):
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="DEPARTMENT_MISMATCH",
                    error_message=(
                        f"Student department {student_row.get('department_id')} does not match "
                        f"Academic Year department {ay_row.get('department_id')}"
                    ),
                    raw_data=row,
                )
            )
            continue

        # Status check
        if not status or status not in VALID_SUBMISSION_STATUSES:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="INVALID_STATUS",
                    error_message=f"Submission status '{status}' is not recognized",
                    raw_data=row,
                )
            )
            continue

        # Lifecycle timestamp consistency checks
        if status == "APPROVED" and approved_at is None:
            quarantined.append(
                QuarantinedRecord(
                    source_table="submissions",
                    source_record_id=str(sub_id),
                    error_type="INCONSISTENT_TIMESTAMPS",
                    error_message="Submission is APPROVED but approved_at is null",
                    raw_data=row,
                )
            )
            continue

        if status == "REJECTED":
            if rejected_at is None:
                quarantined.append(
                    QuarantinedRecord(
                        source_table="submissions",
                        source_record_id=str(sub_id),
                        error_type="INCONSISTENT_TIMESTAMPS",
                        error_message="Submission is REJECTED but rejected_at is null",
                        raw_data=row,
                    )
                )
                continue
            if not rejection_reason or not str(rejection_reason).strip():
                quarantined.append(
                    QuarantinedRecord(
                        source_table="submissions",
                        source_record_id=str(sub_id),
                        error_type="MISSING_REJECTION_REASON",
                        error_message="Submission is REJECTED but rejection_reason is empty",
                        raw_data=row,
                    )
                )
                continue

        valid.append(row)

    logger.debug(f"Submissions validation: {len(valid)} valid, {len(quarantined)} quarantined")
    return valid, quarantined
