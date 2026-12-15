"""Student achievement submission, secure document storage, and admin verification service."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from config import (
    ACHIEVEMENT_CATEGORIES,
    SECURE_UPLOAD_DIR,
    VERIFICATION_METHODS,
    VERIFICATION_STATUSES,
)
from database.models import (
    AchievementVerification,
    AchievementVerificationAudit,
    Admin,
    Student,
)
from utils.validators import (
    validate_uploaded_achievement_file,
    validate_verification_url,
)

ADMIN_ACTION_TO_STATUS: dict[str, str] = {
    "Verify": "Verified",
    "Reject": "Rejected",
    "Request More Information": "More Information Required",
}


def _sanitize_original_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:200] or "document"


def _resolve_storage_root(storage_dir: Path | None = None) -> Path:
    root = (storage_dir or SECURE_UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _save_secure_document(
    student_id: int,
    filename: str,
    file_bytes: bytes,
    *,
    storage_dir: Path | None = None,
) -> tuple[str, str]:
    """Persist validated document bytes outside public directories with a randomized name."""
    root = _resolve_storage_root(storage_dir)
    sanitized_name = _sanitize_original_filename(filename)
    ext = Path(sanitized_name).suffix.lower()
    student_subdir = f"student_{int(student_id)}"
    target_dir = (root / student_subdir).resolve()
    if not target_dir.is_relative_to(root):
        raise ValueError("Invalid storage subdirectory.")
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{ext}"
    full_path = (target_dir / stored_filename).resolve()
    if not full_path.is_relative_to(root):
        raise ValueError("Invalid target file path.")

    full_path.write_bytes(file_bytes)
    rel_path = f"{student_subdir}/{stored_filename}"
    return rel_path, sanitized_name


def _resolve_document_path(relative_path: str, *, storage_dir: Path | None = None) -> Path:
    root = _resolve_storage_root(storage_dir)
    target = (root / relative_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Unauthorized document path traversal attempt.")
    return target


def submit_achievement(
    session: Session,
    *,
    student_id: int,
    achievement_type: str,
    title: str,
    organization: str,
    completion_date: date,
    certificate_id: str | None = None,
    verification_url: str | None = None,
    document_name: str | None,
    document_bytes: bytes | None,
    student_notes: str | None = None,
    storage_dir: Path | None = None,
) -> tuple[bool, str, AchievementVerification | None]:
    """Submit a new student achievement for admin verification (always Pending Verification)."""
    student = session.get(Student, student_id)
    if student is None:
        return False, "Student account not found.", None

    category_clean = (achievement_type or "").strip()
    if category_clean not in ACHIEVEMENT_CATEGORIES:
        return (
            False,
            f"Invalid achievement category '{category_clean}'. Allowed: {', '.join(ACHIEVEMENT_CATEGORIES)}.",
            None,
        )

    title_clean = " ".join((title or "").strip().split())
    org_clean = " ".join((organization or "").strip().split())
    if not title_clean or not org_clean:
        return False, "Achievement title and issuing organization are required.", None

    if not isinstance(completion_date, date):
        return False, "Valid completion date is required.", None
    if completion_date > date.today():
        return False, "Completion date cannot be in the future.", None

    url_ok, url_msg = validate_verification_url(verification_url)
    if not url_ok:
        return False, url_msg, None

    file_ok, file_msg, mime_type = validate_uploaded_achievement_file(document_name, document_bytes)
    if not file_ok or document_bytes is None or not document_name:
        return False, file_msg, None

    rel_path, sanitized_name = _save_secure_document(
        student_id, document_name, document_bytes, storage_dir=storage_dir
    )

    record = AchievementVerification(
        student_id=student_id,
        achievement_type=category_clean,
        title=title_clean,
        organization=org_clean,
        completion_date=completion_date,
        certificate_id=(certificate_id or "").strip() or None,
        verification_url=(verification_url or "").strip() or None,
        document_path=rel_path,
        document_original_name=sanitized_name,
        document_mime_type=mime_type,
        document_size_bytes=len(document_bytes),
        student_notes=(student_notes or "").strip() or None,
        verification_method=None,
        status="Pending Verification",
        admin_id=None,
        admin_remarks=None,
        reviewed_at=None,
    )
    session.add(record)
    session.flush()

    session.add(
        AchievementVerificationAudit(
            verification_id=record.verification_id,
            actor_role="student",
            actor_id=student_id,
            action="Submitted",
            previous_status=None,
            new_status="Pending Verification",
            verification_method=None,
            remarks=(student_notes or "").strip() or "Initial achievement submission.",
        )
    )
    session.flush()
    return True, f"Achievement '{title_clean}' submitted for verification.", record


def provide_additional_achievement_info(
    session: Session,
    *,
    verification_id: int,
    student_id: int,
    student_notes: str,
    certificate_id: str | None = None,
    verification_url: str | None = None,
    document_name: str | None = None,
    document_bytes: bytes | None = None,
    storage_dir: Path | None = None,
) -> tuple[bool, str]:
    """Allow the owning student to submit requested clarification without altering verification outcomes."""
    record = session.get(AchievementVerification, verification_id)
    if record is None:
        return False, "Achievement submission not found."

    if int(record.student_id) != int(student_id):
        return False, "Unauthorized: You cannot modify another student's achievement."

    if record.status != "More Information Required":
        return (
            False,
            f"Additional information can only be submitted when status is 'More Information Required' "
            f"(current status: '{record.status}').",
        )

    notes_clean = (student_notes or "").strip()
    has_new_file = bool(document_name and document_bytes is not None)
    if not notes_clean and not has_new_file:
        return False, "Please provide additional explanation or upload an updated supporting document."

    if verification_url is not None:
        url_ok, url_msg = validate_verification_url(verification_url)
        if not url_ok:
            return False, url_msg
        record.verification_url = verification_url.strip() or None

    if certificate_id is not None:
        record.certificate_id = certificate_id.strip() or None

    old_path: str | None = None
    if has_new_file and document_name and document_bytes is not None:
        file_ok, file_msg, mime_type = validate_uploaded_achievement_file(
            document_name, document_bytes
        )
        if not file_ok:
            return False, file_msg
        old_path = record.document_path
        rel_path, sanitized_name = _save_secure_document(
            student_id, document_name, document_bytes, storage_dir=storage_dir
        )
        record.document_path = rel_path
        record.document_original_name = sanitized_name
        record.document_mime_type = mime_type
        record.document_size_bytes = len(document_bytes)

    if notes_clean:
        record.student_notes = notes_clean

    prev_status = record.status
    record.status = "Pending Verification"
    session.flush()

    session.add(
        AchievementVerificationAudit(
            verification_id=record.verification_id,
            actor_role="student",
            actor_id=student_id,
            action="Additional Info Provided",
            previous_status=prev_status,
            new_status="Pending Verification",
            verification_method=None,
            remarks=notes_clean or "Updated supporting document uploaded.",
        )
    )
    session.flush()

    if old_path:
        try:
            old_full = _resolve_document_path(old_path, storage_dir=storage_dir)
            if old_full.exists() and old_full.is_file():
                old_full.unlink()
        except OSError:
            pass

    return True, "Additional information submitted. Status returned to Pending Verification."


def review_achievement(
    session: Session,
    *,
    verification_id: int,
    admin_id: int,
    action: str,
    verification_method: str | None = None,
    admin_remarks: str | None = None,
) -> tuple[bool, str]:
    """Admin-only decision workflow: Verify, Reject, or Request More Information."""
    admin = session.get(Admin, admin_id)
    if admin is None:
        return False, "Unauthorized: Only an authenticated administrator can review achievements."

    if action not in ADMIN_ACTION_TO_STATUS:
        return False, f"Invalid review action '{action}'."

    record = session.get(AchievementVerification, verification_id)
    if record is None:
        return False, "Achievement verification record not found."

    new_status = ADMIN_ACTION_TO_STATUS[action]
    remarks_clean = (admin_remarks or "").strip()
    method_clean = (verification_method or "").strip() or None

    if new_status == "Verified":
        if not method_clean or method_clean not in VERIFICATION_METHODS:
            return (
                False,
                "Please select a valid verification method based on reviewed evidence before verifying.",
            )
    else:
        if not remarks_clean:
            return (
                False,
                f"Admin remarks are required when choosing '{action}'.",
            )
        if method_clean is not None and method_clean not in VERIFICATION_METHODS:
            return False, "Invalid verification method selected."

    prev_status = record.status
    record.status = new_status
    record.admin_id = admin_id
    record.verification_method = method_clean
    record.admin_remarks = remarks_clean or None
    record.reviewed_at = datetime.now(timezone.utc)
    session.flush()

    session.add(
        AchievementVerificationAudit(
            verification_id=record.verification_id,
            actor_role="admin",
            actor_id=admin_id,
            action=action,
            previous_status=prev_status,
            new_status=new_status,
            verification_method=method_clean,
            remarks=remarks_clean or f"Verified via {method_clean}.",
        )
    )
    session.flush()
    return True, f"Submission #{record.verification_id} marked as '{new_status}'."


def get_achievement_document(
    session: Session,
    *,
    verification_id: int,
    actor_role: str,
    actor_id: int,
    storage_dir: Path | None = None,
) -> tuple[bool, str, bytes | None, str | None, str | None]:
    """Authorize and read an uploaded achievement document for an admin or owning student."""
    record = session.get(AchievementVerification, verification_id)
    if record is None:
        return False, "Achievement record not found.", None, None, None

    if actor_role == "admin":
        if session.get(Admin, actor_id) is None:
            return False, "Unauthorized: Administrator account not found.", None, None, None
    elif actor_role == "student":
        if session.get(Student, actor_id) is None or int(record.student_id) != int(actor_id):
            return (
                False,
                "Unauthorized: You do not have permission to access this document.",
                None,
                None,
                None,
            )
    else:
        return False, "Unauthorized access denied.", None, None, None

    try:
        full_path = _resolve_document_path(record.document_path, storage_dir=storage_dir)
    except ValueError as exc:
        return False, str(exc), None, None, None

    if not full_path.exists() or not full_path.is_file():
        return False, "Stored document file could not be found.", None, None, None

    return (
        True,
        "OK",
        full_path.read_bytes(),
        record.document_original_name or full_path.name,
        record.document_mime_type or "application/octet-stream",
    )


def list_student_achievements(
    session: Session, student_id: int
) -> list[AchievementVerification]:
    """Return all achievement verification submissions for a specific student."""
    stmt = (
        select(AchievementVerification)
        .options(
            selectinload(AchievementVerification.reviewed_by_admin),
            selectinload(AchievementVerification.audit_logs),
        )
        .where(AchievementVerification.student_id == student_id)
        .order_by(
            AchievementVerification.submitted_at.desc(),
            AchievementVerification.verification_id.desc(),
        )
    )
    return list(session.execute(stmt).scalars().all())


def list_all_achievements(
    session: Session,
    *,
    student_query: str | None = None,
    achievement_type: str | None = None,
    organization: str | None = None,
    status: str | None = None,
) -> list[AchievementVerification]:
    """Query achievement verification records for the admin console with filters."""
    stmt = select(AchievementVerification).options(
        selectinload(AchievementVerification.student),
        selectinload(AchievementVerification.reviewed_by_admin),
        selectinload(AchievementVerification.audit_logs),
    )

    if student_query and student_query.strip():
        term = f"%{student_query.strip()}%"
        stmt = stmt.join(Student).where(
            or_(
                Student.full_name.ilike(term),
                Student.roll_number.ilike(term),
                Student.email.ilike(term),
            )
        )
    if achievement_type and achievement_type != "All":
        stmt = stmt.where(AchievementVerification.achievement_type == achievement_type)
    if organization and organization != "All":
        stmt = stmt.where(AchievementVerification.organization.ilike(f"%{organization.strip()}%"))
    if status and status != "All":
        stmt = stmt.where(AchievementVerification.status == status)

    stmt = stmt.order_by(
        case((AchievementVerification.status == "Pending Verification", 0), else_=1),
        AchievementVerification.submitted_at.desc(),
        AchievementVerification.verification_id.desc(),
    )
    return list(session.execute(stmt).scalars().all())


def get_achievement_verification_kpis(session: Session) -> dict[str, int]:
    """Return aggregate achievement verification counts for the Admin Dashboard."""
    rows = session.execute(
        select(AchievementVerification.status, func.count(AchievementVerification.verification_id))
        .group_by(AchievementVerification.status)
    ).all()
    counts = {status: int(cnt) for status, cnt in rows}
    total = sum(counts.values())
    return {
        "total_submissions": total,
        "pending_verifications": counts.get("Pending Verification", 0),
        "verified_achievements": counts.get("Verified", 0),
        "rejected_achievements": counts.get("Rejected", 0),
        "more_info_requested": counts.get("More Information Required", 0),
    }


def list_distinct_achievement_organizations(session: Session) -> list[str]:
    """Return sorted distinct issuing organizations from submitted achievements."""
    rows = (
        session.execute(
            select(AchievementVerification.organization)
            .distinct()
            .order_by(AchievementVerification.organization.asc())
        )
        .scalars()
        .all()
    )
    return [str(r) for r in rows if r]
