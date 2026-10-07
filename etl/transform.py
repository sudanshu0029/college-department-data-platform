import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from etl.utils import clean_string, format_date_key

logger = logging.getLogger("etl.transform")


def transform_departments(
    departments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in departments:
        code = clean_string(row.get("code")) or "UNKNOWN"
        name = clean_string(row.get("name")) or "Unknown Department"
        transformed.append({
            "department_id": row["id"],
            "department_code": code.upper(),
            "department_name": name,
            "is_active": bool(row.get("is_active", True)),
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_students(
    students: List[Dict[str, Any]],
    dept_code_map: Dict[UUID, str],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in students:
        roll = clean_string(row.get("roll_number")) or "UNKNOWN"
        first = clean_string(row.get("first_name")) or ""
        last = clean_string(row.get("last_name")) or ""
        full_name = f"{first} {last}".strip() or "Unknown Student"
        dept_id = row.get("department_id")
        dept_code = dept_code_map.get(dept_id, "UNKNOWN") if dept_id else "UNKNOWN"

        transformed.append({
            "student_id": row["id"],
            "roll_number": roll.upper(),
            "first_name": first,
            "last_name": last,
            "full_name": full_name,
            "department_id": dept_id,
            "department_code": dept_code,
            "admission_year": row.get("admission_year"),
            "graduation_year": row.get("graduation_year"),
            "is_active": bool(row.get("is_active", True)),
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_faculty(
    faculty: List[Dict[str, Any]],
    dept_code_map: Dict[UUID, str],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in faculty:
        emp_id = clean_string(row.get("employee_id")) or "UNKNOWN"
        first = clean_string(row.get("first_name")) or ""
        last = clean_string(row.get("last_name")) or ""
        full_name = f"{first} {last}".strip() or "Unknown Faculty"
        desig = clean_string(row.get("designation")) or "Faculty"
        dept_id = row.get("department_id")
        dept_code = dept_code_map.get(dept_id, "UNKNOWN") if dept_id else "UNKNOWN"

        transformed.append({
            "faculty_id": row["id"],
            "employee_id": emp_id.upper(),
            "first_name": first,
            "last_name": last,
            "full_name": full_name,
            "designation": desig,
            "department_id": dept_id,
            "department_code": dept_code,
            "is_active": bool(row.get("is_active", True)),
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_academic_years(
    academic_years: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in academic_years:
        name = clean_string(row.get("name")) or "Unknown Academic Year"
        status = (clean_string(row.get("status")) or "DRAFT").upper()
        transformed.append({
            "academic_year_id": row["id"],
            "department_id": row.get("department_id"),
            "academic_year_name": name,
            "start_date": row.get("start_date"),
            "end_date": row.get("end_date"),
            "status": status,
            "is_current": (status == "ACTIVE"),
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_semesters(
    semesters: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in semesters:
        name = clean_string(row.get("name")) or "Unknown Semester"
        code = (clean_string(row.get("code")) or "ODD").upper()
        status = (clean_string(row.get("status")) or "UPCOMING").upper()
        transformed.append({
            "semester_id": row["id"],
            "academic_year_id": row.get("academic_year_id"),
            "semester_code": code,
            "semester_name": name,
            "start_date": row.get("start_date"),
            "end_date": row.get("end_date"),
            "status": status,
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_categories(
    categories: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []
    for row in categories:
        code = (clean_string(row.get("code")) or "UNKNOWN").upper()
        name = clean_string(row.get("name")) or "Unknown Category"
        desc = clean_string(row.get("description"))
        transformed.append({
            "category_id": row["id"],
            "category_code": code,
            "category_name": name,
            "description": desc,
            "is_active": bool(row.get("is_active", True)),
            "source_updated_at": row.get("updated_at") or row.get("created_at"),
        })
    return transformed


def transform_submissions(
    submissions: List[Dict[str, Any]],
    student_key_map: Dict[UUID, int],
    department_key_map: Dict[UUID, int],
    academic_year_key_map: Dict[UUID, int],
    semester_key_map: Dict[UUID, int],
    category_key_map: Dict[UUID, int],
    student_dept_map: Dict[UUID, UUID],
    doc_counts: Dict[UUID, int],
) -> List[Dict[str, Any]]:
    transformed: List[Dict[str, Any]] = []

    for row in submissions:
        sub_id = row["id"]
        stu_id = row.get("student_id")
        ay_id = row.get("academic_year_id")
        sem_id = row.get("semester_id")
        cat_id = row.get("category_id")
        status = (clean_string(row.get("status")) or "DRAFT").upper()

        # Dimension surrogate key lookups (fallback to 0 = Unknown Member)
        student_key = student_key_map.get(stu_id, 0) if stu_id else 0
        academic_year_key = academic_year_key_map.get(ay_id, 0) if ay_id else 0
        semester_key = semester_key_map.get(sem_id, 0) if sem_id else 0
        category_key = category_key_map.get(cat_id, 0) if cat_id else 0

        # Department resolution from student
        dept_id = student_dept_map.get(stu_id) if stu_id else None
        department_key = department_key_map.get(dept_id, 0) if dept_id else 0

        # Role-playing date keys
        submitted_date_key = format_date_key(row.get("submitted_at"))
        approved_date_key = format_date_key(row.get("approved_at"))
        rejected_date_key = format_date_key(row.get("rejected_at"))

        # Measures calculation according to specification
        # submission_count: Always 1 for valid fact row
        # approved_count: 1 if status == APPROVED else 0
        # rejected_count: 1 if status == REJECTED else 0
        # pending_count: 1 if status == PENDING_REVIEW else 0
        # document_count: from submission documents metadata
        submission_count = 1
        approved_count = 1 if status == "APPROVED" else 0
        rejected_count = 1 if status == "REJECTED" else 0
        pending_count = 1 if status == "PENDING_REVIEW" else 0
        document_count = doc_counts.get(sub_id, 0)

        title = clean_string(row.get("title")) or "Untitled Submission"

        transformed.append({
            "submission_id": sub_id,
            "student_key": student_key,
            "faculty_key": 0,  # 0 indicates unknown / unassigned reviewer
            "department_key": department_key,
            "academic_year_key": academic_year_key,
            "semester_key": semester_key,
            "category_key": category_key,
            "submitted_date_key": submitted_date_key,
            "approved_date_key": approved_date_key,
            "rejected_date_key": rejected_date_key,
            "student_id": stu_id,
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "category_id": cat_id,
            "submission_count": submission_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "pending_count": pending_count,
            "document_count": document_count,
            "status": status,
            "title": title,
            "created_at": row.get("created_at"),
            "submitted_at": row.get("submitted_at"),
            "approved_at": row.get("approved_at"),
            "rejected_at": row.get("rejected_at"),
        })

    return transformed
