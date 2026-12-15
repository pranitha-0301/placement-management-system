"""Main entry point for the Placement Drive Management System Streamlit application."""

from __future__ import annotations

import html

import streamlit as st
from sqlalchemy import inspect

from config import APP_TITLE, VALID_BRANCHES, VALID_GRADUATION_YEARS, get_dev_test_accounts
from database.connection import get_db_session, get_engine, test_connection
from modules.authentication import (
    authenticate_admin,
    authenticate_student,
    register_admin,
    register_student,
)
from pages.admin_dashboard import render_admin_dashboard
from pages.student_dashboard import render_student_dashboard
from utils.ui_theme import (
    inject_corporate_theme,
    render_page_header,
    render_sidebar_brand,
    render_sidebar_db_status,
    render_sidebar_placement_visual,
)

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
            "achievement_verifications",
            "achievement_verification_audits",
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
    for key in ("stu_login_id", "stu_login_pw", "adm_login_id", "adm_login_pw", "_prefill_login"):
        st.session_state.pop(key, None)
    st.session_state["auth_role"] = role
    st.session_state["auth_user_id"] = user_id
    st.session_state["auth_name"] = full_name
    st.session_state["auth_email"] = email


def _render_auth_portal() -> None:
    inject_corporate_theme()

    prefill = st.session_state.pop("_prefill_login", None)
    if prefill:
        target_role, pre_id, pre_pw = prefill
        if target_role == "student":
            st.session_state["stu_login_id"] = pre_id
            st.session_state["stu_login_pw"] = pre_pw
        elif target_role == "admin":
            st.session_state["adm_login_id"] = pre_id
            st.session_state["adm_login_pw"] = pre_pw

    db_ok, db_status = _check_database_ready()

    with st.sidebar:
        render_sidebar_brand("Training & Placement Cell")
        render_sidebar_db_status(db_ok)
        if not db_ok:
            st.caption(db_status)
        st.divider()
        st.markdown("**Portal Roles**")
        st.caption("• Students: View eligibility, submit achievements, apply to drives.")
        st.caption("• Admins: Verify achievements, manage drives & analytics.")
        render_sidebar_placement_visual()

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

    col_left, col_right = st.columns([1.18, 1], gap="medium")

    with col_left:
        with st.container(border=True):
            tab_stu_login, tab_adm_login, tab_stu_reg, tab_adm_reg = st.tabs(
                ["Student Login", "Admin Login", "Student Registration", "Admin Registration"]
            )

            with tab_stu_login:
                st.markdown("#### Student Sign In")
                st.caption("Sign in with your university email or roll number.")
                with st.form("student_login_form"):
                    identifier = st.text_input(
                        "University Email or Roll Number",
                        placeholder="name@university.edu or roll number",
                        key="stu_login_id",
                    )
                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        key="stu_login_pw",
                    )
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
                st.markdown("#### Administrator Sign In")
                st.caption("Sign in with your Placement Cell administrator credentials.")
                with st.form("admin_login_form"):
                    identifier = st.text_input(
                        "Username or Email",
                        placeholder="Enter username or official email",
                        key="adm_login_id",
                    )
                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        key="adm_login_pw",
                    )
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
                st.markdown("#### Create Student Account")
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
                st.markdown("#### Create Administrator Account")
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

        dev_accounts = get_dev_test_accounts()
        if dev_accounts:
            with st.expander("Demo Credentials (Click to Fill)", expanded=False):
                demo_items = [
                    (
                        "Placement Admin",
                        "admin",
                        dev_accounts["admin"]["username"],
                        dev_accounts["admin"]["password"],
                        "Fill Admin",
                        "Switch to the Admin Login tab after filling.",
                    ),
                    (
                        "Student (B.Tech)",
                        "student",
                        dev_accounts["student_btech"]["identifier"],
                        dev_accounts["student_btech"]["password"],
                        "Fill Student",
                        "Fills the Student Login form.",
                    ),
                    (
                        "Student (PG / Mgmt)",
                        "student",
                        dev_accounts["student_pg"]["identifier"],
                        dev_accounts["student_pg"]["password"],
                        "Fill Student",
                        "Fills the Student Login form.",
                    ),
                ]
                for idx, (label, role_target, login_id, login_pw, btn_label, help_txt) in enumerate(
                    demo_items
                ):
                    c_info, c_btn = st.columns([2.3, 1], gap="small")
                    with c_info:
                        st.markdown(
                            f"<div style='font-size:0.84rem; line-height:1.45;'>"
                            f"<strong>{html.escape(label)}</strong><br/>"
                            f"ID: <code>{html.escape(login_id)}</code> &nbsp;|&nbsp; "
                            f"PW: <code>{html.escape(login_pw)}</code>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                    with c_btn:
                        if st.button(
                            btn_label,
                            key=f"prefill_demo_{idx}",
                            help=help_txt,
                            width="stretch",
                        ):
                            st.session_state["_prefill_login"] = (role_target, login_id, login_pw)
                            st.rerun()

    with col_right:
        st.markdown(
            """
            <div class="info-card">
                <h4 style="margin:0 0 0.4rem 0; color:#0F2942;">Platform Capabilities</h4>
                <ul style="padding-left:1.1rem; margin:0; color:#334155; font-size:0.87rem; line-height:1.55;">
                    <li><strong>Automated Eligibility Engine:</strong> Evaluates CGPA, backlogs, branch, batch year, internships, aptitude score, and required skills.</li>
                    <li><strong>Achievement Verification:</strong> Submit certifications, internships, and hackathons with evidence for Training &amp; Placement Cell review.</li>
                    <li><strong>Student Self-Service:</strong> Manage profile, skills, verified achievements, and real-time drive applications.</li>
                    <li><strong>Admin Operations &amp; Analytics:</strong> Manage students, companies, drives, verification audits, and Plotly reports.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div class="info-card info-card-navy">
                <h4 style="margin:0 0 0.4rem 0; color:#0F2942;">Portal Access &amp; Security</h4>
                <ul style="padding-left:1.1rem; margin:0; color:#334155; font-size:0.87rem; line-height:1.55;">
                    <li><strong>Students:</strong> Sign in with your university email or roll number, or register a new account.</li>
                    <li><strong>Administrators:</strong> Sign in with Training &amp; Placement Cell administrator credentials.</li>
                    <li><strong>Document Protection:</strong> Uploaded certificates are stored privately and restricted to the owning student and authorized admins.</li>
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
