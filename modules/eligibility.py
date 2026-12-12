"""Automatic eligibility evaluation engine for campus placement drives."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import Application, PlacementDrive, Student
from utils.validators import standardize_branch


@dataclass
class EligibilityResult:
    """Detailed eligibility evaluation result with per-criterion explanations."""

    is_eligible: bool
    passed_reasons: list[str]
    failed_reasons: list[str]

    @property
    def summary_reasons(self) -> list[str]:
        """Return failed reasons if ineligible, otherwise passed reasons."""
        return self.failed_reasons if not self.is_eligible else self.passed_reasons


def parse_eligible_branches(branches_str: str | None) -> list[str]:
    """Parse comma-separated branch criteria into standardized codes."""
    if not branches_str:
        return []
    parts = [p.strip() for p in branches_str.split(",") if p.strip()]
    if any(p.upper() == "ALL" for p in parts):
        return ["ALL"]
    return [standardize_branch(p) for p in parts]


def parse_required_skills(skills_str: str | None) -> list[str]:
    """Parse comma-separated required skills into normalized lowercase names."""
    if not skills_str:
        return []
    return [s.strip() for s in skills_str.split(",") if s.strip()]


def evaluate_eligibility(
    student: Student,
    drive: PlacementDrive,
    *,
    reference_date: date | None = None,
) -> EligibilityResult:
    """Compare student profile against all placement drive eligibility requirements."""
    today = reference_date or date.today()
    passed: list[str] = []
    failed: list[str] = []

    # 1. Drive status & deadline
    if drive.status != "Open":
        failed.append(f"Drive status is '{drive.status}' (must be 'Open').")
    else:
        passed.append("Drive is currently Open.")

    if drive.application_deadline < today:
        failed.append(
            f"Application deadline ({drive.application_deadline.isoformat()}) has passed."
        )
    else:
        passed.append(f"Deadline ({drive.application_deadline.isoformat()}) is active.")

    # 2. Minimum CGPA
    student_cgpa = float(student.cgpa)
    min_cgpa = float(drive.min_cgpa)
    if student_cgpa < min_cgpa:
        failed.append(f"CGPA {student_cgpa:.2f} is below required minimum {min_cgpa:.2f}.")
    else:
        passed.append(f"CGPA {student_cgpa:.2f} meets minimum {min_cgpa:.2f}.")

    # 3. Maximum active backlogs
    if int(student.backlogs) > int(drive.max_backlogs):
        failed.append(
            f"Active backlogs ({student.backlogs}) exceed maximum allowed ({drive.max_backlogs})."
        )
    else:
        passed.append(
            f"Active backlogs ({student.backlogs}) within limit ({drive.max_backlogs})."
        )

    # 4. Eligible branches
    allowed_branches = parse_eligible_branches(drive.eligible_branches)
    student_branch = standardize_branch(student.branch)
    if "ALL" not in allowed_branches and student_branch not in allowed_branches:
        failed.append(
            f"Branch '{student_branch}' is not in eligible branches ({', '.join(allowed_branches)})."
        )
    else:
        passed.append(f"Branch '{student_branch}' is eligible.")

    # 5. Graduation year
    if int(student.graduation_year) != int(drive.eligible_graduation_year):
        failed.append(
            f"Graduation year {student.graduation_year} does not match required "
            f"{drive.eligible_graduation_year}."
        )
    else:
        passed.append(f"Graduation year {student.graduation_year} matches.")

    # 6. Drive-specific: Minimum internships
    if int(drive.min_internships) > 0:
        if int(student.internships_count) < int(drive.min_internships):
            failed.append(
                f"Internships ({student.internships_count}) fewer than required ({drive.min_internships})."
            )
        else:
            passed.append(
                f"Internships ({student.internships_count}) meet minimum ({drive.min_internships})."
            )

    # 7. Drive-specific: Minimum aptitude score
    min_apt = float(drive.min_aptitude_score or 0)
    if min_apt > 0:
        stu_apt = float(student.aptitude_score) if student.aptitude_score is not None else 0.0
        if stu_apt < min_apt:
            failed.append(
                f"Aptitude score ({stu_apt:.1f}) is below minimum ({min_apt:.1f})."
            )
        else:
            passed.append(f"Aptitude score ({stu_apt:.1f}) meets minimum ({min_apt:.1f}).")

    # 8. Drive-specific: Required skills
    required_skills = parse_required_skills(drive.required_skills)
    if required_skills:
        student_skill_names = {s.skill_name.strip().lower() for s in (student.skills or [])}
        missing_skills = [
            req for req in required_skills if req.lower() not in student_skill_names
        ]
        if missing_skills:
            failed.append(f"Missing required skill(s): {', '.join(missing_skills)}.")
        else:
            passed.append(f"Has required skill(s): {', '.join(required_skills)}.")

    return EligibilityResult(
        is_eligible=len(failed) == 0,
        passed_reasons=passed,
        failed_reasons=failed,
    )


def get_student_drive_overview(session: Session, student_id: int) -> list[dict]:
    """Return all placement drives annotated with company, eligibility, and application status."""
    student = session.execute(
        select(Student)
        .options(selectinload(Student.skills), selectinload(Student.applications))
        .where(Student.id == student_id)
    ).scalar_one_or_none()
    if student is None:
        return []

    drives = session.execute(
        select(PlacementDrive)
        .options(selectinload(PlacementDrive.company))
        .order_by(PlacementDrive.drive_date.asc())
    ).scalars().all()

    app_by_drive: dict[int, Application] = {app.drive_id: app for app in student.applications}

    rows: list[dict] = []
    for drive in drives:
        elig = evaluate_eligibility(student, drive)
        app = app_by_drive.get(drive.id)
        rows.append(
            {
                "drive": drive,
                "company": drive.company,
                "eligibility": elig,
                "application": app,
            }
        )
    return rows


def count_eligible_students_for_open_drives(session: Session) -> int:
    """Count distinct students eligible for at least one currently Open drive."""
    open_drives = session.execute(
        select(PlacementDrive).where(PlacementDrive.status == "Open")
    ).scalars().all()
    if not open_drives:
        return 0

    students = session.execute(
        select(Student).options(selectinload(Student.skills))
    ).scalars().all()

    eligible_count = 0
    for student in students:
        if any(evaluate_eligibility(student, drive).is_eligible for drive in open_drives):
            eligible_count += 1
    return eligible_count
