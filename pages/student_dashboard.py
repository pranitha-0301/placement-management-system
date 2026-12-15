"""Student Dashboard for profile management, eligibility checks, and drive applications."""

from __future__ import annotations

import html
from datetime import date

import pandas as pd
import streamlit as st

from config import ACHIEVEMENT_CATEGORIES
from database.connection import get_db_session
from modules.achievements import (
    get_achievement_document,
    list_student_achievements,
    provide_additional_achievement_info,
    submit_achievement,
)
from modules.applications import list_applications, submit_application, withdraw_application
from modules.eligibility import get_student_drive_overview
from modules.students import (
    add_student_certification,
    delete_student_certification,
    delete_student_skill,
    get_student_by_id,
    update_student_permitted_profile,
    upsert_student_skill,
)
from utils.ui_theme import (
    inject_corporate_theme,
    render_kpi_card,
    render_page_header,
    verification_status_badge_html,
)


def render_student_dashboard() -> None:
    """Render the complete Student experience with role-based access enforcement."""
    inject_corporate_theme()

    if st.session_state.get("auth_role") != "student" or not st.session_state.get("auth_user_id"):
        st.error("Access denied. Please sign in with a Student account.")
        st.stop()

    student_id = int(st.session_state["auth_user_id"])

    try:
        with get_db_session() as session:
            student = get_student_by_id(session, student_id)
            if student is None:
                st.error("Student profile could not be loaded from PostgreSQL.")
                return
            drive_rows = get_student_drive_overview(session, student_id)
            my_apps = list_applications(session, student_id=student_id)
            my_achievements = list_student_achievements(session, student_id)
    except Exception as exc:
        st.error(f"Database error while loading student dashboard: {exc}")
        return

    with st.sidebar:
        st.markdown("### Student Portal")
        st.markdown(f"**{student.full_name}**")
        st.caption(f"{student.roll_number} • {student.branch} • Batch {student.graduation_year}")
        st.divider()
        section = st.radio(
            "Navigation",
            [
                "Overview & Profile",
                "Placement Drives & Eligibility",
                "My Applications",
                "Skills & Certifications",
                "Achievements & Verification",
            ],
            key="student_nav",
        )
        st.divider()
        if st.button("Logout", width="stretch", key="student_logout"):
            for key in ("auth_role", "auth_user_id", "auth_name", "auth_email"):
                st.session_state.pop(key, None)
            st.rerun()

    render_page_header(
        "Student Placement Dashboard",
        f"{student.full_name} ({student.roll_number}) — Track eligibility, skills, and applications.",
    )

    eligible_open_count = sum(
        1
        for r in drive_rows
        if r["eligibility"].is_eligible and r["drive"].status == "Open"
    )
    applied_count = len(my_apps)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "CGPA & Academics",
            f"{float(student.cgpa):.2f}",
            f"{student.branch} • Backlogs: {student.backlogs}",
            navy=True,
        )
    with c2:
        render_kpi_card("Eligible Drives", str(eligible_open_count), "Currently Open for You")
    with c3:
        render_kpi_card(
            "Applications",
            str(applied_count),
            f"{len(student.skills)} Skills • {len(student.certifications)} Certs",
            navy=True,
        )
    with c4:
        status_title = "Placed" if student.is_placed else "Active"
        status_sub = (
            f"Offer: {float(student.placed_package_lpa):.2f} LPA"
            if student.is_placed and student.placed_package_lpa
            else f"Graduating Batch {student.graduation_year}"
        )
        render_kpi_card("Placement Status", status_title, status_sub)

    if section == "Overview & Profile":
        _render_profile_section(student, my_apps, my_achievements)
    elif section == "Placement Drives & Eligibility":
        _render_drives_section(student, drive_rows)
    elif section == "My Applications":
        _render_applications_section(student_id, my_apps)
    elif section == "Skills & Certifications":
        _render_skills_certs_section(student_id, student)
    elif section == "Achievements & Verification":
        _render_achievements_section(student_id, my_achievements)


def _render_profile_section(student, my_apps: list, my_achievements: list) -> None:
    col_left, col_right = st.columns([1.1, 1], gap="large")

    with col_left:
        with st.container(border=True):
            st.subheader("Verified Academic Profile")
            profile_df = pd.DataFrame(
                [
                    {"Field": "Roll Number", "Value": student.roll_number},
                    {"Field": "Email", "Value": student.email},
                    {"Field": "Branch", "Value": student.branch},
                    {"Field": "CGPA", "Value": f"{float(student.cgpa):.2f} / 10.00"},
                    {"Field": "Graduation Year", "Value": str(student.graduation_year)},
                    {"Field": "Active Backlogs", "Value": str(student.backlogs)},
                    {
                        "Field": "Aptitude Score",
                        "Value": f"{float(student.aptitude_score):.1f}"
                        if student.aptitude_score is not None
                        else "Not Recorded",
                    },
                    {
                        "Field": "Placement Status",
                        "Value": "Placed" if student.is_placed else "Active / Seeking",
                    },
                ]
            )
            st.dataframe(profile_df, width="stretch", hide_index=True)
            st.caption(
                "Academic fields (CGPA, Branch, Graduation Year, Backlogs) are verified by the "
                "Training & Placement Cell."
            )

    with col_right:
        with st.container(border=True):
            st.subheader("Update Permitted Profile Details")
            with st.form("student_profile_edit_form"):
                full_name = st.text_input("Full Name", value=student.full_name)
                f1, f2, f3 = st.columns(3)
                with f1:
                    internships = st.number_input(
                        "Internships",
                        min_value=0,
                        max_value=20,
                        value=int(student.internships_count),
                        step=1,
                    )
                with f2:
                    projects = st.number_input(
                        "Projects",
                        min_value=0,
                        max_value=50,
                        value=int(student.projects_count),
                        step=1,
                    )
                with f3:
                    hackathons = st.number_input(
                        "Hackathons",
                        min_value=0,
                        max_value=50,
                        value=int(student.hackathons_count),
                        step=1,
                    )
                workex = st.checkbox(
                    "Prior Work / Industrial Experience", value=bool(student.work_experience)
                )
                submitted = st.form_submit_button(
                    "Save Profile Changes", type="primary", width="stretch"
                )
                if submitted:
                    try:
                        with get_db_session() as session:
                            ok, msg = update_student_permitted_profile(
                                session,
                                student.id,
                                full_name=full_name,
                                internships_count=int(internships),
                                projects_count=int(projects),
                                hackathons_count=int(hackathons),
                                work_experience=workex,
                            )
                        if ok:
                            st.session_state["auth_name"] = full_name.strip()
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Could not update profile: {exc}")

        if my_apps:
            with st.container(border=True):
                st.markdown("#### Recent Applications")
                recent_df = pd.DataFrame(
                    [
                        {
                            "Company": a.drive.company.name,
                            "Role": a.drive.job_role,
                            "Package (LPA)": float(a.drive.package_lpa),
                            "Status": a.status,
                        }
                        for a in my_apps[:4]
                    ]
                )
                st.dataframe(recent_df, width="stretch", hide_index=True)

        with st.container(border=True):
            st.markdown("#### Achievement Verification Status")
            if my_achievements:
                ach_df = pd.DataFrame(
                    [
                        {
                            "Title": a.title,
                            "Category": a.achievement_type,
                            "Organization": a.organization,
                            "Status": a.status,
                            "Admin Remarks": a.admin_remarks or "-",
                        }
                        for a in my_achievements[:5]
                    ]
                )
                st.dataframe(ach_df, width="stretch", hide_index=True)
            else:
                st.caption(
                    "No achievement verification requests yet. Use 'Achievements & Verification' "
                    "in the sidebar to submit certifications, internships, or hackathons."
                )


def _render_drives_section(student, drive_rows: list[dict]) -> None:
    st.subheader("Placement Drives & Automatic Eligibility Check")
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search_q = st.text_input("Search Company, Drive Title, or Role", key="stu_drive_search")
    with f2:
        elig_filter = st.selectbox(
            "Eligibility Filter",
            ["All Drives", "Eligible Only", "Ineligible Only"],
            key="stu_elig_filter",
        )
    with f3:
        status_filter = st.selectbox(
            "Drive Status", ["All", "Open", "Closed", "Upcoming", "Completed"], index=1
        )

    filtered = []
    q = (search_q or "").strip().lower()
    for row in drive_rows:
        drive = row["drive"]
        company = row["company"]
        elig = row["eligibility"]
        if status_filter != "All" and drive.status != status_filter:
            continue
        if elig_filter == "Eligible Only" and not elig.is_eligible:
            continue
        if elig_filter == "Ineligible Only" and elig.is_eligible:
            continue
        if q and not (
            q in company.name.lower()
            or q in drive.title.lower()
            or q in drive.job_role.lower()
        ):
            continue
        filtered.append(row)

    if not filtered:
        st.info("No placement drives match your current filters.")
        return

    filtered.sort(key=lambda row: not row["eligibility"].is_eligible)

    for row in filtered:
        drive = row["drive"]
        company = row["company"]
        elig = row["eligibility"]
        app = row["application"]

        badge = (
            '<span class="badge-eligible">ELIGIBLE</span>'
            if elig.is_eligible
            else '<span class="badge-ineligible">NOT ELIGIBLE</span>'
        )

        with st.container(border=True):
            top_l, top_r = st.columns([3.2, 1.2], gap="medium")
            with top_l:
                st.markdown(
                    f"**{company.name}** — {drive.title} &nbsp;{badge}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"{drive.job_role} • {float(drive.package_lpa):.2f} LPA • {company.location} • "
                    f"Drive: {drive.drive_date} • Deadline: {drive.application_deadline}"
                )
                st.markdown(
                    f"**Requirements:** Min CGPA `{float(drive.min_cgpa):.2f}` | "
                    f"Max Backlogs `{drive.max_backlogs}` | Branches `{drive.eligible_branches}` | "
                    f"Batch `{drive.eligible_graduation_year}`"
                    + (
                        f" | Min Internships `{drive.min_internships}`"
                        if drive.min_internships
                        else ""
                    )
                    + (
                        f" | Min Aptitude `{float(drive.min_aptitude_score):.1f}`"
                        if float(drive.min_aptitude_score or 0) > 0
                        else ""
                    )
                    + (f" | Skills `{drive.required_skills}`" if drive.required_skills else "")
                )

                with st.expander("View Eligibility Criteria Check"):
                    for reason in elig.passed_reasons:
                        st.markdown(f"- :green[PASS] {reason}")
                    for reason in elig.failed_reasons:
                        st.markdown(f"- :red[FAIL] {reason}")

            with top_r:
                if app is not None:
                    st.info(f"Status: **{app.status}**")
                elif elig.is_eligible:
                    with st.expander("Apply to this role"):
                        with st.form(f"apply_form_{drive.id}"):
                            st.caption(
                                f"Applying as {student.full_name} ({student.roll_number}) • "
                                f"{student.email} • {student.branch}, Batch {student.graduation_year}"
                            )
                            application_message = st.text_area(
                                "Message to the recruiter (optional)",
                                placeholder="Share why you are interested in this role.",
                                key=f"application_message_{drive.id}",
                            )
                            submitted = st.form_submit_button(
                                "Submit Application", type="primary", width="stretch"
                            )
                        if submitted:
                            try:
                                with get_db_session() as session:
                                    ok, msg, _ = submit_application(
                                        session,
                                        student_id=student.id,
                                        drive_id=drive.id,
                                        remarks=application_message,
                                    )
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                            except Exception as exc:
                                st.error(f"Application submission failed: {exc}")
                else:
                    st.button(
                        "Ineligible to Apply",
                        key=f"blocked_btn_{drive.id}",
                        disabled=True,
                        width="stretch",
                    )
                    st.caption(elig.failed_reasons[0])


def _render_applications_section(student_id: int, my_apps: list) -> None:
    with st.container(border=True):
        st.subheader("Applied Companies & Application Status")
        if not my_apps:
            st.info("You have not applied to any placement drives yet.")
            return

        table_rows = [
            {
                "ID": a.id,
                "Company": a.drive.company.name,
                "Drive": a.drive.title,
                "Role": a.drive.job_role,
                "Package (LPA)": float(a.drive.package_lpa),
                "Status": a.status,
                "Applied On": a.applied_at.strftime("%Y-%m-%d %H:%M"),
                "Remarks": a.remarks or "",
            }
            for a in my_apps
        ]
        st.dataframe(
            pd.DataFrame(table_rows),
            width="stretch",
            hide_index=True,
            column_config={"Package (LPA)": st.column_config.NumberColumn(format="%.2f")},
        )

    withdrawable = [a for a in my_apps if a.status in {"Applied", "Shortlisted"}]
    if withdrawable:
        with st.container(border=True):
            st.markdown("#### Withdraw an Active Application")
            options = {
                f"#{a.id} — {a.drive.company.name} ({a.drive.job_role}) [{a.status}]": a.id
                for a in withdrawable
            }
            w1, w2 = st.columns([3, 1])
            with w1:
                selected_label = st.selectbox(
                    "Select Application", list(options.keys()), label_visibility="collapsed"
                )
            with w2:
                if st.button("Withdraw", type="secondary", width="stretch"):
                    try:
                        with get_db_session() as session:
                            ok, msg = withdraw_application(
                                session,
                                student_id=student_id,
                                application_id=options[selected_label],
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Could not withdraw application: {exc}")


def _render_skills_certs_section(student_id: int, student) -> None:
    col_skills, col_certs = st.columns(2, gap="large")

    with col_skills:
        with st.container(border=True):
            st.subheader("Technical & Soft Skills")
            if student.skills:
                skill_df = pd.DataFrame(
                    [
                        {
                            "Skill": s.skill_name,
                            "Proficiency": float(s.proficiency_score),
                            "Level": s.proficiency_level,
                        }
                        for s in student.skills
                    ]
                )
                st.dataframe(
                    skill_df,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Proficiency": st.column_config.ProgressColumn(
                            min_value=0.0, max_value=10.0, format="%.1f / 10"
                        )
                    },
                )
            else:
                st.info("No skills recorded yet.")

            with st.form("add_skill_form"):
                skill_name = st.text_input("Skill Name (e.g. Python, SQL, DSA)")
                prof_score = st.slider("Proficiency Score", 1.0, 10.0, 7.0, 0.5)
                if st.form_submit_button("Add / Update Skill", type="primary", width="stretch"):
                    try:
                        with get_db_session() as session:
                            ok, msg = upsert_student_skill(
                                session,
                                student_id,
                                skill_name=skill_name,
                                proficiency_score=prof_score,
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Error saving skill: {exc}")

            if student.skills:
                skill_map = {
                    f"{s.skill_name} ({float(s.proficiency_score):.1f})": s.id
                    for s in student.skills
                }
                s1, s2 = st.columns([2.5, 1])
                with s1:
                    del_skill_label = st.selectbox(
                        "Remove Skill", list(skill_map.keys()), label_visibility="collapsed"
                    )
                with s2:
                    if st.button("Remove Skill", width="stretch"):
                        try:
                            with get_db_session() as session:
                                ok, msg = delete_student_skill(
                                    session, student_id, skill_map[del_skill_label]
                                )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                        except Exception as exc:
                            st.error(f"Error removing skill: {exc}")

    with col_certs:
        with st.container(border=True):
            st.subheader("Certifications")
            if student.certifications:
                cert_df = pd.DataFrame(
                    [
                        {
                            "Title": c.title,
                            "Organization": c.issuing_organization,
                            "Credential ID": c.credential_id or "-",
                            "Year": c.issue_year or "-",
                        }
                        for c in student.certifications
                    ]
                )
                st.dataframe(cert_df, width="stretch", hide_index=True)
            else:
                st.info("No certifications listed yet.")

            with st.form("add_cert_form"):
                cert_title = st.text_input("Certification Title")
                cert_org = st.text_input("Issuing Organization")
                c_a, c_b = st.columns(2)
                with c_a:
                    cred_id = st.text_input("Credential ID (optional)")
                with c_b:
                    issue_year = st.number_input("Issue Year", min_value=2015, max_value=2030, value=2025)
                if st.form_submit_button("Add Certification", type="primary", width="stretch"):
                    try:
                        with get_db_session() as session:
                            ok, msg = add_student_certification(
                                session,
                                student_id,
                                title=cert_title,
                                issuing_organization=cert_org,
                                credential_id=cred_id,
                                issue_year=int(issue_year),
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Error adding certification: {exc}")

            if student.certifications:
                cert_map = {
                    f"{c.title} — {c.issuing_organization}": c.id
                    for c in student.certifications
                }
                c1, c2 = st.columns([2.5, 1])
                with c1:
                    del_cert_label = st.selectbox(
                        "Remove Certification", list(cert_map.keys()), label_visibility="collapsed"
                    )
                with c2:
                    if st.button("Remove Cert", width="stretch"):
                        try:
                            with get_db_session() as session:
                                ok, msg = delete_student_certification(
                                    session, student_id, cert_map[del_cert_label]
                                )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                        except Exception as exc:
                            st.error(f"Error removing certification: {exc}")


def _render_achievements_section(student_id: int, my_achievements: list) -> None:
    """Allow students to submit achievements with evidence and respond to admin remarks."""
    pending_cnt = sum(1 for a in my_achievements if a.status == "Pending Verification")
    verified_cnt = sum(1 for a in my_achievements if a.status == "Verified")
    more_info_cnt = sum(1 for a in my_achievements if a.status == "More Information Required")
    rejected_cnt = sum(1 for a in my_achievements if a.status == "Rejected")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Pending Verification", str(pending_cnt), "Awaiting Admin Review", navy=True)
    with k2:
        render_kpi_card("Verified", str(verified_cnt), "Admin Evidence Confirmed")
    with k3:
        render_kpi_card("More Information Required", str(more_info_cnt), "Action Needed", navy=True)
    with k4:
        render_kpi_card("Rejected", str(rejected_cnt), "Not Approved")

    col_submit, col_list = st.columns([1, 1.35], gap="large")

    with col_submit:
        with st.container(border=True):
            st.subheader("Submit Achievement for Verification")
            st.caption(
                "Submissions start as Pending Verification and are reviewed by the Training & "
                "Placement Cell before being marked Verified."
            )
            with st.form("submit_achievement_form", clear_on_submit=True):
                ach_title = st.text_input("Achievement Title*", placeholder="e.g. AWS Cloud Practitioner")
                c_cat, c_date = st.columns(2)
                with c_cat:
                    ach_category = st.selectbox("Achievement Category*", ACHIEVEMENT_CATEGORIES)
                with c_date:
                    completion_dt = st.date_input("Completion Date*", value=date.today(), max_value=date.today())
                ach_org = st.text_input("Issuing Organization*", placeholder="e.g. Amazon Web Services")
                c_id, c_url = st.columns(2)
                with c_id:
                    cert_id = st.text_input("Certificate ID (optional)")
                with c_url:
                    verif_url = st.text_input(
                        "Official Verification URL (optional)",
                        placeholder="https://...",
                    )
                stu_notes = st.text_area(
                    "Additional Context (optional)",
                    placeholder="Briefly describe the achievement or credential details.",
                    height=80,
                )
                uploaded_doc = st.file_uploader(
                    "Supporting Certificate / Document* (PDF, JPG, PNG • Max 5 MB)",
                    type=["pdf", "jpg", "jpeg", "png"],
                    key="ach_doc_upload",
                )
                submitted = st.form_submit_button(
                    "Submit for Verification", type="primary", width="stretch"
                )
                if submitted:
                    doc_name = uploaded_doc.name if uploaded_doc is not None else None
                    doc_bytes = uploaded_doc.getvalue() if uploaded_doc is not None else None
                    try:
                        with get_db_session() as session:
                            ok, msg, _ = submit_achievement(
                                session,
                                student_id=student_id,
                                achievement_type=ach_category,
                                title=ach_title,
                                organization=ach_org,
                                completion_date=completion_dt,
                                certificate_id=cert_id,
                                verification_url=verif_url,
                                document_name=doc_name,
                                document_bytes=doc_bytes,
                                student_notes=stu_notes,
                            )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as exc:
                        st.error(f"Could not submit achievement: {exc}")

    with col_list:
        with st.container(border=True):
            st.subheader("My Achievement Verifications")
            if not my_achievements:
                st.info("You have not submitted any achievements for verification yet.")
                return

            for item in my_achievements:
                badge_html = verification_status_badge_html(item.status)
                with st.container(border=True):
                    st.markdown(
                        f"<strong>{html.escape(item.title)}</strong> &nbsp; {badge_html}",
                        unsafe_allow_html=True,
                    )
                    st.caption(
                        f"{item.achievement_type} • {item.organization} • Completed: {item.completion_date} • "
                        f"Submitted: {item.submitted_at.strftime('%Y-%m-%d %H:%M')}"
                    )

                    meta_parts = []
                    if item.certificate_id:
                        meta_parts.append(f"Certificate ID: `{item.certificate_id}`")
                    if item.verification_method:
                        meta_parts.append(f"Method: `{item.verification_method}`")
                    if meta_parts:
                        st.markdown(" | ".join(meta_parts))

                    if item.verification_url:
                        st.markdown(f"Official Verification Link: [{item.verification_url}]({item.verification_url})")

                    if item.admin_remarks:
                        if item.status == "Rejected":
                            st.error(f"Admin Remarks: {item.admin_remarks}")
                        elif item.status == "More Information Required":
                            st.warning(f"Admin Remarks: {item.admin_remarks}")
                        else:
                            st.info(f"Admin Remarks: {item.admin_remarks}")

                    # Authorized student download of own document
                    try:
                        with get_db_session() as session:
                            doc_ok, _, doc_bytes, doc_name, doc_mime = get_achievement_document(
                                session,
                                verification_id=item.verification_id,
                                actor_role="student",
                                actor_id=student_id,
                            )
                        if doc_ok and doc_bytes and doc_name:
                            st.download_button(
                                f"Download Uploaded Proof ({doc_name})",
                                data=doc_bytes,
                                file_name=doc_name,
                                mime=doc_mime or "application/octet-stream",
                                key=f"stu_dl_ach_{item.verification_id}",
                            )
                    except Exception:
                        pass

                    if item.status == "More Information Required":
                        with st.expander("Provide Additional Information Requested by Admin", expanded=True):
                            with st.form(f"stu_more_info_{item.verification_id}"):
                                add_notes = st.text_area(
                                    "Clarification / Additional Details*",
                                    value=item.student_notes or "",
                                    key=f"stu_notes_{item.verification_id}",
                                )
                                upd_cert_id = st.text_input(
                                    "Certificate ID (optional)",
                                    value=item.certificate_id or "",
                                    key=f"stu_cid_{item.verification_id}",
                                )
                                upd_url = st.text_input(
                                    "Official Verification URL (optional)",
                                    value=item.verification_url or "",
                                    key=f"stu_url_{item.verification_id}",
                                )
                                upd_doc = st.file_uploader(
                                    "Replace Supporting Document (optional PDF, JPG, PNG • Max 5 MB)",
                                    type=["pdf", "jpg", "jpeg", "png"],
                                    key=f"stu_reupload_{item.verification_id}",
                                )
                                if st.form_submit_button(
                                    "Submit Additional Information",
                                    type="primary",
                                    width="stretch",
                                ):
                                    try:
                                        with get_db_session() as session:
                                            ok, msg = provide_additional_achievement_info(
                                                session,
                                                verification_id=item.verification_id,
                                                student_id=student_id,
                                                student_notes=add_notes,
                                                certificate_id=upd_cert_id,
                                                verification_url=upd_url,
                                                document_name=upd_doc.name if upd_doc else None,
                                                document_bytes=upd_doc.getvalue() if upd_doc else None,
                                            )
                                        if ok:
                                            st.success(msg)
                                            st.rerun()
                                        else:
                                            st.error(msg)
                                    except Exception as exc:
                                        st.error(f"Could not submit clarification: {exc}")


if __name__ == "__main__":
    st.set_page_config(page_title="Student Dashboard", layout="wide")
    render_student_dashboard()
