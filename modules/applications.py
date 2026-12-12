"""Student application submission and admin status management."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from config import APPLICATION_STATUSES
from database.models import Application, Company, PlacementDrive, Student
from modules.eligibility import evaluate_eligibility


def submit_application(
    session: Session,
    *,
    student_id: int,
    drive_id: int,
    remarks: str | None = None,
) -> tuple[bool, str, Application | None]:
    """Submit a student application after enforcing eligibility and duplicate checks."""
    student = session.execute(
        select(Student)
        .options(selectinload(Student.skills))
        .where(Student.id == student_id)
    ).scalar_one_or_none()
    if student is None:
        return False, "Student account not found.", None

    drive = session.execute(
        select(PlacementDrive)
        .options(selectinload(PlacementDrive.company))
        .where(PlacementDrive.id == drive_id)
    ).scalar_one_or_none()
    if drive is None:
        return False, "Placement drive not found.", None

    existing = session.execute(
        select(Application).where(
            Application.student_id == student_id,
            Application.drive_id == drive_id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False, f"You have already applied to this drive (status: {existing.status}).", None

    eligibility = evaluate_eligibility(student, drive)
    if not eligibility.is_eligible:
        reason_text = "; ".join(eligibility.failed_reasons)
        return False, f"Application blocked — ineligible: {reason_text}", None

    app = Application(
        student_id=student_id,
        drive_id=drive_id,
        status="Applied",
        eligibility_verified=True,
        remarks=(remarks or "").strip() or None,
        is_demo=False,
    )
    session.add(app)
    session.flush()
    return True, f"Application submitted for {drive.company.name} — {drive.title}.", app


def withdraw_application(
    session: Session, *, student_id: int, application_id: int
) -> tuple[bool, str]:
    """Allow a student to withdraw an active application before selection/rejection."""
    app = session.execute(
        select(Application).where(
            Application.id == application_id,
            Application.student_id == student_id,
        )
    ).scalar_one_or_none()
    if app is None:
        return False, "Application not found."
    if app.status in {"Selected", "Rejected", "Withdrawn"}:
        return False, f"Cannot withdraw an application with status '{app.status}'."
    app.status = "Withdrawn"
    session.flush()
    return True, "Application withdrawn."


def list_applications(
    session: Session,
    *,
    drive_id: int | None = None,
    student_id: int | None = None,
    company_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[Application]:
    """Return applications with student, drive, and company relationships preloaded."""
    stmt = (
        select(Application)
        .options(
            selectinload(Application.student),
            selectinload(Application.drive).selectinload(PlacementDrive.company),
        )
    )
    if drive_id is not None:
        stmt = stmt.where(Application.drive_id == drive_id)
    if student_id is not None:
        stmt = stmt.where(Application.student_id == student_id)
    if company_id is not None:
        stmt = stmt.join(PlacementDrive).where(PlacementDrive.company_id == company_id)
    if status and status != "All":
        stmt = stmt.where(Application.status == status)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = (
            stmt.join(Student)
            .join(PlacementDrive, Application.drive_id == PlacementDrive.id)
            .join(Company, PlacementDrive.company_id == Company.id)
            .where(
                or_(
                    Student.full_name.ilike(term),
                    Student.roll_number.ilike(term),
                    PlacementDrive.title.ilike(term),
                    Company.name.ilike(term),
                )
            )
        )
    stmt = stmt.order_by(Application.applied_at.desc(), Application.id.desc())
    return list(session.execute(stmt).scalars().all())


def update_application_status(
    session: Session,
    *,
    application_id: int,
    new_status: str,
    remarks: str | None = None,
) -> tuple[bool, str]:
    """Update an application status and synchronize student placement outcome."""
    if new_status not in APPLICATION_STATUSES:
        return False, f"Invalid application status '{new_status}'."

    app = session.execute(
        select(Application)
        .options(selectinload(Application.student), selectinload(Application.drive))
        .where(Application.id == application_id)
    ).scalar_one_or_none()
    if app is None:
        return False, "Application not found."

    app.status = new_status
    if remarks is not None:
        app.remarks = remarks.strip() or None
    session.flush()

    # Keep student.is_placed and placed_package_lpa synchronized with Selected applications
    selected_apps = session.execute(
        select(Application)
        .options(selectinload(Application.drive))
        .where(
            Application.student_id == app.student_id,
            Application.status == "Selected",
        )
    ).scalars().all()

    if selected_apps:
        max_pkg = max(float(a.drive.package_lpa) for a in selected_apps)
        app.student.is_placed = True
        existing_pkg = (
            float(app.student.placed_package_lpa)
            if app.student.placed_package_lpa is not None
            else 0.0
        )
        app.student.placed_package_lpa = round(max(existing_pkg, max_pkg), 2)
    else:
        # Only reset if student's placement came from applications; preserve historical dataset flags
        if app.student.source_dataset in {"manual_registration", "admin_entry"}:
            app.student.is_placed = False
            app.student.placed_package_lpa = None

    session.flush()
    return True, f"Application #{app.id} updated to '{new_status}'."
