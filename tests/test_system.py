"""Comprehensive integration and unit test suite for the Placement Drive Management System."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import inspect, select

from database.connection import get_db_session, get_engine
from database.connection import test_connection as check_db_connection
from database.init_db import initialize_database
from database.models import Admin, Application, Company, PlacementDrive, Student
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
