"""Placement drive management operations."""

from __future__ import annotations

from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from config import DRIVE_STATUSES
from database.models import Company, PlacementDrive
from utils.validators import (
    standardize_branch,
    validate_backlogs,
    validate_cgpa,
    validate_graduation_year,
    validate_package_lpa,
)


def list_drives(
    session: Session,
    *,
    status: str | None = None,
    company_id: int | None = None,
    graduation_year: int | None = None,
    search: str | None = None,
) -> list[PlacementDrive]:
    """Return placement drives with company and application counts preloaded."""
    stmt = select(PlacementDrive).options(
        selectinload(PlacementDrive.company),
        selectinload(PlacementDrive.applications),
    )
    if status and status != "All":
        stmt = stmt.where(PlacementDrive.status == status)
    if company_id is not None:
        stmt = stmt.where(PlacementDrive.company_id == company_id)
    if graduation_year is not None:
        stmt = stmt.where(PlacementDrive.eligible_graduation_year == int(graduation_year))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.join(Company).where(
            or_(
                PlacementDrive.title.ilike(term),
                PlacementDrive.job_role.ilike(term),
                Company.name.ilike(term),
            )
        )
    stmt = stmt.order_by(PlacementDrive.drive_date.asc(), PlacementDrive.id.desc())
    return list(session.execute(stmt).scalars().all())


def _normalize_branches_input(branches: list[str] | str) -> str:
    if isinstance(branches, str):
        items = [b.strip() for b in branches.split(",") if b.strip()]
    else:
        items = [str(b).strip() for b in branches if str(b).strip()]
    if not items or any(item.upper() == "ALL" for item in items):
        return "ALL"
    standardized = sorted({standardize_branch(item) for item in items})
    return ",".join(standardized)


def create_drive(
    session: Session,
    *,
    company_id: int,
    title: str,
    job_role: str,
    package_lpa: float,
    min_cgpa: float,
    max_backlogs: int,
    eligible_branches: list[str] | str,
    eligible_graduation_year: int,
    drive_date: date,
    application_deadline: date,
    min_internships: int = 0,
    min_aptitude_score: float = 0.0,
    required_skills: str | None = None,
    status: str = "Open",
    description: str | None = None,
    created_by_admin_id: int | None = None,
    is_demo: bool = False,
) -> tuple[bool, str, PlacementDrive | None]:
    """Validate and create a new campus placement drive."""
    company = session.get(Company, company_id)
    if company is None:
        return False, "Selected company does not exist.", None

    title_clean = " ".join((title or "").strip().split())
    role_clean = " ".join((job_role or "").strip().split())
    if not title_clean or not role_clean:
        return False, "Drive title and job role are required.", None
    if status not in DRIVE_STATUSES:
        return False, f"Invalid drive status '{status}'.", None

    for ok, msg in (
        validate_cgpa(min_cgpa),
        validate_backlogs(max_backlogs),
        validate_graduation_year(eligible_graduation_year),
        validate_package_lpa(package_lpa),
    ):
        if not ok:
            return False, msg, None

    if application_deadline > drive_date:
        return False, "Application deadline cannot be after the drive date.", None

    drive = PlacementDrive(
        company_id=company_id,
        title=title_clean,
        job_role=role_clean,
        package_lpa=round(float(package_lpa), 2),
        min_cgpa=round(float(min_cgpa), 2),
        max_backlogs=int(max_backlogs),
        eligible_branches=_normalize_branches_input(eligible_branches),
        eligible_graduation_year=int(eligible_graduation_year),
        min_internships=max(0, int(min_internships)),
        min_aptitude_score=max(0.0, round(float(min_aptitude_score), 2)),
        required_skills=(required_skills or "").strip() or None,
        drive_date=drive_date,
        application_deadline=application_deadline,
        status=status,
        description=(description or "").strip() or None,
        created_by_admin_id=created_by_admin_id,
        is_demo=is_demo,
    )
    session.add(drive)
    session.flush()
    return True, f"Placement drive '{title_clean}' created successfully.", drive


def update_drive(
    session: Session,
    drive_id: int,
    *,
    min_cgpa: float,
    max_backlogs: int,
    eligible_branches: list[str] | str,
    eligible_graduation_year: int,
    min_internships: int,
    min_aptitude_score: float,
    required_skills: str | None,
    status: str,
    package_lpa: float,
    application_deadline: date,
    drive_date: date,
) -> tuple[bool, str]:
    """Update eligibility requirements and schedule for an existing drive."""
    drive = session.get(PlacementDrive, drive_id)
    if drive is None:
        return False, "Placement drive not found."
    if status not in DRIVE_STATUSES:
        return False, f"Invalid status '{status}'."

    for ok, msg in (
        validate_cgpa(min_cgpa),
        validate_backlogs(max_backlogs),
        validate_graduation_year(eligible_graduation_year),
        validate_package_lpa(package_lpa),
    ):
        if not ok:
            return False, msg

    if application_deadline > drive_date:
        return False, "Application deadline cannot be after the drive date."

    drive.min_cgpa = round(float(min_cgpa), 2)
    drive.max_backlogs = int(max_backlogs)
    drive.eligible_branches = _normalize_branches_input(eligible_branches)
    drive.eligible_graduation_year = int(eligible_graduation_year)
    drive.min_internships = max(0, int(min_internships))
    drive.min_aptitude_score = max(0.0, round(float(min_aptitude_score), 2))
    drive.required_skills = (required_skills or "").strip() or None
    drive.status = status
    drive.package_lpa = round(float(package_lpa), 2)
    drive.application_deadline = application_deadline
    drive.drive_date = drive_date
    session.flush()
    return True, "Placement drive updated."


def delete_drive(session: Session, drive_id: int) -> tuple[bool, str]:
    """Delete a placement drive."""
    drive = session.get(PlacementDrive, drive_id)
    if drive is None:
        return False, "Placement drive not found."
    title = drive.title
    session.delete(drive)
    session.flush()
    return True, f"Placement drive '{title}' deleted."
