"""Comprehensive integration and unit test suite for the Placement Drive Management System."""

from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import inspect, select

from config import MAX_ACHIEVEMENT_FILE_SIZE_BYTES, SECURE_UPLOAD_DIR
from database.connection import get_db_session, get_engine
from database.connection import test_connection as check_db_connection
from database.init_db import initialize_database
from database.models import (
    AchievementVerification,
    AchievementVerificationAudit,
    Admin,
    Application,
    Company,
    PlacementDrive,
    Student,
)
from modules.achievements import (
    get_achievement_document,
    get_achievement_verification_kpis,
    list_all_achievements,
    list_student_achievements,
    provide_additional_achievement_info,
    review_achievement,
    submit_achievement,
)
from modules.analytics import (
    get_admin_kpis,
    get_application_status_df,
    get_branch_placement_df,
    get_cgpa_distribution_df,
    get_company_applications_df,
    get_eligibility_vs_ineligible_df,
    get_salary_analysis_df,
)
from modules.applications import submit_application, update_application_status
from modules.authentication import (
    authenticate_admin,
    authenticate_student,
    hash_password,
    register_student,
    verify_password,
)
from modules.companies import create_company
from modules.eligibility import evaluate_eligibility
from modules.placement_drives import create_drive
from modules.students import upsert_student_skill
from utils.data_cleaning import (
    CAMPUS_PROCESSED_PATH,
    SYNTHETIC_PROCESSED_PATH,
    clean_all_datasets,
)


def test_data_cleaning_preserves_raw_and_creates_processed() -> None:
    reports = clean_all_datasets()
    assert len(reports) == 2
    assert SYNTHETIC_PROCESSED_PATH.exists()
    assert CAMPUS_PROCESSED_PATH.exists()
    assert all(r.cleaned_rows > 0 for r in reports)


def test_password_hashing_and_verification() -> None:
    pw = "SecurePass@2026"
    hashed = hash_password(pw)
    assert hashed != pw
    assert hashed.startswith("$2")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPass", hashed) is False
    assert verify_password(pw, "invalid-hash") is False


def test_postgresql_connectivity_and_schema() -> None:
    ok, msg = check_db_connection()
    assert ok, f"PostgreSQL connection failed: {msg}"

    summary = initialize_database(seed_demo_data=True)
    assert summary["students_in_db"] > 0

    inspector = inspect(get_engine())
    tables = set(inspector.get_table_names())
    expected = {
        "students",
        "admins",
        "companies",
        "placement_drives",
        "applications",
        "student_skills",
        "certifications",
        "achievement_verifications",
        "achievement_verification_audits",
    }
    assert expected.issubset(tables)


def test_authentication_and_eligibility_and_application_lifecycle() -> None:
    ok, msg = check_db_connection()
    if not ok:
        pytest.skip(f"PostgreSQL unavailable: {msg}")

    initialize_database(seed_demo_data=True)

    unique_suffix = date.today().strftime("%Y%m%d")
    test_roll = f"TEST{unique_suffix}01"
    test_email = f"test_{unique_suffix}_01@test.placement.edu"

    with get_db_session() as session:
        # Clean up any leftover test records from prior test runs
        old_stu = session.execute(
            select(Student).where(Student.roll_number == test_roll)
        ).scalar_one_or_none()
        if old_stu:
            session.delete(old_stu)
        old_comp = session.execute(
            select(Company).where(Company.name == "[TEST] PyTest Corp")
        ).scalar_one_or_none()
        if old_comp:
            session.delete(old_comp)
        session.flush()

        # 1. Register & authenticate student
        ok_reg, reg_msg, stu = register_student(
            session,
            roll_number=test_roll,
            full_name="Test Candidate",
            email=test_email,
            password="TestPassword@1",
            branch="cse",
            cgpa=8.4,
            graduation_year=2026,
            backlogs=0,
            internships_count=1,
            aptitude_score=82.0,
        )
        assert ok_reg and stu is not None, reg_msg
        assert stu.branch == "CSE"

        auth_stu = authenticate_student(session, test_email, "TestPassword@1")
        assert auth_stu is not None and auth_stu.id == stu.id
        assert authenticate_student(session, test_email, "WrongPass") is None

        # 2. Authenticate seeded admin
        admin = authenticate_admin(session, "admin", "Admin@2026")
        assert admin is not None

        # 3. Create company and two drives (one eligible, one ineligible due to CGPA + skill)
        ok_c, _, comp = create_company(
            session,
            name="[TEST] PyTest Corp",
            industry="Software",
            location="Bengaluru",
            is_demo=True,
        )
        assert ok_c and comp is not None

        ok_d1, _, drive_ok = create_drive(
            session,
            company_id=comp.id,
            title="[TEST] Eligible Drive",
            job_role="SDE",
            package_lpa=12.0,
            min_cgpa=7.5,
            max_backlogs=0,
            eligible_branches=["CSE", "IT"],
            eligible_graduation_year=2026,
            drive_date=date.today() + timedelta(days=10),
            application_deadline=date.today() + timedelta(days=5),
            min_internships=1,
            min_aptitude_score=70.0,
            required_skills="Python",
            created_by_admin_id=admin.id,
            is_demo=True,
        )
        assert ok_d1 and drive_ok is not None

        # Missing Python skill initially -> ineligible
        res_before_skill = evaluate_eligibility(stu, drive_ok)
        assert res_before_skill.is_eligible is False
        assert any("Python" in r for r in res_before_skill.failed_reasons)

        # Ineligible student cannot apply
        ok_blocked, blocked_msg, _ = submit_application(
            session, student_id=stu.id, drive_id=drive_ok.id
        )
        assert ok_blocked is False
        assert "ineligible" in blocked_msg.lower()

        # Add Python skill -> becomes eligible and can apply
        ok_skill, _ = upsert_student_skill(
            session, stu.id, skill_name="Python", proficiency_score=8.5
        )
        assert ok_skill is True
        session.refresh(stu)

        res_after_skill = evaluate_eligibility(stu, drive_ok)
        assert res_after_skill.is_eligible is True

        ok_app, app_msg, app_obj = submit_application(
            session,
            student_id=stu.id,
            drive_id=drive_ok.id,
            remarks="I am interested in this software engineering role.",
        )
        assert ok_app and app_obj is not None, app_msg
        assert app_obj.remarks == "I am interested in this software engineering role."

        # 4. Update application status to Selected -> updates student placement state
        ok_upd, _ = update_application_status(
            session,
            application_id=app_obj.id,
            new_status="Selected",
            remarks="Passed technical rounds",
        )
        assert ok_upd is True
        session.refresh(stu)
        assert stu.is_placed is True
        assert float(stu.placed_package_lpa) == 12.0

        # 5. Cleanup test records
        session.delete(app_obj)
        session.delete(drive_ok)
        session.delete(comp)
        session.delete(stu)


def test_dashboard_analytics_queries() -> None:
    ok, msg = check_db_connection()
    if not ok:
        pytest.skip(f"PostgreSQL unavailable: {msg}")

    with get_db_session() as session:
        kpis = get_admin_kpis(session)
        assert kpis["total_students"] > 0
        assert 0.0 <= kpis["placement_percentage"] <= 100.0
        assert not get_branch_placement_df(session).empty
        assert not get_cgpa_distribution_df(session).empty
        assert not get_company_applications_df(session).empty
        assert not get_application_status_df(session).empty
        assert not get_eligibility_vs_ineligible_df(session).empty
        assert not get_salary_analysis_df(session).empty


def test_graceful_error_handling_for_invalid_db_and_missing_data() -> None:
    ok, msg = check_db_connection("nonexistent_placement_db_xyz")
    assert ok is False
    assert msg

    with get_db_session() as session:
        ok_app, err_msg, app_obj = submit_application(session, student_id=-999, drive_id=-999)
        assert ok_app is False
        assert app_obj is None
        assert "not found" in err_msg.lower()

        ok_upd, upd_msg = update_application_status(
            session, application_id=-999, new_status="Selected"
        )
        assert ok_upd is False
        assert "not found" in upd_msg.lower()


def _make_sample_png_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (64, 64), color=(29, 78, 216))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_sample_jpg_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (64, 64), color=(15, 41, 66))
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_sample_pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def test_file_upload_security_validation() -> None:
    from utils.validators import validate_uploaded_achievement_file, validate_verification_url

    # Valid PDF, JPG, PNG
    ok_pdf, _, mime_pdf = validate_uploaded_achievement_file("cert.pdf", _make_sample_pdf_bytes())
    assert ok_pdf and mime_pdf == "application/pdf"

    ok_png, _, mime_png = validate_uploaded_achievement_file("badge.png", _make_sample_png_bytes())
    assert ok_png and mime_png == "image/png"

    ok_jpg, _, mime_jpg = validate_uploaded_achievement_file("badge.jpg", _make_sample_jpg_bytes())
    assert ok_jpg and mime_jpg == "image/jpeg"

    # Reject executable extensions and magic bytes
    for bad_name, bad_bytes in [
        ("malware.exe", b"MZ\x90\x00"),
        ("script.bat", b"@echo off"),
        ("payload.ps1", b"Write-Host hi"),
        ("fake.pdf", b"MZ\x90\x00not a pdf"),
        ("fake.png", b"not an image"),
        ("big.pdf", _make_sample_pdf_bytes() + (b"0" * MAX_ACHIEVEMENT_FILE_SIZE_BYTES)),
    ]:
        ok_bad, msg_bad, _ = validate_uploaded_achievement_file(bad_name, bad_bytes)
        assert ok_bad is False, f"Expected failure for {bad_name}, got success: {msg_bad}"

    # Verification URL validation
    assert validate_verification_url("")[0] is True
    assert validate_verification_url("https://credly.com/badges/123")[0] is True
    assert validate_verification_url("javascript:alert(1)")[0] is False


def test_login_page_does_not_expose_demo_passwords(monkeypatch: pytest.MonkeyPatch) -> None:
    import config

    app_source = Path("app.py").read_text(encoding="utf-8")
    assert "Admin@2026" not in app_source
    assert "Student@2026" not in app_source
    assert "Portal Access Credentials" not in app_source

    monkeypatch.setattr(config, "APP_ENV", "production")
    assert config.get_dev_test_accounts() == {}


def test_achievement_verification_workflow_and_security(tmp_path: Path) -> None:
    ok, msg = check_db_connection()
    if not ok:
        pytest.skip(f"PostgreSQL unavailable: {msg}")

    initialize_database(seed_demo_data=True)
    secure_dir = tmp_path / "private_uploads"

    # Ensure default SECURE_UPLOAD_DIR is not inside public static/pages directories
    assert "static" not in SECURE_UPLOAD_DIR.parts
    assert "pages" not in SECURE_UPLOAD_DIR.parts

    suffix = date.today().strftime("%Y%m%d")
    roll_1 = f"ACH{suffix}01"
    roll_2 = f"ACH{suffix}02"
    email_1 = f"ach_stu1_{suffix}@test.placement.edu"
    email_2 = f"ach_stu2_{suffix}@test.placement.edu"

    created_stu_ids: list[int] = []
    try:
        with get_db_session() as session:
            for r_no in (roll_1, roll_2):
                old = session.execute(select(Student).where(Student.roll_number == r_no)).scalar_one_or_none()
                if old:
                    session.delete(old)
            session.flush()

            ok1, m1, stu1 = register_student(
                session,
                roll_number=roll_1,
                full_name="Achievement Student One",
                email=email_1,
                password="TestPassword@1",
                branch="CSE",
                cgpa=8.5,
                graduation_year=2026,
            )
            assert ok1 and stu1 is not None, m1
            ok2, m2, stu2 = register_student(
                session,
                roll_number=roll_2,
                full_name="Achievement Student Two",
                email=email_2,
                password="TestPassword@1",
                branch="IT",
                cgpa=8.1,
                graduation_year=2026,
            )
            assert ok2 and stu2 is not None, m2
            created_stu_ids.extend([stu1.id, stu2.id])

            admin = authenticate_admin(session, "admin", "Admin@2026")
            assert admin is not None

            # 1. Submit three achievements (Certification PDF, Internship PNG, Hackathon JPG)
            ok_sub1, msg_sub1, rec1 = submit_achievement(
                session,
                student_id=stu1.id,
                achievement_type="Certification",
                title="AWS Solutions Architect",
                organization="Amazon Web Services",
                completion_date=date.today() - timedelta(days=10),
                certificate_id="AWS-SA-9988",
                verification_url="https://aws.amazon.com/verification/AWS-SA-9988",
                document_name="aws_cert.pdf",
                document_bytes=_make_sample_pdf_bytes(),
                student_notes="Passed associate certification.",
                storage_dir=secure_dir,
            )
            assert ok_sub1 and rec1 is not None, msg_sub1
            assert rec1.status == "Pending Verification"
            assert rec1.admin_id is None
            assert (secure_dir / rec1.document_path).exists()

            ok_sub2, msg_sub2, rec2 = submit_achievement(
                session,
                student_id=stu1.id,
                achievement_type="Internship",
                title="Backend Engineering Intern",
                organization="CloudScale India",
                completion_date=date.today() - timedelta(days=30),
                document_name="internship_letter.png",
                document_bytes=_make_sample_png_bytes(),
                storage_dir=secure_dir,
            )
            assert ok_sub2 and rec2 is not None, msg_sub2
            assert rec2.status == "Pending Verification"

            ok_sub3, msg_sub3, rec3 = submit_achievement(
                session,
                student_id=stu1.id,
                achievement_type="Hackathon",
                title="Smart India Hackathon Finalist",
                organization="Ministry of Education",
                completion_date=date.today() - timedelta(days=20),
                document_name="sih_award.jpg",
                document_bytes=_make_sample_jpg_bytes(),
                storage_dir=secure_dir,
            )
            assert ok_sub3 and rec3 is not None, msg_sub3

            # 2. Unauthorized access checks
            # Another student cannot view stu1's document
            ok_doc_unauth, msg_unauth, doc_bytes_unauth, _, _ = get_achievement_document(
                session,
                verification_id=rec1.verification_id,
                actor_role="student",
                actor_id=stu2.id,
                storage_dir=secure_dir,
            )
            assert ok_doc_unauth is False
            assert doc_bytes_unauth is None
            assert "unauthorized" in msg_unauth.lower()

            # Owning student and admin CAN view document
            ok_doc_own, _, doc_bytes_own, _, _ = get_achievement_document(
                session,
                verification_id=rec1.verification_id,
                actor_role="student",
                actor_id=stu1.id,
                storage_dir=secure_dir,
            )
            assert ok_doc_own is True and doc_bytes_own == _make_sample_pdf_bytes()

            ok_doc_adm, _, doc_bytes_adm, _, _ = get_achievement_document(
                session,
                verification_id=rec1.verification_id,
                actor_role="admin",
                actor_id=admin.id,
                storage_dir=secure_dir,
            )
            assert ok_doc_adm is True and doc_bytes_adm == _make_sample_pdf_bytes()

            # Non-admin cannot review
            ok_non_admin, msg_non_admin = review_achievement(
                session,
                verification_id=rec1.verification_id,
                admin_id=-9999,
                action="Verify",
                verification_method="Manual certificate review",
            )
            assert ok_non_admin is False
            assert "unauthorized" in msg_non_admin.lower()

            # 3. Admin Verify requires evidence-based verification method
            ok_no_method, _ = review_achievement(
                session,
                verification_id=rec1.verification_id,
                admin_id=admin.id,
                action="Verify",
                verification_method="",
                admin_remarks="Looks good",
            )
            assert ok_no_method is False

            ok_verify, msg_verify = review_achievement(
                session,
                verification_id=rec1.verification_id,
                admin_id=admin.id,
                action="Verify",
                verification_method="Official credential verification URL",
                admin_remarks="Verified via official AWS portal.",
            )
            assert ok_verify is True, msg_verify

            # 4. Admin Reject requires remarks
            ok_rej_no_rem, _ = review_achievement(
                session,
                verification_id=rec2.verification_id,
                admin_id=admin.id,
                action="Reject",
                verification_method="Manual certificate review",
                admin_remarks="   ",
            )
            assert ok_rej_no_rem is False

            ok_rej, _ = review_achievement(
                session,
                verification_id=rec2.verification_id,
                admin_id=admin.id,
                action="Reject",
                verification_method="Issuing organization confirmation",
                admin_remarks="Completion dates do not match HR confirmation.",
            )
            assert ok_rej is True

            # 5. Admin Request More Information requires remarks
            ok_req_no_rem, _ = review_achievement(
                session,
                verification_id=rec3.verification_id,
                admin_id=admin.id,
                action="Request More Information",
                admin_remarks="",
            )
            assert ok_req_no_rem is False

            ok_req, _ = review_achievement(
                session,
                verification_id=rec3.verification_id,
                admin_id=admin.id,
                action="Request More Information",
                verification_method="QR code verification",
                admin_remarks="Please upload a higher-resolution scan showing the QR code.",
            )
            assert ok_req is True

            # Student cannot update Verified or Rejected record, nor another student's record
            ok_tamper_verified, _ = provide_additional_achievement_info(
                session,
                verification_id=rec1.verification_id,
                student_id=stu1.id,
                student_notes="Trying to alter verified record",
                storage_dir=secure_dir,
            )
            assert ok_tamper_verified is False

            ok_tamper_other, _ = provide_additional_achievement_info(
                session,
                verification_id=rec3.verification_id,
                student_id=stu2.id,
                student_notes="Wrong student",
                storage_dir=secure_dir,
            )
            assert ok_tamper_other is False

            # Owning student provides additional information -> returns to Pending Verification
            ok_more_stu, msg_more_stu = provide_additional_achievement_info(
                session,
                verification_id=rec3.verification_id,
                student_id=stu1.id,
                student_notes="Uploaded clearer certificate scan with QR code and team ID.",
                certificate_id="SIH-2026-441",
                document_name="sih_clear.png",
                document_bytes=_make_sample_png_bytes(),
                storage_dir=secure_dir,
            )
            assert ok_more_stu is True, msg_more_stu

            rec1_id = rec1.verification_id
            rec2_id = rec2.verification_id
            rec3_id = rec3.verification_id

        # 6. Verify PostgreSQL persistence in a fresh session
        with get_db_session() as session:
            stu_list = list_student_achievements(session, created_stu_ids[0])
            by_id = {r.verification_id: r for r in stu_list}
            assert by_id[rec1_id].status == "Verified"
            assert by_id[rec1_id].verification_method == "Official credential verification URL"
            assert by_id[rec1_id].reviewed_at is not None
            assert by_id[rec2_id].status == "Rejected"
            assert by_id[rec3_id].status == "Pending Verification"
            assert by_id[rec3_id].certificate_id == "SIH-2026-441"

            # Check audit history persisted for rec3 (Submitted -> Requested More Info -> Additional Info Provided)
            audits = (
                session.execute(
                    select(AchievementVerificationAudit)
                    .where(AchievementVerificationAudit.verification_id == rec3_id)
                    .order_by(AchievementVerificationAudit.audit_id.asc())
                )
                .scalars()
                .all()
            )
            assert len(audits) == 3
            assert [a.new_status for a in audits] == [
                "Pending Verification",
                "More Information Required",
                "Pending Verification",
            ]

            # Check admin filter & KPI queries
            kpis = get_achievement_verification_kpis(session)
            assert kpis["total_submissions"] >= 3
            assert kpis["verified_achievements"] >= 1
            assert kpis["rejected_achievements"] >= 1
            assert kpis["pending_verifications"] >= 1

            filtered_aws = list_all_achievements(
                session,
                student_query=roll_1,
                achievement_type="Certification",
                organization="Amazon",
                status="Verified",
            )
            assert len(filtered_aws) == 1
            assert filtered_aws[0].verification_id == rec1_id
    finally:
        # Cleanup test students (cascades achievement_verifications & audits)
        with get_db_session() as session:
            for sid in created_stu_ids:
                stu_obj = session.get(Student, sid)
                if stu_obj is not None:
                    session.delete(stu_obj)
