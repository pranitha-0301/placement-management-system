"""Admin Dashboard for student, company, drive, application, analytics, and report management."""

from __future__ import annotations

import base64
import html
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from config import (
    ACHIEVEMENT_CATEGORIES,
    APPLICATION_STATUSES,
    DRIVE_STATUSES,
    VALID_BRANCHES,
    VALID_GRADUATION_YEARS,
    VERIFICATION_METHODS,
    VERIFICATION_STATUSES,
)
from database.connection import get_db_session
from modules.achievements import (
    get_achievement_document,
    get_achievement_verification_kpis,
    list_all_achievements,
    list_distinct_achievement_organizations,
    review_achievement,
)
from modules.analytics import (
    build_application_status_chart,
    build_branch_placement_chart,
    build_cgpa_distribution_chart,
    build_company_applications_chart,
    build_eligibility_chart,
    build_salary_analysis_chart,
    compute_placement_feature_importance,
    get_admin_kpis,
    get_application_status_df,
    get_branch_placement_df,
    get_cgpa_distribution_df,
    get_company_applications_df,
    get_eligibility_vs_ineligible_df,
    get_salary_analysis_df,
)
from modules.applications import list_applications, update_application_status
from modules.companies import create_company, delete_company, list_companies
from modules.placement_drives import create_drive, delete_drive, list_drives, update_drive
from modules.students import (
    admin_create_student,
    admin_update_student,
    delete_student,
    list_students,
)
from utils.ui_theme import (
    inject_corporate_theme,
    render_kpi_card,
    render_page_header,
    verification_status_badge_html,
)

PLOTLY_CONFIG = {"displayModeBar": False}


def render_admin_dashboard() -> None:
    """Render the complete Admin experience with role-based access enforcement."""
    inject_corporate_theme()

    if st.session_state.get("auth_role") != "admin" or not st.session_state.get("auth_user_id"):
        st.error("Access denied. Please sign in with an Administrator account.")
        st.stop()

    admin_id = int(st.session_state["auth_user_id"])
    admin_name = st.session_state.get("auth_name", "Placement Admin")

    with st.sidebar:
        st.markdown("### Placement Cell Admin")
        st.markdown(f"**{admin_name}**")
        st.caption(st.session_state.get("auth_email", ""))
        st.divider()
        section = st.radio(
            "Navigation",
            [
                "Overview & Analytics",
                "Manage Students",
                "Companies & Drives",
                "Applications & Status",
                "Achievement Verification",
                "Reports & Export",
            ],
            key="admin_nav",
        )
        st.divider()
        if st.button("Logout", width="stretch", key="admin_logout"):
            for key in ("auth_role", "auth_user_id", "auth_name", "auth_email"):
                st.session_state.pop(key, None)
            st.rerun()

    render_page_header(
        "Placement Cell Admin Console",
        "Centralized management for students, recruiting companies, eligibility drives, and analytics.",
    )

    try:
        with get_db_session() as session:
            kpis = get_admin_kpis(session)
    except Exception as exc:
        st.error(f"Database error loading KPIs: {exc}")
        return

    if section == "Overview & Analytics":
        _render_overview_kpis(kpis)
        _render_analytics_section()
    elif section == "Manage Students":
        _render_students_section(kpis)
    elif section == "Companies & Drives":
        _render_companies_drives_section(admin_id, kpis)
    elif section == "Applications & Status":
        _render_applications_section(kpis)
    elif section == "Achievement Verification":
        _render_achievement_verification_section(admin_id)
    elif section == "Reports & Export":
        _render_reports_section()


def _render_overview_kpis(kpis: dict) -> None:
    r1 = st.columns(4)
    with r1[0]:
        render_kpi_card("Registered Students", f"{kpis['total_students']:,}", "Active Cohort", navy=True)
    with r1[1]:
        render_kpi_card("Recruiting Companies", f"{kpis['total_companies']:,}", "Corporate Partners")
    with r1[2]:
        render_kpi_card(
            "Placement Drives",
            f"{kpis['total_drives']:,}",
            f"{kpis['open_drives']} Currently Open",
            navy=True,
        )
    with r1[3]:
        render_kpi_card(
            "Eligible Students",
            f"{kpis['eligible_students']:,}",
            "Qualify for Open Drives",
        )

    r2 = st.columns(4)
    with r2[0]:
        render_kpi_card("Total Applications", f"{kpis['total_applications']:,}", "Submitted Across Drives")
    with r2[1]:
        render_kpi_card(
            "Selected / Placed",
            f"{kpis['placed_students']:,}",
            f"{kpis['selected_applications']} Drive Selections",
            navy=True,
        )
    with r2[2]:
        render_kpi_card(
            "Placement Rate",
            f"{kpis['placement_percentage']:.1f}%",
            "Placed / Registered Students",
        )
    with r2[3]:
        avg_pkg_text = f"{kpis['avg_package_lpa']:.2f} LPA" if kpis["avg_package_lpa"] else "N/A"
        render_kpi_card("Average Package", avg_pkg_text, "Across Placed Offers", navy=True)


def _render_analytics_section() -> None:
    try:
        with get_db_session() as session:
            branch_df = get_branch_placement_df(session)
            cgpa_df = get_cgpa_distribution_df(session)
            comp_df = get_company_applications_df(session)
            status_df = get_application_status_df(session)
            elig_df = get_eligibility_vs_ineligible_df(session)
            salary_df = get_salary_analysis_df(session)
            importance_df = compute_placement_feature_importance(session)
    except Exception as exc:
        st.error(f"Could not compute analytics from PostgreSQL: {exc}")
        return

    tab_perf, tab_pipeline, tab_comp = st.tabs(
        ["Academic & Branch Insights", "Recruiting & Pipeline Funnel", "Compensation & Summary"]
    )

    with tab_perf:
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            with st.container(border=True):
                st.plotly_chart(
                    build_branch_placement_chart(branch_df),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )
        with c2:
            with st.container(border=True):
                st.plotly_chart(
                    build_cgpa_distribution_chart(cgpa_df),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )

    with tab_pipeline:
        c3, c4 = st.columns(2, gap="medium")
        with c3:
            with st.container(border=True):
                st.plotly_chart(
                    build_company_applications_chart(comp_df),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )
        with c4:
            with st.container(border=True):
                st.plotly_chart(
                    build_application_status_chart(status_df),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )

        with st.container(border=True):
            st.plotly_chart(
                build_eligibility_chart(elig_df),
                width="stretch",
                config=PLOTLY_CONFIG,
            )

    with tab_comp:
        c5, c6 = st.columns([1.25, 1], gap="medium")
        with c5:
            with st.container(border=True):
                st.plotly_chart(
                    build_salary_analysis_chart(salary_df),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )
        with c6:
            with st.container(border=True):
                st.markdown("#### Branch-wise Placement Summary")
                if not branch_df.empty:
                    st.dataframe(
                        branch_df,
                        width="stretch",
                        hide_index=True,
                        column_config={
                            "placement_rate": st.column_config.NumberColumn(
                                "Placement %", format="%.1f%%"
                            ),
                            "avg_cgpa": st.column_config.NumberColumn("Avg CGPA", format="%.2f"),
                            "avg_package_lpa": st.column_config.NumberColumn(
                                "Avg CTC (LPA)", format="%.2f"
                            ),
                        },
                    )
                else:
                    st.info("No branch records available.")

        if importance_df is not None and not importance_df.empty:
            with st.container(border=True):
                st.markdown("#### Placement Predictor Impact Weights")
                st.dataframe(importance_df, width="stretch", hide_index=True)


def _render_students_section(kpis: dict) -> None:
    s1, s2, s3 = st.columns(3)
    with s1:
        render_kpi_card("Total Students", f"{kpis['total_students']:,}", "Registered Profiles", navy=True)
    with s2:
        render_kpi_card("Eligible Students", f"{kpis['eligible_students']:,}", "For Open Drives")
    with s3:
        render_kpi_card("Placement Rate", f"{kpis['placement_percentage']:.1f}%", f"{kpis['placed_students']:,} Placed", navy=True)

    with st.container(border=True):
        st.subheader("Student Directory")
        f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
        with f1:
            search = st.text_input("Search Name, Roll No, or Email", key="adm_stu_search")
        with f2:
            branch_filter = st.selectbox("Branch", ["All"] + VALID_BRANCHES, key="adm_stu_branch")
        with f3:
            year_filter = st.selectbox(
                "Batch Year", ["All"] + [str(y) for y in VALID_GRADUATION_YEARS], key="adm_stu_year"
            )
        with f4:
            placed_filter = st.selectbox("Placement", ["All", "Placed", "Unplaced"], key="adm_stu_pl")

        try:
            with get_db_session() as session:
                students = list_students(
                    session,
                    search=search,
                    branch=branch_filter,
                    graduation_year=int(year_filter) if year_filter != "All" else None,
                    placement_filter=placed_filter,
                    limit=1000,
                )
        except Exception as exc:
            st.error(f"Error querying students: {exc}")
            return

        if students:
            stu_df = pd.DataFrame(
                [
                    {
                        "Roll No": s.roll_number,
                        "Full Name": s.full_name,
                        "Email": s.email,
                        "Branch": s.branch,
                        "CGPA": float(s.cgpa),
                        "Batch": s.graduation_year,
                        "Backlogs": s.backlogs,
                        "Internships": s.internships_count,
                        "Placed": "Yes" if s.is_placed else "No",
                        "Package (LPA)": float(s.placed_package_lpa)
                        if s.placed_package_lpa is not None
                        else None,
                    }
                    for s in students
                ]
            )
            st.dataframe(
                stu_df,
                width="stretch",
                hide_index=True,
                column_config={
                    "CGPA": st.column_config.NumberColumn(format="%.2f"),
                    "Package (LPA)": st.column_config.NumberColumn(format="%.2f"),
                },
            )
        else:
            st.info("No students match the selected filters.")

    with st.container(border=True):
        tab_add, tab_edit = st.tabs(["Add New Student", "Edit / Delete Student"])

        with tab_add:
            with st.form("admin_add_student_form"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    roll_no = st.text_input("Roll Number*")
                    full_name = st.text_input("Full Name*")
                    email = st.text_input("Email*")
                    password = st.text_input("Initial Password*", type="password")
                with c2:
                    branch = st.selectbox("Branch*", VALID_BRANCHES)
                    cgpa = st.number_input("CGPA*", 0.0, 10.0, 7.5, 0.05)
                    grad_year = st.selectbox("Graduation Year*", VALID_GRADUATION_YEARS, index=2)
                    backlogs = st.number_input("Active Backlogs", 0, 30, 0, 1)
                with c3:
                    internships = st.number_input("Internships", 0, 20, 0, 1)
                    projects = st.number_input("Projects", 0, 50, 1, 1)
                    aptitude = st.number_input("Aptitude Score (0-100)", 0.0, 100.0, 65.0, 1.0)
                    is_placed = st.checkbox("Already Placed")
                    pkg = st.number_input("Placed Package (LPA)", 0.0, 200.0, 0.0, 0.5)

                if st.form_submit_button("Create Student", type="primary"):
                    try:
                        with get_db_session() as session:
                            ok, msg, _ = admin_create_student(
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
                                projects_count=int(projects),
                                aptitude_score=aptitude,
                                is_placed=is_placed,
                                placed_package_lpa=pkg if is_placed and pkg > 0 else None,
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Failed to create student: {exc}")

        with tab_edit:
            if not students:
                st.info("Filter or add students to edit.")
                return
            stu_map = {f"{s.roll_number} — {s.full_name} ({s.branch})": s for s in students}
            sel_label = st.selectbox("Select Student to Manage", list(stu_map.keys()))
            sel = stu_map[sel_label]

            with st.form("admin_edit_student_form"):
                e1, e2, e3 = st.columns(3)
                with e1:
                    ed_name = st.text_input("Full Name", value=sel.full_name)
                    branch_idx = (
                        VALID_BRANCHES.index(sel.branch) if sel.branch in VALID_BRANCHES else 0
                    )
                    ed_branch = st.selectbox("Branch", VALID_BRANCHES, index=branch_idx)
                    year_idx = (
                        VALID_GRADUATION_YEARS.index(sel.graduation_year)
                        if sel.graduation_year in VALID_GRADUATION_YEARS
                        else 2
                    )
                    ed_year = st.selectbox("Graduation Year", VALID_GRADUATION_YEARS, index=year_idx)
                with e2:
                    ed_cgpa = st.number_input("CGPA", 0.0, 10.0, float(sel.cgpa), 0.05)
                    ed_backlogs = st.number_input("Active Backlogs", 0, 30, int(sel.backlogs), 1)
                    ed_interns = st.number_input("Internships", 0, 20, int(sel.internships_count), 1)
                with e3:
                    ed_apt = st.number_input(
                        "Aptitude Score",
                        0.0,
                        100.0,
                        float(sel.aptitude_score) if sel.aptitude_score is not None else 60.0,
                        1.0,
                    )
                    ed_placed = st.checkbox("Placed", value=bool(sel.is_placed))
                    ed_pkg = st.number_input(
                        "Package (LPA)",
                        0.0,
                        200.0,
                        float(sel.placed_package_lpa) if sel.placed_package_lpa is not None else 0.0,
                        0.5,
                    )

                b_save, b_del = st.columns(2)
                save_clicked = b_save.form_submit_button(
                    "Update Student", type="primary", width="stretch"
                )
                del_clicked = b_del.form_submit_button("Delete Student", width="stretch")

                if save_clicked:
                    try:
                        with get_db_session() as session:
                            ok, msg = admin_update_student(
                                session,
                                sel.id,
                                full_name=ed_name,
                                branch=ed_branch,
                                cgpa=ed_cgpa,
                                graduation_year=int(ed_year),
                                backlogs=int(ed_backlogs),
                                internships_count=int(ed_interns),
                                aptitude_score=ed_apt,
                                is_placed=ed_placed,
                                placed_package_lpa=ed_pkg if ed_placed and ed_pkg > 0 else None,
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Update failed: {exc}")

                if del_clicked:
                    try:
                        with get_db_session() as session:
                            ok, msg = delete_student(session, sel.id)
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Delete failed: {exc}")


def _render_companies_drives_section(admin_id: int, kpis: dict) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Recruiting Companies", f"{kpis['total_companies']:,}", "Registered Partners", navy=True)
    with c2:
        render_kpi_card("Total Drives", f"{kpis['total_drives']:,}", f"{kpis['open_drives']} Open")
    with c3:
        avg_pkg_text = f"{kpis['avg_package_lpa']:.2f} LPA" if kpis["avg_package_lpa"] else "N/A"
        render_kpi_card("Average CTC", avg_pkg_text, "Placed Offers", navy=True)

    tab_companies, tab_drives = st.tabs(["Recruiting Companies", "Placement Drives & Eligibility"])

    try:
        with get_db_session() as session:
            companies = list_companies(session)
            drives = list_drives(session)
    except Exception as exc:
        st.error(f"Error loading companies and drives: {exc}")
        return

    with tab_companies:
        c_list, c_add = st.columns([1.45, 1], gap="large")
        with c_list:
            with st.container(border=True):
                st.markdown("#### Registered Recruiting Companies")
                if companies:
                    comp_df = pd.DataFrame(
                        [
                            {
                                "Name": c.name,
                                "Industry": c.industry,
                                "Location": c.location,
                                "Drives": len(c.drives),
                                "Website": c.website or "-",
                            }
                            for c in companies
                        ]
                    )
                    st.dataframe(comp_df, width="stretch", hide_index=True)

                    del_map = {f"{c.name} ({c.location})": c.id for c in companies}
                    d1, d2 = st.columns([2.5, 1])
                    with d1:
                        sel_del = st.selectbox(
                            "Delete Company", list(del_map.keys()), label_visibility="collapsed"
                        )
                    with d2:
                        if st.button("Delete Company", width="stretch"):
                            try:
                                with get_db_session() as session:
                                    ok, msg = delete_company(session, del_map[sel_del])
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                            except Exception as exc:
                                st.error(f"Delete failed: {exc}")
                else:
                    st.info("No companies registered yet.")

        with c_add:
            with st.container(border=True):
                st.markdown("#### Add New Company")
                with st.form("add_company_form"):
                    c_name = st.text_input("Company Name*")
                    c_ind = st.text_input("Industry*", placeholder="e.g. Software & Cloud")
                    c_loc = st.text_input("Location*", placeholder="e.g. Bengaluru, India")
                    c_web = st.text_input("Website (optional)")
                    c_desc = st.text_area("Description (optional)")
                    if st.form_submit_button("Add Company", type="primary", width="stretch"):
                        try:
                            with get_db_session() as session:
                                ok, msg, _ = create_company(
                                    session,
                                    name=c_name,
                                    industry=c_ind,
                                    location=c_loc,
                                    website=c_web,
                                    description=c_desc,
                                )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                        except Exception as exc:
                            st.error(f"Could not add company: {exc}")

    with tab_drives:
        with st.container(border=True):
            st.markdown("#### Active & Scheduled Placement Drives")
            if drives:
                drives_df = pd.DataFrame(
                    [
                        {
                            "ID": d.id,
                            "Company": d.company.name,
                            "Title": d.title,
                            "Role": d.job_role,
                            "Package (LPA)": float(d.package_lpa),
                            "Min CGPA": float(d.min_cgpa),
                            "Max Backlogs": d.max_backlogs,
                            "Branches": d.eligible_branches,
                            "Batch": d.eligible_graduation_year,
                            "Deadline": str(d.application_deadline),
                            "Drive Date": str(d.drive_date),
                            "Status": d.status,
                            "Apps": len(d.applications),
                        }
                        for d in drives
                    ]
                )
                st.dataframe(
                    drives_df,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Package (LPA)": st.column_config.NumberColumn(format="%.2f"),
                        "Min CGPA": st.column_config.NumberColumn(format="%.2f"),
                    },
                )
            else:
                st.info("No placement drives created yet.")

        with st.container(border=True):
            sub_create, sub_update = st.tabs(["Create Placement Drive", "Edit / Delete Drive"])

            with sub_create:
                if not companies:
                    st.warning("Please add a company first before creating a placement drive.")
                else:
                    comp_map = {c.name: c.id for c in companies}
                    with st.form("create_drive_form"):
                        d1, d2, d3 = st.columns(3)
                        with d1:
                            sel_comp = st.selectbox("Company*", list(comp_map.keys()))
                            d_title = st.text_input("Drive Title*")
                            d_role = st.text_input("Job Role*")
                            d_pkg = st.number_input("Package (LPA)*", 1.0, 200.0, 10.0, 0.5)
                        with d2:
                            d_cgpa = st.number_input("Minimum CGPA*", 0.0, 10.0, 7.0, 0.1)
                            d_backlogs = st.number_input("Max Active Backlogs*", 0, 20, 0, 1)
                            d_branches = st.multiselect(
                                "Eligible Branches (empty = ALL)",
                                VALID_BRANCHES,
                                default=["CSE", "IT", "ECE"],
                            )
                            d_year = st.selectbox(
                                "Eligible Graduation Year*", VALID_GRADUATION_YEARS, index=2
                            )
                        with d3:
                            d_intern = st.number_input("Min Internships", 0, 10, 0, 1)
                            d_apt = st.number_input("Min Aptitude Score", 0.0, 100.0, 50.0, 5.0)
                            d_skills = st.text_input("Required Skills (comma-separated)")
                            d_deadline = st.date_input(
                                "Application Deadline*", value=date.today() + timedelta(days=14)
                            )
                            d_date = st.date_input(
                                "Drive Date*", value=date.today() + timedelta(days=21)
                            )
                            d_status = st.selectbox("Initial Status", DRIVE_STATUSES, index=0)
                        d_desc = st.text_area("Drive Description (optional)")

                        if st.form_submit_button("Create Placement Drive", type="primary"):
                            try:
                                with get_db_session() as session:
                                    ok, msg, _ = create_drive(
                                        session,
                                        company_id=comp_map[sel_comp],
                                        title=d_title,
                                        job_role=d_role,
                                        package_lpa=d_pkg,
                                        min_cgpa=d_cgpa,
                                        max_backlogs=int(d_backlogs),
                                        eligible_branches=d_branches if d_branches else "ALL",
                                        eligible_graduation_year=int(d_year),
                                        drive_date=d_date,
                                        application_deadline=d_deadline,
                                        min_internships=int(d_intern),
                                        min_aptitude_score=d_apt,
                                        required_skills=d_skills,
                                        status=d_status,
                                        description=d_desc,
                                        created_by_admin_id=admin_id,
                                    )
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                            except Exception as exc:
                                st.error(f"Could not create drive: {exc}")

            with sub_update:
                if drives:
                    drv_map = {f"#{d.id} — {d.company.name}: {d.title}": d for d in drives}
                    sel_drv_label = st.selectbox("Select Drive to Edit", list(drv_map.keys()))
                    drv = drv_map[sel_drv_label]
                    with st.form("edit_drive_form"):
                        u1, u2, u3 = st.columns(3)
                        with u1:
                            u_cgpa = st.number_input("Min CGPA", 0.0, 10.0, float(drv.min_cgpa), 0.1)
                            u_backlogs = st.number_input(
                                "Max Backlogs", 0, 20, int(drv.max_backlogs), 1
                            )
                            u_branches = st.text_input(
                                "Eligible Branches (comma-separated or ALL)",
                                value=drv.eligible_branches,
                            )
                        with u2:
                            yr_idx = (
                                VALID_GRADUATION_YEARS.index(drv.eligible_graduation_year)
                                if drv.eligible_graduation_year in VALID_GRADUATION_YEARS
                                else 2
                            )
                            u_year = st.selectbox(
                                "Graduation Year", VALID_GRADUATION_YEARS, index=yr_idx
                            )
                            u_intern = st.number_input(
                                "Min Internships", 0, 10, int(drv.min_internships), 1
                            )
                            u_apt = st.number_input(
                                "Min Aptitude Score",
                                0.0,
                                100.0,
                                float(drv.min_aptitude_score or 0.0),
                                5.0,
                            )
                        with u3:
                            u_skills = st.text_input(
                                "Required Skills", value=drv.required_skills or ""
                            )
                            u_pkg = st.number_input(
                                "Package (LPA)", 1.0, 200.0, float(drv.package_lpa), 0.5
                            )
                            u_status = st.selectbox(
                                "Status",
                                DRIVE_STATUSES,
                                index=DRIVE_STATUSES.index(drv.status)
                                if drv.status in DRIVE_STATUSES
                                else 0,
                            )
                            u_deadline = st.date_input("Deadline", value=drv.application_deadline)
                            u_date = st.date_input("Drive Date", value=drv.drive_date)

                        b1, b2 = st.columns(2)
                        upd_btn = b1.form_submit_button(
                            "Save Drive Changes", type="primary", width="stretch"
                        )
                        del_btn = b2.form_submit_button("Delete Drive", width="stretch")

                        if upd_btn:
                            try:
                                with get_db_session() as session:
                                    ok, msg = update_drive(
                                        session,
                                        drv.id,
                                        min_cgpa=u_cgpa,
                                        max_backlogs=int(u_backlogs),
                                        eligible_branches=u_branches,
                                        eligible_graduation_year=int(u_year),
                                        min_internships=int(u_intern),
                                        min_aptitude_score=u_apt,
                                        required_skills=u_skills,
                                        status=u_status,
                                        package_lpa=u_pkg,
                                        application_deadline=u_deadline,
                                        drive_date=u_date,
                                    )
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                            except Exception as exc:
                                st.error(f"Could not update drive: {exc}")

                        if del_btn:
                            try:
                                with get_db_session() as session:
                                    ok, msg = delete_drive(session, drv.id)
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                            except Exception as exc:
                                st.error(f"Could not delete drive: {exc}")


def _render_applications_section(kpis: dict) -> None:
    a1, a2, a3 = st.columns(3)
    with a1:
        render_kpi_card("Total Applications", f"{kpis['total_applications']:,}", "All Drives", navy=True)
    with a2:
        render_kpi_card("Drive Selections", f"{kpis['selected_applications']:,}", "Status: Selected")
    with a3:
        render_kpi_card("Placed Students", f"{kpis['placed_students']:,}", f"{kpis['placement_percentage']:.1f}% Placement Rate", navy=True)

    try:
        with get_db_session() as session:
            drives = list_drives(session)
    except Exception as exc:
        st.error(f"Error loading drives: {exc}")
        return

    with st.container(border=True):
        st.subheader("Applications Pipeline")
        f1, f2, f3 = st.columns([2, 1.3, 1])
        with f1:
            search = st.text_input("Search Student, Roll No, Company, or Drive", key="adm_app_q")
        with f2:
            drv_options = {"All Drives": None} | {
                f"{d.company.name} — {d.job_role}": d.id for d in drives
            }
            sel_drv = st.selectbox("Filter by Drive", list(drv_options.keys()))
        with f3:
            status_filter = st.selectbox("Status", ["All"] + APPLICATION_STATUSES)

        try:
            with get_db_session() as session:
                apps = list_applications(
                    session,
                    drive_id=drv_options[sel_drv],
                    status=status_filter,
                    search=search,
                )
        except Exception as exc:
            st.error(f"Error loading applications: {exc}")
            return

        if not apps:
            st.info("No applications match the selected filters.")
            return

        app_df = pd.DataFrame(
            [
                {
                    "App ID": a.id,
                    "Roll No": a.student.roll_number,
                    "Student": a.student.full_name,
                    "Branch": a.student.branch,
                    "CGPA": float(a.student.cgpa),
                    "Company": a.drive.company.name,
                    "Drive": a.drive.title,
                    "Package (LPA)": float(a.drive.package_lpa),
                    "Status": a.status,
                    "Eligibility": "Verified" if a.eligibility_verified else "No",
                    "Applied At": a.applied_at.strftime("%Y-%m-%d %H:%M"),
                    "Remarks": a.remarks or "",
                }
                for a in apps
            ]
        )
        st.dataframe(
            app_df,
            width="stretch",
            hide_index=True,
            column_config={
                "CGPA": st.column_config.NumberColumn(format="%.2f"),
                "Package (LPA)": st.column_config.NumberColumn(format="%.2f"),
            },
        )

    with st.container(border=True):
        st.markdown("#### Update Application Status")
        app_map = {
            f"#{a.id} — {a.student.roll_number} ({a.student.full_name}) → {a.drive.company.name} [{a.status}]": a
            for a in apps
        }
        sel_app_label = st.selectbox("Select Application", list(app_map.keys()))
        sel_app = app_map[sel_app_label]

        with st.form("update_app_status_form"):
            u1, u2 = st.columns([1, 2])
            with u1:
                new_status = st.selectbox(
                    "New Status",
                    APPLICATION_STATUSES,
                    index=APPLICATION_STATUSES.index(sel_app.status)
                    if sel_app.status in APPLICATION_STATUSES
                    else 0,
                )
            with u2:
                remarks = st.text_input("Remarks", value=sel_app.remarks or "")

            if st.form_submit_button("Update Application Status", type="primary"):
                try:
                    with get_db_session() as session:
                        ok, msg = update_application_status(
                            session,
                            application_id=sel_app.id,
                            new_status=new_status,
                            remarks=remarks,
                        )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                except Exception as exc:
                    st.error(f"Could not update status: {exc}")


def _render_reports_section() -> None:
    st.subheader("Placement Cell Reports & CSV Exports")
    st.caption("All reports are generated live from PostgreSQL.")

    try:
        with get_db_session() as session:
            branch_df = get_branch_placement_df(session)
            comp_df = get_company_applications_df(session)
            elig_df = get_eligibility_vs_ineligible_df(session)
            students = list_students(session, limit=2000)
            apps = list_applications(session)
    except Exception as exc:
        st.error(f"Failed to generate reports: {exc}")
        return

    students_df = pd.DataFrame(
        [
            {
                "roll_number": s.roll_number,
                "full_name": s.full_name,
                "email": s.email,
                "branch": s.branch,
                "cgpa": float(s.cgpa),
                "graduation_year": s.graduation_year,
                "backlogs": s.backlogs,
                "internships_count": s.internships_count,
                "is_placed": s.is_placed,
                "placed_package_lpa": float(s.placed_package_lpa)
                if s.placed_package_lpa is not None
                else None,
            }
            for s in students
        ]
    )

    selected_df = pd.DataFrame(
        [
            {
                "application_id": a.id,
                "roll_number": a.student.roll_number,
                "student_name": a.student.full_name,
                "branch": a.student.branch,
                "cgpa": float(a.student.cgpa),
                "company": a.drive.company.name,
                "role": a.drive.job_role,
                "package_lpa": float(a.drive.package_lpa),
                "status": a.status,
                "applied_at": a.applied_at.isoformat(),
            }
            for a in apps
            if a.status == "Selected"
        ]
    )

    c1, c2 = st.columns(2, gap="large")
    with c1:
        with st.container(border=True):
            st.markdown("##### 1. Branch-wise Placement Report")
            st.dataframe(branch_df, width="stretch", hide_index=True)
            st.download_button(
                "Download Branch Report (CSV)",
                branch_df.to_csv(index=False).encode("utf-8"),
                file_name="branch_placement_report.csv",
                mime="text/csv",
            )

        with st.container(border=True):
            st.markdown("##### 3. Open Drive Eligibility Report")
            st.dataframe(elig_df, width="stretch", hide_index=True)
            st.download_button(
                "Download Eligibility Report (CSV)",
                elig_df.to_csv(index=False).encode("utf-8"),
                file_name="drive_eligibility_report.csv",
                mime="text/csv",
            )

    with c2:
        with st.container(border=True):
            st.markdown("##### 2. Company-wise Recruitment Report")
            st.dataframe(comp_df, width="stretch", hide_index=True)
            st.download_button(
                "Download Company Report (CSV)",
                comp_df.to_csv(index=False).encode("utf-8"),
                file_name="company_recruitment_report.csv",
                mime="text/csv",
            )

        with st.container(border=True):
            st.markdown("##### 4. Selected Candidates & Student Roster")
            st.dataframe(selected_df, width="stretch", hide_index=True)
            d_col1, d_col2 = st.columns(2)
            d_col1.download_button(
                "Selected Candidates (CSV)",
                selected_df.to_csv(index=False).encode("utf-8"),
                file_name="selected_candidates_report.csv",
                mime="text/csv",
                width="stretch",
            )
            d_col2.download_button(
                "Full Student Roster (CSV)",
                students_df.to_csv(index=False).encode("utf-8"),
                file_name="student_roster_report.csv",
                mime="text/csv",
                width="stretch",
            )


def _render_achievement_verification_section(admin_id: int) -> None:
    """Render the dedicated Admin Achievement Verification management page."""
    try:
        with get_db_session() as session:
            verif_kpis = get_achievement_verification_kpis(session)
            org_options = ["All"] + list_distinct_achievement_organizations(session)
    except Exception as exc:
        st.error(f"Error loading achievement verification metrics: {exc}")
        return

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card(
            "Total Submissions",
            f"{verif_kpis['total_submissions']:,}",
            "All Achievement Claims",
            navy=True,
        )
    with k2:
        render_kpi_card(
            "Pending Verifications",
            f"{verif_kpis['pending_verifications']:,}",
            "Awaiting Review",
        )
    with k3:
        render_kpi_card(
            "Verified Achievements",
            f"{verif_kpis['verified_achievements']:,}",
            "Evidence Confirmed",
            navy=True,
        )
    with k4:
        render_kpi_card(
            "Rejected Achievements",
            f"{verif_kpis['rejected_achievements']:,}",
            "Declined",
        )
    with k5:
        render_kpi_card(
            "More Info Requested",
            f"{verif_kpis['more_info_requested']:,}",
            "Pending Student Response",
            navy=True,
        )

    with st.container(border=True):
        st.subheader("Achievement Verification Queue")
        f1, f2, f3, f4 = st.columns([1.4, 1, 1.1, 1.1])
        with f1:
            student_q = st.text_input(
                "Filter by Student (Name, Roll No, or Email)",
                key="adm_ach_student_q",
            )
        with f2:
            cat_filter = st.selectbox(
                "Achievement Category",
                ["All"] + ACHIEVEMENT_CATEGORIES,
                key="adm_ach_cat",
            )
        with f3:
            org_filter = st.selectbox(
                "Organization",
                org_options,
                key="adm_ach_org",
            )
        with f4:
            status_filter = st.selectbox(
                "Verification Status",
                ["All"] + VERIFICATION_STATUSES,
                key="adm_ach_status",
            )

        try:
            with get_db_session() as session:
                records = list_all_achievements(
                    session,
                    student_query=student_q,
                    achievement_type=cat_filter,
                    organization=org_filter,
                    status=status_filter,
                )
        except Exception as exc:
            st.error(f"Error querying achievement submissions: {exc}")
            return

        if not records:
            st.info("No achievement submissions match the selected filters.")
            return

        table_df = pd.DataFrame(
            [
                {
                    "ID": r.verification_id,
                    "Roll No": r.student.roll_number,
                    "Student": r.student.full_name,
                    "Category": r.achievement_type,
                    "Title": r.title,
                    "Organization": r.organization,
                    "Completed": str(r.completion_date),
                    "Status": r.status,
                    "Method": r.verification_method or "-",
                    "Submitted": r.submitted_at.strftime("%Y-%m-%d %H:%M"),
                }
                for r in records
            ]
        )
        st.dataframe(table_df, width="stretch", hide_index=True)

    with st.container(border=True):
        st.subheader("Open Submission & Evidence Review")
        rec_map = {
            f"#{r.verification_id} — {r.student.roll_number} ({r.student.full_name}) | "
            f"{r.title} [{r.status}]": r
            for r in records
        }
        selected_label = st.selectbox(
            "Select Submission to Review",
            list(rec_map.keys()),
            key="adm_ach_select",
        )
        sel = rec_map[selected_label]

        col_info, col_preview = st.columns([1.05, 1.15], gap="large")

        with col_info:
            badge_html = verification_status_badge_html(sel.status)
            st.markdown(
                f"<strong>Submission #{sel.verification_id}</strong> &nbsp; {badge_html}",
                unsafe_allow_html=True,
            )
            st.markdown("##### Student Information")
            stu_info_df = pd.DataFrame(
                [
                    {"Field": "Student Name", "Value": sel.student.full_name},
                    {"Field": "Roll Number", "Value": sel.student.roll_number},
                    {"Field": "Email", "Value": sel.student.email},
                    {
                        "Field": "Branch & Batch",
                        "Value": f"{sel.student.branch} • Batch {sel.student.graduation_year}",
                    },
                    {"Field": "CGPA", "Value": f"{float(sel.student.cgpa):.2f}"},
                ]
            )
            st.dataframe(stu_info_df, width="stretch", hide_index=True)

            st.markdown("##### Achievement Details")
            ach_info_df = pd.DataFrame(
                [
                    {"Field": "Title", "Value": sel.title},
                    {"Field": "Category", "Value": sel.achievement_type},
                    {"Field": "Issuing Organization", "Value": sel.organization},
                    {"Field": "Completion Date", "Value": str(sel.completion_date)},
                    {"Field": "Certificate ID", "Value": sel.certificate_id or "Not Provided"},
                    {
                        "Field": "Verification URL",
                        "Value": sel.verification_url or "Not Provided",
                    },
                    {
                        "Field": "Submitted On",
                        "Value": sel.submitted_at.strftime("%Y-%m-%d %H:%M"),
                    },
                    {
                        "Field": "Reviewed On",
                        "Value": sel.reviewed_at.strftime("%Y-%m-%d %H:%M")
                        if sel.reviewed_at
                        else "Not Reviewed Yet",
                    },
                    {
                        "Field": "Verification Method",
                        "Value": sel.verification_method or "Pending Review",
                    },
                ]
            )
            st.dataframe(ach_info_df, width="stretch", hide_index=True)

            if sel.verification_url:
                st.markdown(
                    f"Official Verification URL: [{html.escape(sel.verification_url)}]({sel.verification_url})"
                )
            if sel.student_notes:
                st.info(f"Student Notes / Clarification: {sel.student_notes}")
            if sel.admin_remarks:
                st.caption(f"Current Admin Remarks: {sel.admin_remarks}")

            with st.expander("Audit History"):
                if sel.audit_logs:
                    audit_df = pd.DataFrame(
                        [
                            {
                                "Timestamp": a.created_at.strftime("%Y-%m-%d %H:%M"),
                                "Actor": f"{a.actor_role.title()} #{a.actor_id}",
                                "Action": a.action,
                                "Transition": f"{a.previous_status or 'New'} -> {a.new_status}",
                                "Method": a.verification_method or "-",
                                "Remarks": a.remarks or "-",
                            }
                            for a in sel.audit_logs
                        ]
                    )
                    st.dataframe(audit_df, width="stretch", hide_index=True)
                else:
                    st.caption("No audit entries recorded.")

        with col_preview:
            st.markdown("##### Certificate / Supporting Document Preview")
            try:
                with get_db_session() as session:
                    doc_ok, doc_msg, doc_bytes, doc_name, doc_mime = get_achievement_document(
                        session,
                        verification_id=sel.verification_id,
                        actor_role="admin",
                        actor_id=admin_id,
                    )
            except Exception as exc:
                doc_ok, doc_msg, doc_bytes, doc_name, doc_mime = False, str(exc), None, None, None

            if doc_ok and doc_bytes is not None and doc_name:
                size_kb = len(doc_bytes) / 1024.0
                st.caption(f"File: `{doc_name}` • Type: `{doc_mime}` • Size: {size_kb:.1f} KB")
                if doc_mime in {"image/jpeg", "image/png"}:
                    st.image(doc_bytes, caption=doc_name, width="stretch")
                elif doc_mime == "application/pdf":
                    b64_pdf = base64.b64encode(doc_bytes).decode("ascii")
                    components.html(
                        f'<embed src="data:application/pdf;base64,{b64_pdf}" '
                        f'type="application/pdf" width="100%" height="420px" />',
                        height=430,
                    )
                st.download_button(
                    f"Download Document ({doc_name})",
                    data=doc_bytes,
                    file_name=doc_name,
                    mime=doc_mime or "application/octet-stream",
                    key=f"adm_dl_ach_{sel.verification_id}",
                    width="stretch",
                )
            else:
                st.error(f"Could not load document preview: {doc_msg}")

            st.divider()
            st.markdown("##### Admin Verification Decision")
            st.caption(
                "Mark Verified only after reviewing supporting evidence (certificate preview, "
                "official URL, certificate ID, QR code, or organization confirmation)."
            )
            with st.form(f"adm_review_form_{sel.verification_id}"):
                method_idx = (
                    VERIFICATION_METHODS.index(sel.verification_method)
                    if sel.verification_method in VERIFICATION_METHODS
                    else 0
                )
                chosen_method = st.selectbox(
                    "Verification Method*",
                    VERIFICATION_METHODS,
                    index=method_idx,
                    key=f"adm_method_{sel.verification_id}",
                )
                remarks_input = st.text_area(
                    "Admin Remarks (Required for Reject and Request More Information)",
                    value=sel.admin_remarks or "",
                    placeholder="Document evidence checked, reason for rejection, or clarification needed.",
                    key=f"adm_remarks_{sel.verification_id}",
                    height=95,
                )

                b_ver, b_rej, b_info = st.columns(3)
                btn_verify = b_ver.form_submit_button(
                    "Verify", type="primary", width="stretch"
                )
                btn_reject = b_rej.form_submit_button(
                    "Reject", width="stretch"
                )
                btn_more = b_info.form_submit_button(
                    "Request More Information", width="stretch"
                )

                chosen_action = None
                if btn_verify:
                    chosen_action = "Verify"
                elif btn_reject:
                    chosen_action = "Reject"
                elif btn_more:
                    chosen_action = "Request More Information"

                if chosen_action is not None:
                    try:
                        with get_db_session() as session:
                            ok, msg = review_achievement(
                                session,
                                verification_id=sel.verification_id,
                                admin_id=admin_id,
                                action=chosen_action,
                                verification_method=chosen_method,
                                admin_remarks=remarks_input,
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Verification update failed: {exc}")


if __name__ == "__main__":
    st.set_page_config(page_title="Admin Dashboard", layout="wide")
    render_admin_dashboard()
