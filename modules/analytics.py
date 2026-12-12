"""Database-driven placement analytics queries and Plotly visualizations."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from database.models import Application, Company, PlacementDrive, Student
from modules.eligibility import count_eligible_students_for_open_drives, evaluate_eligibility

NAVY_PRIMARY = "#0F2942"
BLUE_ACCENT = "#1D4ED8"
BLUE_MID = "#3B82F6"
BLUE_LIGHT = "#93C5FD"
SLATE_MUTED = "#94A3B8"
BG_WHITE = "#FFFFFF"


def _apply_corporate_layout(fig: go.Figure, title: str) -> go.Figure:
    """Apply consistent navy-and-light-blue corporate theme to Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=NAVY_PRIMARY, family="Inter, sans-serif")),
        paper_bgcolor=BG_WHITE,
        plot_bgcolor="#F8FAFC",
        font=dict(color=NAVY_PRIMARY, family="Inter, sans-serif", size=12),
        height=370,
        margin=dict(l=20, r=20, t=56, b=32),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1", automargin=True)
    fig.update_yaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1", automargin=True)
    return fig


def get_admin_kpis(session: Session) -> dict[str, float | int]:
    """Compute all Admin dashboard KPI metrics directly from PostgreSQL."""
    total_students = session.execute(select(func.count(Student.id))).scalar_one() or 0
    total_companies = session.execute(select(func.count(Company.id))).scalar_one() or 0
    total_drives = session.execute(select(func.count(PlacementDrive.id))).scalar_one() or 0
    open_drives = (
        session.execute(
            select(func.count(PlacementDrive.id)).where(PlacementDrive.status == "Open")
        ).scalar_one()
        or 0
    )
    total_applications = session.execute(select(func.count(Application.id))).scalar_one() or 0
    selected_applications = (
        session.execute(
            select(func.count(Application.id)).where(Application.status == "Selected")
        ).scalar_one()
        or 0
    )
    placed_students = (
        session.execute(
            select(func.count(Student.id)).where(Student.is_placed.is_(True))
        ).scalar_one()
        or 0
    )
    eligible_students = count_eligible_students_for_open_drives(session)
    placement_percentage = (
        round((placed_students / total_students) * 100.0, 2) if total_students > 0 else 0.0
    )
    avg_package_lpa = session.execute(
        select(func.avg(Student.placed_package_lpa)).where(
            Student.is_placed.is_(True),
            Student.placed_package_lpa.is_not(None),
        )
    ).scalar_one()

    return {
        "total_students": int(total_students),
        "total_companies": int(total_companies),
        "total_drives": int(total_drives),
        "open_drives": int(open_drives),
        "eligible_students": int(eligible_students),
        "total_applications": int(total_applications),
        "selected_applications": int(selected_applications),
        "placed_students": int(placed_students),
        "placement_percentage": float(placement_percentage),
        "avg_package_lpa": round(float(avg_package_lpa), 2) if avg_package_lpa else 0.0,
    }


def get_branch_placement_df(session: Session) -> pd.DataFrame:
    """Query branch-wise student counts, placements, and average packages."""
    stmt = (
        select(
            Student.branch,
            func.count(Student.id).label("total_students"),
            func.sum(case((Student.is_placed.is_(True), 1), else_=0)).label("placed_students"),
            func.avg(Student.cgpa).label("avg_cgpa"),
            func.avg(Student.placed_package_lpa).label("avg_package_lpa"),
        )
        .group_by(Student.branch)
        .order_by(func.count(Student.id).desc())
    )
    rows = session.execute(stmt).all()
    if not rows:
        return pd.DataFrame(
            columns=[
                "branch",
                "total_students",
                "placed_students",
                "unplaced_students",
                "placement_rate",
                "avg_cgpa",
                "avg_package_lpa",
            ]
        )
    df = pd.DataFrame(
        [
            {
                "branch": r.branch,
                "total_students": int(r.total_students),
                "placed_students": int(r.placed_students or 0),
                "unplaced_students": int(r.total_students) - int(r.placed_students or 0),
                "placement_rate": round(
                    ((r.placed_students or 0) / r.total_students) * 100.0, 2
                )
                if r.total_students
                else 0.0,
                "avg_cgpa": round(float(r.avg_cgpa), 2) if r.avg_cgpa is not None else 0.0,
                "avg_package_lpa": (
                    round(float(r.avg_package_lpa), 2) if r.avg_package_lpa is not None else None
                ),
            }
            for r in rows
        ]
    )
    return df


def build_branch_placement_chart(df: pd.DataFrame) -> go.Figure:
    """Create grouped bar chart of Placed vs Unplaced students across branches."""
    if df.empty:
        return _apply_corporate_layout(go.Figure(), "Branch-wise Placement Statistics (No Data)")

    fig = go.Figure(
        data=[
            go.Bar(
                name="Placed",
                x=df["branch"],
                y=df["placed_students"],
                marker_color=BLUE_ACCENT,
                text=df["placement_rate"].map(lambda v: f"{v:.1f}%"),
                textposition="auto",
            ),
            go.Bar(
                name="Unplaced",
                x=df["branch"],
                y=df["unplaced_students"],
                marker_color=BLUE_LIGHT,
            ),
        ]
    )
    fig.update_layout(barmode="stack", xaxis_title="Branch", yaxis_title="Students")
    return _apply_corporate_layout(fig, "Branch-wise Placement Statistics")


def get_cgpa_distribution_df(session: Session) -> pd.DataFrame:
    """Query CGPA and placement outcome for all students."""
    rows = session.execute(select(Student.cgpa, Student.is_placed, Student.branch)).all()
    if not rows:
        return pd.DataFrame(columns=["cgpa", "status", "branch"])
    return pd.DataFrame(
        [
            {
                "cgpa": float(r.cgpa),
                "status": "Placed" if r.is_placed else "Unplaced",
                "branch": r.branch,
            }
            for r in rows
        ]
    )


def build_cgpa_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """Create CGPA histogram grouped by placement status."""
    if df.empty:
        return _apply_corporate_layout(go.Figure(), "CGPA Distribution (No Data)")
    fig = px.histogram(
        df,
        x="cgpa",
        color="status",
        nbins=20,
        barmode="overlay",
        color_discrete_map={"Placed": BLUE_ACCENT, "Unplaced": BLUE_LIGHT},
        labels={"cgpa": "CGPA", "status": "Placement Status"},
    )
    fig.update_layout(yaxis_title="Number of Students")
    return _apply_corporate_layout(fig, "CGPA Distribution by Placement Status")


def get_company_applications_df(session: Session) -> pd.DataFrame:
    """Query application and selection counts per recruiting company."""
    stmt = (
        select(
            Company.name.label("company_name"),
            func.count(Application.id).label("total_applications"),
            func.sum(case((Application.status == "Selected", 1), else_=0)).label(
                "selected_count"
            ),
            func.avg(PlacementDrive.package_lpa).label("avg_offered_lpa"),
        )
        .join(PlacementDrive, PlacementDrive.company_id == Company.id)
        .outerjoin(Application, Application.drive_id == PlacementDrive.id)
        .group_by(Company.name)
        .order_by(func.count(Application.id).desc(), Company.name.asc())
    )
    rows = session.execute(stmt).all()
    if not rows:
        return pd.DataFrame(
            columns=["company_name", "total_applications", "selected_count", "avg_offered_lpa"]
        )
    return pd.DataFrame(
        [
            {
                "company_name": r.company_name,
                "total_applications": int(r.total_applications or 0),
                "selected_count": int(r.selected_count or 0),
                "avg_offered_lpa": round(float(r.avg_offered_lpa), 2)
                if r.avg_offered_lpa
                else 0.0,
            }
            for r in rows
        ]
    )


def build_company_applications_chart(df: pd.DataFrame) -> go.Figure:
    """Create company-wise applications vs selections bar chart."""
    if df.empty:
        return _apply_corporate_layout(go.Figure(), "Company-wise Applications (No Data)")

    fig = go.Figure(
        data=[
            go.Bar(
                name="Total Applications",
                x=df["company_name"],
                y=df["total_applications"],
                marker_color=BLUE_MID,
            ),
            go.Bar(
                name="Selected",
                x=df["company_name"],
                y=df["selected_count"],
                marker_color=NAVY_PRIMARY,
            ),
        ]
    )
    fig.update_layout(barmode="group", xaxis_title="Company", yaxis_title="Count")
    return _apply_corporate_layout(fig, "Company-wise Applications & Selections")


def get_application_status_df(session: Session) -> pd.DataFrame:
    """Query counts grouped by application status."""
    stmt = select(Application.status, func.count(Application.id).label("count")).group_by(
        Application.status
    )
    rows = session.execute(stmt).all()
    if not rows:
        return pd.DataFrame(columns=["status", "count"])
    return pd.DataFrame([{"status": r.status, "count": int(r.count)} for r in rows])


def build_application_status_chart(df: pd.DataFrame) -> go.Figure:
    """Create donut chart of application outcomes and placement success rate."""
    if df.empty:
        return _apply_corporate_layout(go.Figure(), "Application Funnel Status (No Data)")
    color_map = {
        "Selected": "#15803D",
        "Interviewing": BLUE_ACCENT,
        "Shortlisted": BLUE_MID,
        "Applied": BLUE_LIGHT,
        "Rejected": "#DC2626",
        "Withdrawn": SLATE_MUTED,
    }
    fig = px.pie(
        df,
        names="status",
        values="count",
        hole=0.48,
        color="status",
        color_discrete_map=color_map,
    )
    return _apply_corporate_layout(fig, "Application Pipeline & Success Rate")


def get_eligibility_vs_ineligible_df(session: Session) -> pd.DataFrame:
    """Compute Eligible vs Ineligible student counts per Open placement drive."""
    open_drives = (
        session.execute(
            select(PlacementDrive)
            .options(selectinload(PlacementDrive.company))
            .where(PlacementDrive.status == "Open")
            .order_by(PlacementDrive.drive_date.asc())
        )
        .scalars()
        .all()
    )
    if not open_drives:
        return pd.DataFrame(columns=["drive_label", "eligible_count", "ineligible_count"])

    students = (
        session.execute(select(Student).options(selectinload(Student.skills))).scalars().all()
    )
    total = len(students)
    records = []
    for drive in open_drives:
        eligible = sum(1 for s in students if evaluate_eligibility(s, drive).is_eligible)
        records.append(
            {
                "drive_label": f"{drive.company.name}: {drive.job_role}",
                "eligible_count": eligible,
                "ineligible_count": total - eligible,
            }
        )
    return pd.DataFrame(records)


def build_eligibility_chart(df: pd.DataFrame) -> go.Figure:
    """Create stacked bar chart comparing eligible vs ineligible students per open drive."""
    if df.empty:
        return _apply_corporate_layout(
            go.Figure(), "Eligible vs Ineligible Students (No Open Drives)"
        )
    fig = go.Figure(
        data=[
            go.Bar(
                name="Eligible",
                x=df["drive_label"],
                y=df["eligible_count"],
                marker_color=BLUE_ACCENT,
            ),
            go.Bar(
                name="Ineligible",
                x=df["drive_label"],
                y=df["ineligible_count"],
                marker_color="#CBD5E1",
            ),
        ]
    )
    fig.update_layout(barmode="stack", xaxis_title="Open Placement Drive", yaxis_title="Students")
    return _apply_corporate_layout(fig, "Eligible vs Ineligible Students Across Open Drives")


def get_salary_analysis_df(session: Session) -> pd.DataFrame:
    """Query verified salary packages for placed students."""
    stmt = select(Student.branch, Student.placed_package_lpa, Student.cgpa).where(
        Student.is_placed.is_(True),
        Student.placed_package_lpa.is_not(None),
        Student.placed_package_lpa > 0,
    )
    rows = session.execute(stmt).all()
    if not rows:
        return pd.DataFrame(columns=["branch", "package_lpa", "cgpa"])
    return pd.DataFrame(
        [
            {
                "branch": r.branch,
                "package_lpa": float(r.placed_package_lpa),
                "cgpa": float(r.cgpa),
            }
            for r in rows
        ]
    )


def build_salary_analysis_chart(df: pd.DataFrame) -> go.Figure:
    """Create package distribution box plot across branches."""
    if df.empty:
        return _apply_corporate_layout(
            go.Figure(), "Salary Package Analysis (No Package Records)"
        )
    fig = px.box(
        df,
        x="branch",
        y="package_lpa",
        color="branch",
        color_discrete_sequence=[
            NAVY_PRIMARY,
            BLUE_ACCENT,
            BLUE_MID,
            "#0284C7",
            "#2563EB",
            "#60A5FA",
            "#1E40AF",
        ],
        labels={"branch": "Branch", "package_lpa": "Package (LPA)"},
    )
    fig.update_layout(showlegend=False)
    return _apply_corporate_layout(fig, "Salary Package (LPA) Distribution by Branch")


def compute_placement_feature_importance(session: Session) -> pd.DataFrame | None:
    """Use scikit-learn LogisticRegression to quantify placement predictors from DB records."""
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except Exception:
        return None

    rows = session.execute(
        select(
            Student.cgpa,
            Student.backlogs,
            Student.internships_count,
            Student.projects_count,
            Student.aptitude_score,
            Student.is_placed,
        )
    ).all()
    if len(rows) < 25:
        return None

    df = pd.DataFrame(
        [
            {
                "CGPA": float(r.cgpa),
                "Active Backlogs": int(r.backlogs),
                "Internships": int(r.internships_count),
                "Projects": int(r.projects_count),
                "Aptitude Score": float(r.aptitude_score) if r.aptitude_score is not None else 60.0,
                "is_placed": int(bool(r.is_placed)),
            }
            for r in rows
        ]
    )
    if df["is_placed"].nunique() < 2:
        return None

    feature_cols = ["CGPA", "Active Backlogs", "Internships", "Projects", "Aptitude Score"]
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(df[feature_cols])
    model = LogisticRegression(max_iter=500, random_state=42)
    model.fit(X_scaled, df["is_placed"])

    importance = pd.DataFrame(
        {
            "Factor": feature_cols,
            "Impact Weight": [round(float(c), 3) for c in model.coef_[0]],
        }
    ).sort_values("Impact Weight", ascending=False)
    return importance
