import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.faculty import Faculty
from app.models.student import Student
from app.models.user import User, UserRole


def get_user_department_id(user: User, db: Session) -> Optional[uuid.UUID]:
    """
    Resolves the department_id associated with a user based on their profile.
    - ADMIN: None (global access)
    - STUDENT: Resolved from Student profile
    - FACULTY / HOD: Resolved from Faculty profile
    """
    if user.role == UserRole.ADMIN.value:
        return None
    elif user.role == UserRole.STUDENT.value:
        stmt = select(Student.department_id).where(Student.user_id == user.id)
        return db.execute(stmt).scalar_one_or_none()
    elif user.role in (UserRole.FACULTY.value, UserRole.HOD.value):
        stmt = select(Faculty.department_id).where(Faculty.user_id == user.id)
        return db.execute(stmt).scalar_one_or_none()
    return None
