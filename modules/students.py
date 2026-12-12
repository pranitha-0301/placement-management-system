"""Student profile, skills, and certifications data-access and service operations."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from database.models import Certification, Student, StudentSkill
from modules.authentication import hash_password
from utils.validators import (
    standardize_branch,
    validate_backlogs,
    validate_cgpa,
    validate_email,
    validate_graduation_year,
    validate_package_lpa,
    validate_password,
)


def _compute_proficiency_level(score: float) -> str:
    if score >= 8.0:
        return "Advanced"
    if score >= 5.0:
        return "Intermediate"
    return "Beginner"


def get_student_by_id(session: Session, student_id: int) -> Student | None:
    """Fetch a student with eager-loaded skills, certifications, and applications."""
    stmt = (
        select(Student)
        .options(
            selectinload(Student.skills),
            selectinload(Student.certifications),
            selectinload(Student.applications),
        )
        .where(Student.id == student_id)
    )
    return session.execute(stmt).scalar_one_or_none()


def list_students(
    session: Session,
    *,
    search: str | None = None,
    branch: str | None = None,
    graduation_year: int | None = None,
    min_cgpa: float | None = None,
    max_backlogs: int | None = None,
    placement_filter: str | None = None,
    limit: int = 500,
) -> list[Student]:
    """Query students from PostgreSQL with optional search and academic filters."""
    stmt = select(Student).options(
        selectinload(Student.skills),
        selectinload(Student.certifications),
    )

    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(term),
                Student.roll_number.ilike(term),
                Student.email.ilike(term),
            )
        )
    if branch and branch != "All":
        stmt = stmt.where(Student.branch == standardize_branch(branch))
    if graduation_year is not None:
        stmt = stmt.where(Student.graduation_year == int(graduation_year))
    if min_cgpa is not None:
        stmt = stmt.where(Student.cgpa >= float(min_cgpa))
    if max_backlogs is not None:
        stmt = stmt.where(Student.backlogs <= int(max_backlogs))
    if placement_filter == "Placed":
        stmt = stmt.where(Student.is_placed.is_(True))
    elif placement_filter == "Unplaced":
        stmt = stmt.where(Student.is_placed.is_(False))

    stmt = stmt.order_by(Student.cgpa.desc(), Student.id.asc()).limit(limit)
    return list(session.execute(stmt).scalars().all())


def update_student_permitted_profile(
    session: Session,
    student_id: int,
    *,
    full_name: str,
    internships_count: int,
    projects_count: int,
    hackathons_count: int,
    work_experience: bool,
) -> tuple[bool, str]:
    """Allow a student to update permitted non-verified profile fields."""
    student = session.get(Student, student_id)
    if student is None:
        return False, "Student record not found."

    cleaned_name = " ".join((full_name or "").strip().split())
    if not cleaned_name:
        return False, "Full name cannot be empty."

    student.full_name = cleaned_name
    student.internships_count = max(0, int(internships_count))
    student.projects_count = max(0, int(projects_count))
    student.hackathons_count = max(0, int(hackathons_count))
    student.work_experience = bool(work_experience)
    session.flush()
    return True, "Profile updated successfully."


def admin_create_student(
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
    projects_count: int = 0,
    aptitude_score: float | None = None,
    is_placed: bool = False,
    placed_package_lpa: float | None = None,
) -> tuple[bool, str, Student | None]:
    """Create a student account from the Admin dashboard."""
    roll_clean = (roll_number or "").strip().upper()
    name_clean = " ".join((full_name or "").strip().split())
    email_clean = (email or "").strip().lower()

    if not roll_clean or not name_clean:
        return False, "Roll number and full name are required.", None

    for ok, msg in (
        validate_email(email_clean),
        validate_password(password),
        validate_cgpa(cgpa),
        validate_graduation_year(graduation_year),
        validate_backlogs(backlogs),
        validate_package_lpa(placed_package_lpa),
    ):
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
        projects_count=max(0, int(projects_count)),
        aptitude_score=round(float(aptitude_score), 2) if aptitude_score is not None else None,
        is_placed=bool(is_placed),
        placed_package_lpa=(
            round(float(placed_package_lpa), 2)
            if is_placed and placed_package_lpa is not None
            else None
        ),
        source_dataset="admin_entry",
        is_demo=False,
    )
    session.add(student)
    session.flush()
    return True, f"Student {roll_clean} created successfully.", student


def admin_update_student(
    session: Session,
    student_id: int,
    *,
    full_name: str,
    branch: str,
    cgpa: float,
    graduation_year: int,
    backlogs: int,
    internships_count: int,
    aptitude_score: float | None,
    is_placed: bool,
    placed_package_lpa: float | None,
) -> tuple[bool, str]:
    """Update student academic and placement fields from the Admin dashboard."""
    student = session.get(Student, student_id)
    if student is None:
        return False, "Student not found."

    name_clean = " ".join((full_name or "").strip().split())
    if not name_clean:
        return False, "Full name is required."

    for ok, msg in (
        validate_cgpa(cgpa),
        validate_graduation_year(graduation_year),
        validate_backlogs(backlogs),
        validate_package_lpa(placed_package_lpa),
    ):
        if not ok:
            return False, msg

    student.full_name = name_clean
    student.branch = standardize_branch(branch)
    student.cgpa = round(float(cgpa), 2)
    student.graduation_year = int(graduation_year)
    student.backlogs = int(backlogs)
    student.internships_count = max(0, int(internships_count))
    student.aptitude_score = round(float(aptitude_score), 2) if aptitude_score is not None else None
    student.is_placed = bool(is_placed)
    student.placed_package_lpa = (
        round(float(placed_package_lpa), 2)
        if is_placed and placed_package_lpa is not None
        else None
    )
    session.flush()
    return True, "Student record updated."


def delete_student(session: Session, student_id: int) -> tuple[bool, str]:
    """Delete a student record by ID."""
    student = session.get(Student, student_id)
    if student is None:
        return False, "Student not found."
    session.delete(student)
    session.flush()
    return True, "Student deleted successfully."


def upsert_student_skill(
    session: Session,
    student_id: int,
    *,
    skill_name: str,
    proficiency_score: float,
) -> tuple[bool, str]:
    """Add or update a student's skill proficiency."""
    cleaned_skill = " ".join((skill_name or "").strip().split())
    if not cleaned_skill:
        return False, "Skill name is required."
    score = float(proficiency_score)
    if not (0.0 <= score <= 10.0):
        return False, "Proficiency score must be between 0.0 and 10.0."

    existing = session.execute(
        select(StudentSkill).where(
            StudentSkill.student_id == student_id,
            StudentSkill.skill_name.ilike(cleaned_skill),
        )
    ).scalar_one_or_none()

    level = _compute_proficiency_level(score)
    if existing is not None:
        existing.proficiency_score = round(score, 2)
        existing.proficiency_level = level
        session.flush()
        return True, f"Updated skill '{existing.skill_name}'."

    skill = StudentSkill(
        student_id=student_id,
        skill_name=cleaned_skill,
        proficiency_score=round(score, 2),
        proficiency_level=level,
    )
    session.add(skill)
    session.flush()
    return True, f"Added skill '{cleaned_skill}'."


def delete_student_skill(session: Session, student_id: int, skill_id: int) -> tuple[bool, str]:
    """Remove a skill belonging to the given student."""
    skill = session.execute(
        select(StudentSkill).where(
            StudentSkill.id == skill_id,
            StudentSkill.student_id == student_id,
        )
    ).scalar_one_or_none()
    if skill is None:
        return False, "Skill not found."
    session.delete(skill)
    session.flush()
    return True, f"Removed skill '{skill.skill_name}'."


def add_student_certification(
    session: Session,
    student_id: int,
    *,
    title: str,
    issuing_organization: str,
    credential_id: str | None = None,
    issue_year: int | None = None,
) -> tuple[bool, str]:
    """Add a certification record for a student."""
    title_clean = " ".join((title or "").strip().split())
    org_clean = " ".join((issuing_organization or "").strip().split())
    if not title_clean or not org_clean:
        return False, "Certification title and issuing organization are required."

    existing = session.execute(
        select(Certification).where(
            Certification.student_id == student_id,
            Certification.title.ilike(title_clean),
            Certification.issuing_organization.ilike(org_clean),
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False, "This certification is already listed on your profile."

    cert = Certification(
        student_id=student_id,
        title=title_clean,
        issuing_organization=org_clean,
        credential_id=(credential_id or "").strip() or None,
        issue_year=int(issue_year) if issue_year else None,
    )
    session.add(cert)
    session.flush()
    return True, f"Added certification '{title_clean}'."


def delete_student_certification(
    session: Session, student_id: int, cert_id: int
) -> tuple[bool, str]:
    """Delete a certification belonging to the given student."""
    cert = session.execute(
        select(Certification).where(
            Certification.id == cert_id,
            Certification.student_id == student_id,
        )
    ).scalar_one_or_none()
    if cert is None:
        return False, "Certification not found."
    session.delete(cert)
    session.flush()
    return True, f"Removed certification '{cert.title}'."
