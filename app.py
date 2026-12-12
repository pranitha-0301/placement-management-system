"""Main entry point for the Placement Drive Management System Streamlit application."""

from __future__ import annotations

import streamlit as st
from sqlalchemy import inspect

from config import APP_TITLE, VALID_BRANCHES, VALID_GRADUATION_YEARS
from database.connection import get_db_session, get_engine, test_connection
from modules.authentication import (
    authenticate_admin,
    authenticate_student,
    register_admin,
    register_student,
)
from pages.admin_dashboard import render_admin_dashboard
from pages.student_dashboard import render_student_dashboard
from utils.ui_theme import inject_corporate_theme, render_page_header

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _check_database_ready() -> tuple[bool, str]:
    ok, msg = test_connection()
    if not ok:
        return False, f"PostgreSQL connection failed: {msg}"
    try:
        inspector = inspect(get_engine())
        required_tables = {
            "students",
            "admins",
            "companies",
            "placement_drives",
            "applications",
            "student_skills",
            "certifications",
        }
        existing_tables = set(inspector.get_table_names())
        missing = sorted(required_tables - existing_tables)
        if missing:
            return (
                False,
                f"Connected to PostgreSQL, but tables are missing: {', '.join(missing)}. "
                "Run `python -m database.init_db` first.",
            )
    except Exception as exc:
        return False, f"Error inspecting database schema: {exc}"
    return True, "PostgreSQL Connected"


def _login_user(role: str, user_id: int, full_name: str, email: str) -> None:
    st.session_state["auth_role"] = role
    st.session_state["auth_user_id"] = user_id
    st.session_state["auth_name"] = full_name
    st.session_state["auth_email"] = email


def _render_auth_portal() -> None:
    inject_corporate_theme()

    db_ok, db_status = _check_database_ready()

    with st.sidebar:
        st.markdown("### Campus Placement Portal")
        st.caption("Training & Placement Cell")
        st.divider()
        if db_ok:
            st.success("PostgreSQL Connected")
        else:
            st.error("Database Not Ready")
            st.caption(db_status)
        st.divider()
        st.markdown("**Portal Roles**")
        st.caption("• Students: View eligibility, update skills, apply to drives.")
        st.caption("• Admins: Manage students, companies, drives & analytics.")

    render_page_header(
        APP_TITLE,
        "Campus Recruitment, Automated Eligibility Verification, and Placement Analytics Platform.",
    )

    if not db_ok:
        st.error(db_status)
        st.info(
            "Ensure `.env` contains valid PostgreSQL credentials (`DB_HOST`, `DB_PORT`, `DB_NAME`, "
            "`DB_USER`, `DB_PASSWORD`) and run `python -m database.init_db`."
        )
        return

    col_left, col_right = st.columns([1.4, 1], gap="large")

    with col_left:
        with st.container(border=True):
            tab_stu_login, tab_adm_login, tab_stu_reg, tab_adm_reg = st.tabs(
                ["Student Login", "Admin Login", "Student Registration", "Admin Registration"]
            )

            with tab_stu_login:
                st.subheader("Student Sign In")
                with st.form("student_login_form"):
                    identifier = st.text_input(
                        "University Email or Roll Number",
                        placeholder="aarav.sharma@university.edu or 26BT0001",
                    )
                    password = st.text_input("Password", type="password")
                    submitted = st.form_submit_button(
                        "Sign In as Student", type="primary", width="stretch"
                    )
                    if submitted:
                        try:
                            with get_db_session() as session:
                                student = authenticate_student(session, identifier, password)
                            if student is None:
                                st.error("Invalid student credentials.")
                            else:
                                _login_user("student", student.id, student.full_name, student.email)
                                st.rerun()
                        except Exception as exc:
                            st.error(f"Authentication error: {exc}")

            with tab_adm_login:
                st.subheader("Administrator Sign In")
                with st.form("admin_login_form"):
                    identifier = st.text_input("Username or Email", placeholder="admin")
                    password = st.text_input("Password", type="password")
                    submitted = st.form_submit_button(
                        "Sign In as Admin", type="primary", width="stretch"
                    )
                    if submitted:
                        try:
                            with get_db_session() as session:
                                admin = authenticate_admin(session, identifier, password)
                            if admin is None:
                                st.error("Invalid administrator credentials.")
                            else:
                                _login_user("admin", admin.id, admin.full_name, admin.email)
                                st.rerun()
                        except Exception as exc:
                            st.error(f"Authentication error: {exc}")

            with tab_stu_reg:
                st.subheader("Create Student Account")
                with st.form("student_register_form"):
                    r1, r2 = st.columns(2)
                    with r1:
                        roll_no = st.text_input("Roll Number*", placeholder="26BT0501")
                        full_name = st.text_input("Full Name*", placeholder="Ananya Verma")
                        email = st.text_input("University Email*", placeholder="ananya@university.edu")
                        password = st.text_input("Password*", type="password")
                    with r2:
                        branch = st.selectbox("Branch*", VALID_BRANCHES)
                        cgpa = st.number_input("CGPA (0 - 10)*", 0.0, 10.0, 7.8, 0.05)
                        grad_year = st.selectbox("Graduation Year*", VALID_GRADUATION_YEARS, index=2)
                        backlogs = st.number_input("Active Backlogs", 0, 30, 0, 1)
                    internships = st.number_input("Completed Internships", 0, 20, 0, 1)
                    reg_submit = st.form_submit_button(
                        "Register Student Account", type="primary", width="stretch"
                    )
                    if reg_submit:
                        try:
                            with get_db_session() as session:
                                ok, msg, student = register_student(
                                    session,
                                    roll_number=roll_no,
                                    full_name=full_name,
                                    email=email,
                                    password=password,
                                    branch=branch,
                                    cgpa=cgpa,
                                    graduation_year=int(grad_year),
                                    backlogs=int(backlogs),
                                    internships_count=int(internships),
                                )
                            if ok and student is not None:
                                st.success(f"{msg} You can now sign in with {student.email}.")
                            else:
                                st.error(msg)
                        except Exception as exc:
                            st.error(f"Registration failed: {exc}")

            with tab_adm_reg:
                st.subheader("Create Administrator Account")
                with st.form("admin_register_form"):
                    a_user = st.text_input("Username*", placeholder="tpo_officer")
                    a_name = st.text_input("Full Name*", placeholder="Dr. R. Nair")
                    a_email = st.text_input("Official Email*", placeholder="tpo@university.edu")
                    a_dept = st.text_input("Department", value="Training & Placement Cell")
                    a_pw = st.text_input("Password*", type="password")
                    adm_reg_submit = st.form_submit_button(
                        "Register Admin Account", type="primary", width="stretch"
                    )
                    if adm_reg_submit:
                        try:
                            with get_db_session() as session:
                                ok, msg, admin = register_admin(
                                    session,
                                    username=a_user,
                                    full_name=a_name,
                                    email=a_email,
                                    password=a_pw,
                                    department=a_dept,
                                )
                            if ok and admin is not None:
                                st.success(f"{msg} You can now sign in as '{admin.username}'.")
                            else:
                                st.error(msg)
                        except Exception as exc:
                            st.error(f"Admin registration failed: {exc}")

    with col_right:
        st.markdown(
            """
            <div class="cred-card">
                <h4 style="margin:0 0 0.25rem 0; color:#0F2942;">Portal Access Credentials</h4>
                <p style="margin:0 0 0.5rem 0; font-size:0.84rem; color:#475569;">
                    Use these ready-to-sign-in accounts to explore the Student and Admin consoles:
                </p>
                <div class="cred-row">
                    <div class="cred-role">Placement Admin</div>
                    <div>Username: <span class="cred-code">admin</span> &nbsp;|&nbsp; Password: <span class="cred-code">Admin@2026</span></div>
                </div>
                <div class="cred-row">
                    <div class="cred-role">Student (B.Tech Cohort)</div>
                    <div>Email: <span class="cred-code">aarav.sharma@university.edu</span> (or <span class="cred-code">26BT0001</span>)<br/>
                    Password: <span class="cred-code">Student@2026</span></div>
                </div>
                <div class="cred-row">
                    <div class="cred-role">Student (PG / Management Cohort)</div>
                    <div>Email: <span class="cred-code">rohan.mehta@university.edu</span> (or <span class="cred-code">25PG0001</span>)<br/>
                    Password: <span class="cred-code">Student@2026</span></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div class="info-card">
                <h4 style="margin:0 0 0.5rem 0; color:#0F2942;">Platform Capabilities</h4>
                <ul style="padding-left:1.15rem; margin:0; color:#334155; font-size:0.9rem; line-height:1.65;">
                    <li><strong>Automated Eligibility Engine:</strong> Evaluates CGPA, backlogs, branch, batch year, internships, aptitude score, and required skills.</li>
                    <li><strong>Student Self-Service:</strong> Manage profile, technical skills, certifications, and real-time application status.</li>
                    <li><strong>Admin Operations:</strong> Full control over students, recruiting companies, drives, pipeline updates, and CSV exports.</li>
                    <li><strong>Executive Analytics:</strong> Interactive Plotly visualizations powered live by PostgreSQL.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    role = st.session_state.get("auth_role")
    if role == "student":
        render_student_dashboard()
    elif role == "admin":
        render_admin_dashboard()
    else:
        _render_auth_portal()


if __name__ == "__main__":
    main()
