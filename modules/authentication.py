"""Authentication, password hashing, registration, and role-based session helpers."""

from __future__ import annotations

import bcrypt
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from database.models import Admin, Student
from utils.validators import (
    standardize_branch,
    validate_backlogs,
    validate_cgpa,
    validate_email,
    validate_graduation_year,
    validate_password,
)


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt with a fresh salt."""
    if not password:
        raise ValueError("Password cannot be empty.")
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def authenticate_student(session: Session, identifier: str, password: str) -> Student | None:
    """Authenticate a student by email or roll number."""
    cleaned = (identifier or "").strip()
    if not cleaned or not password:
        return None
    stmt = select(Student).where(
        or_(Student.email.ilike(cleaned), Student.roll_number.ilike(cleaned))
    )
    student = session.execute(stmt).scalar_one_or_none()
    if student is None:
        return None
    if not verify_password(password, student.password_hash):
        return None
    return student


def authenticate_admin(session: Session, identifier: str, password: str) -> Admin | None:
    """Authenticate an admin by email or username."""
    cleaned = (identifier or "").strip()
    if not cleaned or not password:
        return None
    stmt = select(Admin).where(
        or_(Admin.email.ilike(cleaned), Admin.username.ilike(cleaned))
    )
    admin = session.execute(stmt).scalar_one_or_none()
    if admin is None:
        return None
    if not verify_password(password, admin.password_hash):
        return None
    return admin


def register_student(
    session: Session,
    *,
    roll_number: str,
    full_name: str,
    email: str,
    password: str,
    branch: str,
    cgpa: float,
    graduation_year: int,
    backlogs: int = 0,
    internships_count: int = 0,
    aptitude_score: float | None = None,
) -> tuple[bool, str, Student | None]:
    """Validate and register a new student account."""
    roll_clean = (roll_number or "").strip().upper()
    name_clean = " ".join((full_name or "").strip().split())
    email_clean = (email or "").strip().lower()

    if not roll_clean:
        return False, "Roll number is required.", None
    if not name_clean:
        return False, "Full name is required.", None

    for validator_result in (
        validate_email(email_clean),
        validate_password(password),
        validate_cgpa(cgpa),
        validate_graduation_year(graduation_year),
        validate_backlogs(backlogs),
    ):
        ok, msg = validator_result
        if not ok:
            return False, msg, None

    existing = session.execute(
        select(Student).where(
            or_(Student.email.ilike(email_clean), Student.roll_number.ilike(roll_clean))
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False, "A student with this email or roll number already exists.", None

    student = Student(
        roll_number=roll_clean,
        full_name=name_clean,
        email=email_clean,
        password_hash=hash_password(password),
        branch=standardize_branch(branch),
        cgpa=round(float(cgpa), 2),
        graduation_year=int(graduation_year),
        backlogs=int(backlogs),
        internships_count=max(0, int(internships_count)),
        aptitude_score=round(float(aptitude_score), 2) if aptitude_score is not None else None,
        source_dataset="manual_registration",
        is_demo=False,
    )
    session.add(student)
    session.flush()
    return True, "Student registration successful.", student


def register_admin(
    session: Session,
    *,
    username: str,
    full_name: str,
    email: str,
    password: str,
    department: str = "Training & Placement Cell",
) -> tuple[bool, str, Admin | None]:
    """Validate and register a new administrator account."""
    username_clean = (username or "").strip().lower()
    name_clean = " ".join((full_name or "").strip().split())
    email_clean = (email or "").strip().lower()

    if not username_clean:
        return False, "Username is required.", None
    if not name_clean:
        return False, "Full name is required.", None

    for ok, msg in (validate_email(email_clean), validate_password(password)):
        if not ok:
            return False, msg, None

    existing = session.execute(
        select(Admin).where(
            or_(Admin.email.ilike(email_clean), Admin.username.ilike(username_clean))
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False, "An admin with this username or email already exists.", None

    admin = Admin(
        username=username_clean,
        full_name=name_clean,
        email=email_clean,
        password_hash=hash_password(password),
        department=(department or "Training & Placement Cell").strip(),
        is_demo=False,
    )
    session.add(admin)
    session.flush()
    return True, "Admin registration successful.", admin
